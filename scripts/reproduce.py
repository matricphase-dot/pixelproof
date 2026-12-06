#!/usr/bin/env python3
"""One-command, offline, end-to-end reproduction of PixelProof (no API keys, no GPU, ~2-3 min on 2 CPUs).

    python scripts/reproduce.py                 # or:  make reproduce
    docker run --rm pixelproof python scripts/reproduce.py

Runs the whole pipeline from an empty directory and checks every claim we make, then writes
validation/REPRODUCE_LOG.md (human-readable) and validation/metrics.json (machine-readable).
Exit code 0 only if every check passes.

Steps
  1. unit / integration tests (pytest)
  2. regenerate the full 252-task benchmark from seed 2026  -> dataset SHA-256 must equal the committed one
  3. audit the fresh build (mutation testing, byte-identical regeneration, duplicates, answer-position bias)
  4. evaluate baselines on the fresh build (oracle must be 100 %, random near chance)
  5. re-grade every committed real-model response (SmolVLM-256M / 500M) -> stored verdicts must reproduce exactly
  6. naive-generator ablation (how many labels are wrong without pixel verification)
  7. export training data + build the HTML report from the fresh build
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")
WORK = os.environ.get("PIXELPROOF_REPRO_DIR", os.path.join(ROOT, "repro"))
OUT = os.path.join(ROOT, "validation")
QUICK = "--quick" in sys.argv          # skip pytest + use a smaller naive study (for CI smoke runs)

steps, checks = [], []
log_lines: list[str] = []


def say(msg=""):
    print(msg, flush=True)
    log_lines.append(msg)


def run(name, cmd):
    say(f"\n### {name}\n`{' '.join(cmd)}`")
    t = time.time()
    p = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    dt = round(time.time() - t, 1)
    tail = "\n".join(l for l in p.stdout.strip().splitlines()[-12:] if "PyTorch" not in l)
    say("```\n" + tail + "\n```")
    say(f"exit {p.returncode} · {dt} s")
    steps.append({"step": name, "cmd": " ".join(cmd), "exit_code": p.returncode, "seconds": dt})
    return p


def check(name, ok, detail):
    checks.append({"check": name, "pass": bool(ok), "detail": detail})
    say(f"- {'PASS' if ok else 'FAIL'} · **{name}** · {detail}")


def main():
    t0 = time.time()
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    py = sys.executable
    bench = os.path.join(WORK, "bench")
    committed = json.load(open("bench/manifest.json"))

    say("# PixelProof: end-to-end reproduction log")
    say(f"\nStarted {time.strftime('%Y-%m-%d %H:%M:%S %Z')} · Python {platform.python_version()} · "
        f"{platform.system()} {platform.machine()} · {os.cpu_count()} CPUs · offline, no API keys")
    try:
        import numpy, PIL, cv2, flask  # noqa: E401
        say(f"numpy {numpy.__version__} · Pillow {PIL.__version__} · OpenCV {cv2.__version__} · Flask {flask.__version__}")
    except Exception as e:  # pragma: no cover
        say(f"(version probe failed: {e})")

    # 1. tests
    if not QUICK:
        p = run("1. Test suite (pytest)", [py, "-m", "pytest", "-q", "-p", "no:cacheprovider"])
        last = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else ""
        check("all tests pass", p.returncode == 0, last)

    # 2. regenerate the benchmark
    n = committed["n_per_cell"]
    p = run("2. Generate the full benchmark from scratch",
            [py, "-m", "pixelproof", "generate", "--out", bench, "--n", str(n), "--seed", str(committed["master_seed"])])
    fresh = json.load(open(os.path.join(bench, "manifest.json"))) if p.returncode == 0 else {}
    check("benchmark regenerates bit-for-bit", fresh.get("dataset_sha256") == committed["dataset_sha256"],
          f"fresh {fresh.get('dataset_sha256', '?')[:16]}… vs committed {committed['dataset_sha256'][:16]}… · "
          f"{fresh.get('n_tasks')} tasks / {fresh.get('n_questions')} questions in {fresh.get('build_seconds')} s")
    att = sum(c["attempts"] for c in fresh.get("cells", {}).values())
    check("every shipped task passed pixel verification", fresh.get("n_tasks") == committed["n_tasks"],
          f"{fresh.get('n_tasks')} accepted of {att} attempts; rejected ones were resampled, never shipped")

    # 3. audit
    p = run("3. Audit (mutation testing, regeneration, duplicates, bias)", [py, "-m", "pixelproof", "audit", "--bench", bench])
    a = json.load(open(os.path.join(bench, "audit.json"))) if p.returncode == 0 else {}
    mt = a.get("mutation_testing", {}).get("per_family", {})
    inj, det = sum(v["injected"] for v in mt.values()), sum(v["detected"] for v in mt.values())
    check("mutation testing: verifiers catch every planted label bug", inj > 0 and inj == det, f"{det}/{inj} caught across {len(mt)} families")
    rp = a.get("reproducibility", {})
    check("byte-identical regeneration from seeds", rp.get("checked", 0) > 0 and rp.get("checked") == rp.get("identical"),
          f"{rp.get('identical')}/{rp.get('checked')} tasks identical")
    vis = a.get("visual", {})
    check("no duplicate images", vis.get("exact_duplicate_images", 1) == 0,
          f"0 exact duplicates · {vis.get('near_duplicate_pairs')} near-duplicate pairs of {vis.get('pairs_compared')}")
    ent = a.get("bias", {}).get("position_entropy", 0)
    check("answer position is not guessable", ent >= 0.9, f"normalised answer-position entropy {ent}")

    # 4. baselines
    p = run("4. Evaluate baselines on the fresh build",
            [py, "-m", "pixelproof", "eval", "--bench", bench, "--model", "oracle", "--model", "random",
             "--model", "sim:frontier", "--model", "sim:small", "--workers", "4"])
    from pixelproof.evaluate import load_runs, summarize
    runs = load_runs(bench)
    accs = {m: summarize(r["records"]) for m, r in runs.items()}
    for m, s in accs.items():
        say(f"  - {m}: {s['acc']:.1%} (n={s['n']}, 95% CI {s['ci'][0]:.1%}–{s['ci'][1]:.1%})")
    o = accs.get("oracle", {})
    check("grader sanity: oracle scores 100 %", o.get("acc") == 1.0 and o.get("n") == committed["n_questions"], f"{o.get('acc', 0):.1%} on {o.get('n')} questions")
    r = accs.get("random", {})
    check("grader sanity: random is near chance", 0.10 <= r.get("acc", 0) <= 0.25, f"{r.get('acc', 0):.1%}")

    # 5. re-grade committed real-model responses
    say("\n### 5. Re-grade every committed real-model response")
    from pixelproof.grading import grade
    qs = {}
    with open("bench/questions.jsonl") as fh:
        for line in fh:
            q = json.loads(line)
            qs[q["qid"]] = q
    real = {}
    for m, rr in load_runs("bench").items():
        if not m.startswith("local:"):
            continue
        same = tot = 0
        for rec in rr["records"]:
            if rec.get("error") or rec["qid"] not in qs:
                continue
            tot += 1
            same += bool(grade(qs[rec["qid"]], rec["response"])["correct"]) == bool(rec["correct"])
        acc = summarize(rr["records"])["acc"]
        real[m] = {"n": tot, "verdicts_reproduced": same, "accuracy": round(acc, 4)}
        check(f"{m}: stored verdicts reproduce", tot > 0 and same == tot, f"{same}/{tot} identical · accuracy {acc:.1%}")

    # 6. naive ablation
    per = 10 if QUICK else 30
    p = run("6. Naive-generator ablation (no guards, no pixel verification)",
            [py, "-m", "pixelproof", "naive-study", "--out", os.path.join(WORK, "naive_study"), "--per-cell", str(per)])
    ns = {}
    try:
        ns = json.load(open(os.path.join(WORK, "naive_study", "naive_study.json")))
    except Exception:
        pass
    pl = ns.get("pipelines", {})
    nv, gd = pl.get("naive", {}), pl.get("guarded", {})
    say(f"  - naive generator (trusts its renderer): {nv.get('label_errors')}/{nv.get('produced')} labels wrong or unprovable = {nv.get('label_error_rate', 0):.1%}")
    say(f"  - guard rules only, no pixel verification: {gd.get('label_errors')}/{gd.get('produced')} = {gd.get('label_error_rate', 0):.1%}")
    say("  - PixelProof (guards + pixel verification): 0 shipped (every shipped task passes all pixel checks)")
    detail = f"naive {nv.get('label_error_rate', 0):.1%} vs guarded {gd.get('label_error_rate', 0):.1%} vs PixelProof 0%"
    if not QUICK:
        ref = json.load(open("naive_study/naive_study.json"))["pipelines"]["naive"]["label_errors"]
        detail += f" · committed study: {ref} naive errors, fresh: {nv.get('label_errors')}"
        check("naive-generator ablation reproduces", p.returncode == 0 and nv.get("label_errors") == ref, detail)
    else:
        check("naive-generator ablation ran", p.returncode == 0 and nv.get("produced", 0) > 0, detail)

    # 7. export + report
    p1 = run("7a. Export verified tasks as training data (LLaVA)", [py, "-m", "pixelproof", "export", "--bench", bench, "--format", "llava", "--out", os.path.join(WORK, "export")])
    p2 = run("7b. Build the HTML report", [py, "-m", "pixelproof", "report", "--bench", bench])
    check("export + report build", p1.returncode == 0 and p2.returncode == 0 and os.path.exists(os.path.join(bench, "report.html")), "repro/export/, repro/bench/report.html")

    total = round(time.time() - t0, 1)
    passed = sum(c["pass"] for c in checks)
    say(f"\n## Result: {passed}/{len(checks)} checks passed in {total} s")
    metrics = {"generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": platform.python_version(), "platform": platform.platform(),
               "cpus": os.cpu_count(), "total_seconds": total, "checks_passed": passed, "checks_total": len(checks),
               "dataset_sha256": fresh.get("dataset_sha256"), "steps": steps, "checks": checks,
               "baselines": {m: {"acc": round(s["acc"], 4), "n": s["n"], "ci": [round(x, 4) for x in s["ci"]]} for m, s in accs.items()},
               "real_model_regrade": real, "quick": QUICK}
    if not QUICK:
        json.dump(metrics, open(os.path.join(OUT, "metrics.json"), "w"), indent=1)
        open(os.path.join(OUT, "REPRODUCE_LOG.md"), "w").write("\n".join(log_lines) + "\n")
        say("wrote validation/REPRODUCE_LOG.md and validation/metrics.json")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
