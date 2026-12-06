"""Run a model over a benchmark (resumable, cached, concurrent) and aggregate metrics."""
from __future__ import annotations

import json
import math
import os
import re
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

from .factory import load_questions
from .grading import grade
from .models import load_model


def slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", s)


def stratified(qs: list[dict], limit: int) -> list[dict]:
    """Round-robin across family x difficulty so small runs stay representative."""
    cells = defaultdict(list)
    for q in qs:
        cells[(q["family"], q["difficulty"])].append(q)
    picked, i = [], 0
    while len(picked) < min(limit, len(qs)):
        for k in sorted(cells):
            if i < len(cells[k]) and len(picked) < limit:
                picked.append(cells[k][i])
        i += 1
    return picked


def run_eval(bench_dir: str, model_spec: str, limit: int | None = None, workers: int = 4,
             families=None, quiet=False, rpm: float | None = None) -> str:
    import threading

    model = load_model(model_spec)
    lock, last = threading.Lock(), [0.0]

    def throttle():
        if not rpm:
            return
        with lock:
            wait = last[0] + 60.0 / rpm - time.time()
            if wait > 0:
                time.sleep(wait)
            last[0] = time.time()
    qs = load_questions(bench_dir)
    if families:
        qs = [q for q in qs if q["family"] in families]
    if limit:
        qs = stratified(qs, limit)
    out_dir = os.path.join(bench_dir, "runs", slug(model.name))
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "responses.jsonl")
    with open(os.path.join(out_dir, "model.json"), "w") as fh:
        json.dump({"model": model.name, "kind": model.kind, "spec": model_spec}, fh)
    done = set()
    if os.path.exists(path):
        with open(path) as fh:
            for line in fh:
                r = json.loads(line)
                if not r.get("error"):
                    done.add(r["qid"])
    todo = [q for q in qs if q["qid"] not in done]
    if not quiet:
        print(f"[{model.name}] {len(qs)} questions, {len(done & {q['qid'] for q in qs})} cached, {len(todo)} to run")

    def work(q):
        throttle()
        t0 = time.time()
        try:
            resp = model.answer(q, os.path.join(bench_dir, q["image"]))
            err = None
        except Exception as e:  # keep going; failures are recorded and retried on next run
            resp, err = "", str(e)[:300]
        g = grade(q, resp) if err is None else {"correct": False, "parsed": None, "status": "error"}
        return {"qid": q["qid"], "task_id": q["task_id"], "family": q["family"], "difficulty": q["difficulty"],
                "skill": q["skill"], "template": q["template"], "answer": q["answer"], "response": resp,
                "latency_s": round(time.time() - t0, 3), "error": err, **g}

    n_ok = 0
    with open(path, "a") as fh, ThreadPoolExecutor(max_workers=1 if model.kind != "api" else workers) as ex:
        futs = [ex.submit(work, q) for q in todo]
        for k, f in enumerate(as_completed(futs), 1):
            rec = f.result()
            fh.write(json.dumps(rec, default=str) + "\n")
            fh.flush()
            n_ok += rec["correct"]
            if not quiet and (k % 25 == 0 or k == len(todo)):
                print(f"  {k}/{len(todo)}  running acc={n_ok / k:.1%}", flush=True)
    meta = {"model": model.name, "kind": model.kind, "spec": model_spec}
    with open(os.path.join(out_dir, "model.json"), "w") as fh:
        json.dump(meta, fh)
    return out_dir


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def load_runs(bench_dir: str) -> dict:
    runs = {}
    root = os.path.join(bench_dir, "runs")
    if not os.path.isdir(root):
        return runs
    for d in sorted(os.listdir(root)):
        p = os.path.join(root, d, "responses.jsonl")
        if not os.path.exists(p):
            continue
        meta = json.load(open(os.path.join(root, d, "model.json"))) if os.path.exists(os.path.join(root, d, "model.json")) else {"model": d, "kind": "api"}
        recs = {}
        with open(p) as fh:
            for line in fh:
                r = json.loads(line)
                if r.get("error") and r["qid"] in recs:
                    continue
                recs[r["qid"]] = r
        runs[meta["model"]] = {"meta": meta, "records": list(recs.values())}
    return runs


def summarize(records: list[dict]) -> dict:
    def agg(key):
        g = defaultdict(lambda: [0, 0])
        for r in records:
            k = key(r)
            g[k][0] += bool(r["correct"])
            g[k][1] += 1
        return {str(k): {"acc": v[0] / v[1], "n": v[1], "ci": wilson(*v)} for k, v in sorted(g.items(), key=lambda x: str(x[0]))}

    n = len(records)
    k = sum(bool(r["correct"]) for r in records)
    return {
        "n": n, "acc": k / n if n else 0, "ci": wilson(k, n),
        "unparseable": sum(r["status"] == "unparseable" for r in records),
        "errors": sum(r["status"] == "error" for r in records),
        "by_family": agg(lambda r: r["family"]),
        "by_skill": agg(lambda r: r["skill"]),
        "by_difficulty": agg(lambda r: r["difficulty"]),
        "by_template": agg(lambda r: f"{r['family']}/{r['template']}"),
        "by_family_difficulty": agg(lambda r: f"{r['family']}/d{r['difficulty']}"),
    }
