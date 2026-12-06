"""Background jobs behind the web product: "benchmark my model" and "generate a verified dataset".

Design notes
* Jobs run in daemon threads inside the web process, so the app must run with ONE worker process
  (gunicorn -w 1 --threads N). State is in memory; finished jobs expire after JOB_TTL seconds.
* API keys typed into the web UI live only inside the model object of that one job. They are never written
  to disk, never logged and never returned by the API; the reference is dropped when the job ends.
* Public deployments are protected by caps (questions per eval, tasks per dataset, concurrent jobs).
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import time
import uuid
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

from .core import REGISTRY
from .evaluate import load_runs, stratified, summarize, wilson
from .factory import build_benchmark, load_questions
from .grading import grade
from .models import load_model

JOB_TTL = 3600
MAX_ACTIVE = int(os.environ.get("PIXELPROOF_MAX_JOBS", "3"))
MAX_EVAL_Q = int(os.environ.get("PIXELPROOF_MAX_EVAL_Q", "200"))
MAX_GEN_PER_CELL = int(os.environ.get("PIXELPROOF_MAX_GEN_PER_CELL", "10"))
NO_KEY_MODELS = {"sim:frontier", "sim:small", "random", "oracle"}

PROVIDERS = {  # provider -> (label, default model, needs key, key hint)
    "gemini": ("Google Gemini", "gemini-2.5-flash", True, "AI Studio key (free tier available)"),
    "openai": ("OpenAI", "gpt-4o-mini", True, "sk-…"),
    "anthropic": ("Anthropic Claude", "claude-sonnet-4-5", True, "sk-ant-…"),
    "xai": ("xAI Grok", "grok-2-vision-1212", True, "xai-…"),
    "openrouter": ("OpenRouter", "qwen/qwen2.5-vl-72b-instruct", True, "sk-or-…"),
    "groq": ("Groq", "meta-llama/llama-4-scout-17b-16e-instruct", True, "gsk_…"),
    "together": ("Together AI", "meta-llama/Llama-4-Scout-17B-16E-Instruct", True, "API key"),
    "compat": ("Any OpenAI-compatible server", "my-model@https://host/v1", False, "optional"),
    "builtin": ("Built-in reference (no key)", "sim:frontier", False, ""),
}

_JOBS: dict[str, dict] = {}
_LOCK = threading.Lock()


class JobError(Exception):
    pass


def _gc():
    now = time.time()
    with _LOCK:
        for jid in [j for j, v in _JOBS.items() if v["state"] in ("done", "error") and now - v["updated"] > JOB_TTL]:
            d = _JOBS.pop(jid).get("_dir")
            if d:
                shutil.rmtree(d, ignore_errors=True)


def _new_job(kind: str, **info) -> dict:
    _gc()
    with _LOCK:
        active = sum(v["state"] == "running" for v in _JOBS.values())
        if active >= MAX_ACTIVE:
            raise JobError(f"The server is busy ({active} jobs running). Please try again in a minute.")
        jid = uuid.uuid4().hex[:12]
        job = {"id": jid, "kind": kind, "state": "running", "created": time.time(), "updated": time.time(),
               "done": 0, "total": 0, "message": "starting…", **info}
        _JOBS[jid] = job
    return job


def public(job: dict) -> dict:
    """What the browser may see (never keys, never server paths)."""
    return {k: v for k, v in job.items() if not k.startswith("_")}


def get(jid: str) -> dict | None:
    return _JOBS.get(jid)


# ----------------------------------------------------------------------------- evaluate a model
def model_spec(provider: str, model: str) -> str:
    provider, model = (provider or "").strip(), (model or "").strip()
    if provider == "builtin":
        if model not in NO_KEY_MODELS:
            raise JobError("Unknown built-in model.")
        return model
    if provider not in PROVIDERS:
        raise JobError("Unknown provider.")
    if not model:
        raise JobError("Please enter a model name.")
    if provider == "compat" and "@" not in model:
        raise JobError("For an OpenAI-compatible server use  model@https://your-host/v1")
    return f"{provider}:{model}"


def start_eval(bench_dir: str, provider: str, model: str, api_key: str = "", n: int = 60, rpm: float = 0) -> dict:
    spec = model_spec(provider, model)
    needs_key = PROVIDERS.get(provider, ("", "", False, ""))[2]
    api_key = (api_key or "").strip()
    if needs_key and not api_key:
        raise JobError("This provider needs an API key. It is used only for this run and never stored.")
    n = max(6, min(int(n or 60), MAX_EVAL_Q))
    try:
        m = load_model(spec, api_key=api_key or None)
    except SystemExit as e:  # adapters raise SystemExit for CLI friendliness
        raise JobError(str(e))
    qs = stratified(load_questions(bench_dir), n)
    job = _new_job("eval", model=spec, kind_model=m.kind, total=len(qs), message="asking the model…")
    del api_key

    def run():
        recs, lock, last = [], threading.Lock(), [0.0]

        def work(q):
            if rpm:
                with lock:
                    wait = last[0] + 60.0 / rpm - time.time()
                    if wait > 0:
                        time.sleep(wait)
                    last[0] = time.time()
            t0 = time.time()
            try:
                resp, err = m.answer(q, os.path.join(bench_dir, q["image"])), None
            except BaseException as e:  # noqa: BLE001 - surface any adapter failure to the user
                resp, err = "", str(e)[:200]
            g = grade(q, resp) if err is None else {"correct": False, "parsed": None, "status": "error"}
            return {"qid": q["qid"], "task_id": q["task_id"], "family": q["family"], "difficulty": q["difficulty"],
                    "skill": q["skill"], "template": q["template"], "prompt": q["prompt"], "answer": q["answer"],
                    "image": q["image"], "response": resp[:300], "error": err, "latency_s": round(time.time() - t0, 2), **g}

        try:
            workers = 4 if m.kind == "api" else 1
            with ThreadPoolExecutor(max_workers=workers) as ex:
                futs = [ex.submit(work, q) for q in qs]
                for f in as_completed(futs):
                    r = f.result()
                    recs.append(r)
                    job["done"] = len(recs)
                    job["correct"] = sum(x["correct"] for x in recs)
                    job["errors"] = sum(x["status"] == "error" for x in recs)
                    job["updated"] = time.time()
                    if job["errors"] >= 4 and job["errors"] == len(recs):  # every call failing: bad key / model name
                        job["state"], job["message"] = "error", "Every request failed: " + (r["error"] or "unknown error")
                        for f2 in futs:
                            f2.cancel()
                        return
            job["result"] = _eval_result(bench_dir, recs, exclude=spec)
            job["state"], job["message"] = "done", "finished"
        except BaseException as e:  # noqa: BLE001
            job["state"], job["message"] = "error", str(e)[:300]
        finally:
            if hasattr(m, "key"):
                m.key = None  # drop the user's key
            job["updated"] = time.time()

    threading.Thread(target=run, daemon=True).start()
    return job


NICE = {"local:smolvlm-256m": "SmolVLM-256M (real)", "local:smolvlm-500m": "SmolVLM-500M (real)", "random": "Random chance"}


def _eval_result(bench_dir: str, recs: list[dict], exclude: str = "") -> dict:
    s = summarize(recs)
    qids = {r["qid"] for r in recs}
    # same questions, reference models already in the benchmark
    refs = []
    for name, run in load_runs(bench_dir).items():
        if name in ("oracle", exclude):
            continue
        rr = [r for r in run["records"] if r["qid"] in qids]
        if len(rr) >= 0.8 * len(qids):
            k = sum(bool(r["correct"]) for r in rr)
            refs.append({"model": NICE.get(name, name), "id": name, "acc": k / len(rr), "n": len(rr), "ci": wilson(k, len(rr)),
                         "kind": run.get("kind", ""), "simulated": name.startswith("sim:")})
    refs.sort(key=lambda x: -x["acc"])
    wrong = [r for r in recs if not r["correct"] and r["status"] != "error"]
    wrong.sort(key=lambda r: (r["family"], r["difficulty"]))
    seen, gallery = defaultdict(int), []
    for r in wrong:  # spread failures across families
        if seen[r["family"]] < 3 and len(gallery) < 15:
            seen[r["family"]] += 1
            gallery.append({k: r[k] for k in ("family", "difficulty", "skill", "prompt", "answer", "response", "image")})
    return {"n": s["n"], "acc": s["acc"], "ci": s["ci"], "unparseable": s["unparseable"], "errors": s["errors"],
            "by_family": {k: v["acc"] for k, v in s["by_family"].items()},
            "by_skill": {k: v["acc"] for k, v in s["by_skill"].items()},
            "by_difficulty": {k: v["acc"] for k, v in s["by_difficulty"].items()},
            "refs": refs, "failures": gallery,
            "median_latency_s": sorted(r["latency_s"] for r in recs)[len(recs) // 2] if recs else None,
            "records": [{k: r[k] for k in ("qid", "family", "difficulty", "skill", "template", "prompt", "answer", "response", "correct", "status")}
                        for r in recs]}


# ----------------------------------------------------------------------------- generate a dataset
def start_generate(families, difficulties, per_cell: int, seed: int, fmt: str) -> dict:
    families = [f for f in (families or []) if f in REGISTRY] or sorted(REGISTRY)
    difficulties = sorted({int(d) for d in (difficulties or [1, 2, 3]) if int(d) in (1, 2, 3)}) or [1, 2, 3]
    per_cell = max(1, min(int(per_cell or 5), MAX_GEN_PER_CELL))
    fmt = fmt if fmt in ("pixelproof", "llava", "hf", "openai") else "pixelproof"
    seed = int(seed or 2026) % (1 << 31)
    total = len(families) * len(difficulties) * per_cell
    job = _new_job("generate", total=total, families=families, difficulties=difficulties, per_cell=per_cell, seed=seed, format=fmt,
                   message="generating and verifying…")
    work = tempfile.mkdtemp(prefix="pp_gen_")
    job["_dir"] = work

    def run():
        try:
            bench = os.path.join(work, "pixelproof_dataset")
            done = [0]

            def tick(*_a, **_k):
                done[0] += 1
                job["done"] = min(done[0], total)
                job["updated"] = time.time()

            man = _build_with_progress(bench, per_cell, families, difficulties, seed, tick)
            imgs = sorted(os.listdir(os.path.join(bench, "images")))
            by_fam = {}
            for fn in imgs:
                by_fam.setdefault(fn.split("-")[0], []).append(fn)
            job["preview"] = [v[len(v) // 2] for v in by_fam.values()][:8]
            job["manifest"] = {k: man.get(k) for k in ("n_tasks", "n_questions", "dataset_sha256", "build_seconds")}
            root = bench
            if fmt != "pixelproof":
                from .export import export
                root = os.path.join(work, f"pixelproof_{fmt}")
                job["message"] = f"exporting to {fmt}…"
                job["export"] = export(bench, root, fmt)
            zpath = os.path.join(work, f"pixelproof_{fmt}_{seed}.zip")
            with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
                for dp, _, fns in os.walk(root):
                    for fn in fns:
                        full = os.path.join(dp, fn)
                        z.write(full, os.path.relpath(full, os.path.dirname(root)))
                z.writestr(os.path.basename(root) + "/README.txt", _dataset_readme(fmt, job))
            job["_zip"] = zpath
            job["zip_mb"] = round(os.path.getsize(zpath) / 1e6, 2)
            job["state"], job["message"] = "done", "ready to download"
        except BaseException as e:  # noqa: BLE001
            job["state"], job["message"] = "error", str(e)[:300]
        job["updated"] = time.time()

    threading.Thread(target=run, daemon=True).start()
    return job


def _build_with_progress(bench, per_cell, families, difficulties, seed, tick):
    """build_benchmark with a progress callback (wraps generate_task, keeps the factory untouched)."""
    from . import factory
    orig = factory.generate_task

    def counted(*a, **k):
        t = orig(*a, **k)
        tick()
        return t

    with _BUILD_LOCK:  # generate_task is module-global; serialise builds
        factory.generate_task = counted
        try:
            return build_benchmark(bench, n_per_cell=per_cell, families=families, difficulties=tuple(difficulties),
                                   master_seed=seed, progress=False)
        finally:
            factory.generate_task = orig


_BUILD_LOCK = threading.Lock()


def _dataset_readme(fmt: str, job: dict) -> str:
    m = job.get("manifest", {})
    lines = [
        "PixelProof verified visual dataset",
        "=================================",
        f"families: {', '.join(job['families'])}   difficulties: {job['difficulties']}   tasks per cell: {job['per_cell']}   master seed: {job['seed']}",
        f"tasks: {m.get('n_tasks')}   questions: {m.get('n_questions')}   dataset sha256: {m.get('dataset_sha256')}",
        "",
        "Every answer was computed from the scene spec AND independently re-derived from the rendered pixels;",
        "tasks that failed verification were rejected and resampled (see rejections in tasks.jsonl).",
        "Regenerate byte-identically:",
        f"  python -m pixelproof generate --out dataset --n {job['per_cell']} --seed {job['seed']} "
        f"--families {' '.join(job['families'])} --difficulties {' '.join(map(str, job['difficulties']))}",
        "",
    ]
    lines += {
        "pixelproof": ["Format: images/*.png, tasks.jsonl (scene, questions, pixel checks), questions.jsonl (flat VQA records), manifest.json"],
        "llava": ["Format: LLaVA conversations. train.json / test.json + images/ (test = seed % 10 == 0)"],
        "hf": ["Format: Hugging Face imagefolder. train/ and test/ with metadata.jsonl;  datasets.load_dataset('imagefolder', data_dir=...)"],
        "openai": ["Format: OpenAI vision fine-tuning JSONL (train.jsonl / test.jsonl, images inlined as data URLs)"],
    }[fmt]
    return "\n".join(lines) + "\n"


def zip_path(jid: str) -> str | None:
    j = _JOBS.get(jid)
    return j.get("_zip") if j and j["state"] == "done" else None


def bench_stats(bench_dir: str) -> dict:
    out = {}
    try:
        out["manifest"] = json.load(open(os.path.join(bench_dir, "manifest.json")))
    except Exception:
        pass
    try:
        out["audit"] = json.load(open(os.path.join(bench_dir, "audit.json")))
    except Exception:
        pass
    return out
