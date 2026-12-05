"""PixelProof command line.

  python -m pixelproof generate --out bench --n 10            # build a verified benchmark
  python -m pixelproof eval     --bench bench --model gemini:gemini-2.5-flash --limit 200
  python -m pixelproof audit    --bench bench                 # diversity / bias / reproducibility
  python -m pixelproof report   --bench bench                 # self-contained HTML dashboard
  python -m pixelproof demo                                   # everything above, offline
  python -m pixelproof show     --family clock --difficulty 3 --seed 42
  python -m pixelproof serve                                  # interactive web playground
"""
from __future__ import annotations

import argparse
import json
import os
import sys


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pixelproof", description="Self-verifying visual task factory for evaluating multimodal AI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="generate a verified benchmark")
    g.add_argument("--out", default="bench")
    g.add_argument("--n", type=int, default=10, help="tasks per family x difficulty cell")
    g.add_argument("--seed", type=int, default=2026)
    g.add_argument("--families", nargs="*")
    g.add_argument("--difficulties", nargs="*", type=int, default=[1, 2, 3])

    e = sub.add_parser("eval", help="evaluate a model on a benchmark")
    e.add_argument("--bench", default="bench")
    e.add_argument("--model", required=True, action="append", help="repeatable; see pixelproof/models.py")
    e.add_argument("--limit", type=int)
    e.add_argument("--workers", type=int, default=4)
    e.add_argument("--families", nargs="*")
    e.add_argument("--rpm", type=float, help="max requests per minute (free tiers: e.g. 9)")

    a = sub.add_parser("audit", help="diversity / bias / reproducibility audit")
    a.add_argument("--bench", default="bench")

    r = sub.add_parser("report", help="build HTML dashboard")
    r.add_argument("--bench", default="bench")
    r.add_argument("--out")

    d = sub.add_parser("demo", help="offline end-to-end demo")
    d.add_argument("--out", default="bench")
    d.add_argument("--n", type=int, default=6)
    d.add_argument("--models", nargs="*", default=["oracle", "random", "sim:frontier", "sim:small"])

    s = sub.add_parser("show", help="generate and print one task")
    s.add_argument("--family", required=True)
    s.add_argument("--difficulty", type=int, default=2)
    s.add_argument("--seed", type=int, default=0)
    s.add_argument("--save", default="task.png")

    w = sub.add_parser("serve", help="web playground")
    w.add_argument("--bench", default="bench")
    w.add_argument("--port", type=int, default=8000)

    args = ap.parse_args(argv)

    if args.cmd == "generate":
        from .factory import build_benchmark
        m = build_benchmark(args.out, args.n, args.families, tuple(args.difficulties), args.seed)
        print(json.dumps({k: m[k] for k in ("n_tasks", "n_questions", "dataset_sha256", "build_seconds")}, indent=2))
    elif args.cmd == "eval":
        from .evaluate import load_runs, run_eval, summarize
        for spec in args.model:
            run_eval(args.bench, spec, args.limit, args.workers, args.families, rpm=args.rpm)
        for name, run in load_runs(args.bench).items():
            s_ = summarize(run["records"])
            print(f"{name:<40} acc={s_['acc']:.1%}  n={s_['n']}")
    elif args.cmd == "audit":
        from .audit import run_audit
        res = run_audit(args.bench)
        print(json.dumps({"visual": res["visual"], "reproducibility": res["reproducibility"],
                          "verification": {k: res["verification"][k] for k in ("acceptance_rate", "rejections_by_reason")}}, indent=2))
    elif args.cmd == "report":
        from .report import build_report
        print("wrote", build_report(args.bench, args.out))
    elif args.cmd == "demo":
        from .audit import run_audit
        from .evaluate import run_eval
        from .factory import build_benchmark
        from .report import build_report
        print("1/4 generating verified benchmark ...")
        build_benchmark(args.out, args.n)
        print("2/4 evaluating models ...")
        for spec in args.models:
            run_eval(args.out, spec)
        print("3/4 auditing ...")
        run_audit(args.out)
        print("4/4 report ->", build_report(args.out))
    elif args.cmd == "show":
        from .factory import generate_task
        t = generate_task(args.family, args.difficulty, args.seed)
        t.image.save(args.save)
        print(f"saved {args.save}  (attempts={t.attempts})")
        for q in t.questions:
            print(f"  [{q.skill}] {q.prompt}  ->  {q.answer}" + (f" (±{q.tolerance:g})" if q.tolerance else ""))
        for c in t.checks:
            print(f"  {'PASS' if c.passed else 'FAIL'} {c.name}: {c.detail}")
    elif args.cmd == "serve":
        from .webapp import create_app
        create_app(args.bench).run(host="0.0.0.0", port=args.port, debug=False, threaded=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
