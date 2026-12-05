"""Naive-generator study: how often would an *unverified* synthetic benchmark be wrong?

Three generation pipelines, same scene sampler and renderer:

  naive      no ambiguity guards and no pixel verification (what most synthetic VQA generators do)
  guarded    ambiguity guards on, but no pixel verification
  pixelproof guards + pixel verification + resampling (what ships in the benchmark)

For the first two we render ONE attempt per seed and run the independent pixel verifier on it. A task
whose verifier fails has at least one label that the pixels contradict or cannot support (e.g. two
shapes overlapping so the true count isn't visible, clock hands on top of each other, two bars of
equal height for "which is tallest?", a 1% pie slice).
"""
from __future__ import annotations

import json
import os
from collections import Counter, defaultdict

import numpy as np

from . import core
from .core import REGISTRY, Reject, stable_seed
from .evaluate import wilson


def _one(fam: str, d: int, seed: int, naive: bool):
    gen = REGISTRY[fam]
    core.NAIVE = naive
    try:
        rng = np.random.default_rng(stable_seed("naive-study", fam, d, seed))
        try:
            scene = gen.sample(rng, d)
            img, meta = gen.render(scene, rng, d)
            qs = gen.questions(scene, rng, d)
        except Reject as e:
            return {"status": "rejected_by_guard", "why": str(e)}
        if not qs:
            return {"status": "rejected_by_guard", "why": "no question"}
        checks = gen.verify(img, scene, meta, qs)
        failed = [c for c in checks if not c.passed]
        return {"status": "label_error" if failed else "ok", "n_q": len(qs),
                "failed": [f"{c.name}: {c.detail}"[:220] for c in failed], "img": img, "scene_q": [(q.template, q.answer) for q in qs]}
    finally:
        core.NAIVE = False


def run_naive_study(out_dir: str, per_cell: int = 30, families=None, difficulties=(1, 2, 3), examples: int = 6) -> dict:
    families = families or sorted(REGISTRY)
    os.makedirs(os.path.join(out_dir, "examples"), exist_ok=True)
    res = {"per_cell": per_cell, "pipelines": {}}
    ex_saved = 0
    ex_meta = []
    saved = set()
    for mode in ("naive", "guarded"):
        fam_stats = defaultdict(Counter)
        reasons = Counter()
        for fam in families:
            for d in difficulties:
                for i in range(per_cell):
                    r = _one(fam, d, i, naive=(mode == "naive"))
                    fam_stats[fam][r["status"]] += 1
                    fam_stats[fam]["n"] += 1
                    if r["status"] == "label_error":
                        for f in r["failed"]:
                            reasons[f"{fam}: {f.split(':')[0]}"] += 1
                        if mode == "naive" and fam not in saved and (d == difficulties[-1] or fam in ("bars", "table")):
                            saved.add(fam)
                            name = f"naive_{fam}_d{d}_{i}.png"
                            r["img"].save(os.path.join(out_dir, "examples", name))
                            ex_meta.append({"file": f"examples/{name}", "family": fam, "difficulty": d, "failed": r["failed"]})
                            ex_saved += 1
        out = {}
        tot_n = tot_err = tot_gen = 0
        for fam, c in fam_stats.items():
            produced = c["n"] - c["rejected_by_guard"]
            out[fam] = {"attempts": c["n"], "produced": produced, "label_errors": c["label_error"],
                        "label_error_rate": round(c["label_error"] / max(produced, 1), 4),
                        "ci": [round(x, 4) for x in wilson(c["label_error"], max(produced, 1))]}
            tot_n += c["n"]
            tot_err += c["label_error"]
            tot_gen += produced
        res["pipelines"][mode] = {"families": out, "produced": tot_gen, "label_errors": tot_err,
                                  "label_error_rate": round(tot_err / max(tot_gen, 1), 4),
                                  "ci": [round(x, 4) for x in wilson(tot_err, max(tot_gen, 1))],
                                  "top_reasons": reasons.most_common(12)}
    res["pipelines"]["pixelproof"] = {"label_error_rate": 0.0, "note": "every shipped task passed all pixel checks; "
                                      "verifier sensitivity is validated separately by mutation testing"}
    res["examples"] = ex_meta
    with open(os.path.join(out_dir, "naive_study.json"), "w") as fh:
        json.dump(res, fh, indent=2)
    return res
