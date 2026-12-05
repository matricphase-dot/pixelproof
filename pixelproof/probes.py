"""Counterfactual probes: change ONE factor of a verified scene and measure what it does to a model.

Because PixelProof owns the generator, it can re-render the *same* scene with a single controlled
change. Every variant is re-verified from pixels, so the ground truth provably stays identical.

  invariance probes  (answer must NOT change; a robust model should not flip)
      theme      light <-> dark / paper colour scheme
      noise      sensor noise + blur + JPEG compression
      layout     bars: vertical <-> horizontal · pie: rotated · table: rows shuffled ·
                 lines: markers removed · shapes: objects rotated · clock: Arabic -> Roman numerals
  aid ablations      (answer unchanged, a visual aid is toggled -> measures reliance on text vs. vision)
      labels     bar charts with vs. without printed value labels
      numerals   clocks with vs. without numerals
  capability sweep   counting accuracy as a function of object count (1..16), everything else fixed

Output is an ordinary benchmark directory, so `pixelproof eval` works on it unchanged.
"""
from __future__ import annotations

import copy
import json
import math
import os
from collections import defaultdict
from dataclasses import asdict

import numpy as np

from .core import REGISTRY, Question, png_bytes, sha256_bytes, stable_seed
from .evaluate import load_runs, wilson
from .factory import generate_task
from .generators.shapes import TYPES
from .render import COLORS, pick_colors

FAMILY_NOUN = {"bars": "a bar chart", "lines": "a line chart", "pie": "a pie chart", "shapes": "some coloured shapes",
               "table": "a data table", "clock": "an analog clock", "receipt": "a shop invoice"}

THEME_SWAP = {"light": "dark", "dark": "light", "paper": "dark"}


def _variants(fam: str, scene: dict, rng) -> list[tuple[str, str, dict, int]]:
    """Return [(probe_kind, name, variant_scene, render_difficulty)]."""
    out = []
    s = copy.deepcopy(scene)
    s["theme"] = THEME_SWAP.get(scene.get("theme", "light"), "dark")
    if fam == "clock":
        s["face"] = [235, 242, 250] if scene["face"] != [235, 242, 250] else [255, 255, 255]
    out.append(("invariance", "theme", s, 1))
    out.append(("invariance", "noise", copy.deepcopy(scene), 3))
    s = copy.deepcopy(scene)
    if fam == "bars":
        s["orientation"] = "horizontal" if scene["orientation"] == "vertical" else "vertical"
    elif fam == "pie":
        s["start"] = round((scene["start"] + 137.0) % 360, 2)
    elif fam == "table":
        perm = list(rng.permutation(len(scene["names"])))
        s["names"] = [scene["names"][i] for i in perm]
        s["data"] = {c: [scene["data"][c][i] for i in perm] for c in scene["columns"]}
        s["_perm"] = [int(i) for i in perm]
    elif fam == "receipt":
        perm = list(rng.permutation(len(scene["items"])))
        for k in ("items", "qty", "rate", "amount"):
            s[k] = [scene[k][i] for i in perm]
        if scene.get("error") and scene["error"].get("row") is not None:
            s["error"] = dict(scene["error"], row=perm.index(scene["error"]["row"]))
        s["_perm"] = [int(i) for i in perm]
    elif fam == "lines":
        s["markers"] = not scene["markers"]
    elif fam == "shapes":
        for sh in s["shapes"]:
            sh["rot"] = round(float(rng.uniform(0, 2 * math.pi)), 3)
    elif fam == "clock":
        s["numerals"] = "roman" if scene["numerals"] != "roman" else "arabic"
    out.append(("invariance", "layout", s, 1))
    if fam == "bars":
        s = copy.deepcopy(scene)
        s["labels"] = not scene["labels"]
        out.append(("aid", "labels_on" if s["labels"] else "labels_off", s, 1))
    if fam == "clock":
        s = copy.deepcopy(scene)
        s["numerals"] = "none" if scene["numerals"] != "none" else "arabic"
        out.append(("aid", "numerals_off" if s["numerals"] == "none" else "numerals_on", s, 1))
    return out


def _remap_questions(fam, questions, vscene):
    qs = copy.deepcopy(questions)
    if fam in ("table", "receipt") and "_perm" in vscene:
        inv = {old: new for new, old in enumerate(vscene["_perm"])}
        for q in qs:
            if "row" in q.params:
                q.params["row"] = inv[q.params["row"]]
    return qs


def _counting_scene(rng, n: int, W=720, H=540):
    colors = pick_colors(rng, 3, "light")
    shapes, tries = [], 0
    while len(shapes) < n and tries < 5000:
        tries += 1
        r = float(rng.uniform(22, 34))
        cx, cy = float(rng.uniform(r + 12, W - r - 12)), float(rng.uniform(r + 12, H - r - 12))
        if all(math.hypot(cx - s["cx"], cy - s["cy"]) > r + s["r"] + 14 for s in shapes):
            shapes.append({"type": str(rng.choice(TYPES)), "color": str(rng.choice(colors)), "cx": round(cx, 1),
                           "cy": round(cy, 1), "r": round(r, 1), "rot": 0.0})
    return {"theme": "light", "W": W, "H": H, "colors": colors, "types": list(TYPES), "shapes": shapes}


def build_probes(out_dir: str, per_family: int = 3, difficulties=(1, 2), sweep_max: int = 16, sweep_reps: int = 2,
                 master_seed: int = 77) -> dict:
    os.makedirs(os.path.join(out_dir, "images"), exist_ok=True)
    tasks_f = open(os.path.join(out_dir, "tasks.jsonl"), "w")
    qs_f = open(os.path.join(out_dir, "questions.jsonl"), "w")
    stats = defaultdict(int)

    def emit(task_id, fam, diff, seed, scene, img, qs, checks, extra, idx=None):
        rel = f"images/{task_id}.png"
        png = png_bytes(img)
        with open(os.path.join(out_dir, rel), "wb") as fh:
            fh.write(png)
        rec = {"task_id": task_id, "family": fam, "difficulty": diff, "seed": seed, "scene": scene, "image": rel,
               "questions": [asdict(q) for q in qs], "checks": [asdict(c) for c in checks],
               "image_sha256": sha256_bytes(png), **extra}
        tasks_f.write(json.dumps(rec, default=str) + "\n")
        for k, q in enumerate(qs):
            i = idx[k] if idx else k
            qd = asdict(q)
            qd.update({"qid": f"{task_id}-q{i}", "task_id": task_id, "family": fam, "difficulty": diff, "image": rel,
                       "full_prompt": q.full_prompt(), "base_q": f"{extra['group']}-q{i}", **extra})
            qs_f.write(json.dumps(qd, default=str) + "\n")

    for fam in sorted(REGISTRY):
        gen = REGISTRY[fam]
        for d in difficulties:
            for i in range(per_family):
                seed = stable_seed(master_seed, fam, d, i) % (1 << 40)
                base = generate_task(fam, d, seed)
                group = base.task_id
                emit(group + "-base", fam, d, seed, base.scene, base.image, base.questions, base.checks,
                     {"group": group, "probe_kind": "base", "variant": "base"})
                stats["base"] += 1
                rng = np.random.default_rng(stable_seed("probe", group))
                for kind, name, vscene, rdiff in _variants(fam, base.scene, rng):
                    try:
                        img, meta = gen.render(vscene, np.random.default_rng(stable_seed("vr", group, name)), rdiff)
                    except Exception:
                        stats[f"skipped_{name}"] += 1
                        continue
                    vq = _remap_questions(fam, base.questions, vscene)
                    checks = gen.verify(img, vscene, meta, vq)
                    if not all(c.passed for c in checks):
                        stats[f"rejected_{name}"] += 1
                        continue
                    clean_scene = {k: v for k, v in vscene.items() if not k.startswith("_")}
                    emit(f"{group}-{name}", fam, d, seed, clean_scene, img, vq, checks,
                         {"group": group, "probe_kind": kind, "variant": name})
                    stats[name] += 1
                # prompt probes: SAME image, the question wording / option order changes; answer identical
                fr = [copy.deepcopy(q) for q in base.questions]
                for q in fr:
                    q.prompt = f"This image shows {FAMILY_NOUN.get(fam, 'a picture')}. Look at it carefully. {q.prompt}"
                emit(f"{group}-framing", fam, d, seed, base.scene, base.image, fr, base.checks,
                     {"group": group, "probe_kind": "prompt", "variant": "framing"})
                stats["framing"] += 1
                rev, idx = [], []
                for k, q in enumerate(base.questions):
                    if q.answer_type == "choice" and q.choices and len(q.choices) > 1:
                        q2 = copy.deepcopy(q)
                        q2.choices = list(reversed(q.choices))
                        rev.append(q2)
                        idx.append(k)
                if rev:
                    emit(f"{group}-optrev", fam, d, seed, base.scene, base.image, rev, base.checks,
                         {"group": group, "probe_kind": "prompt", "variant": "options_reversed"}, idx=idx)
                    stats["options_reversed"] += 1

    # counting capability sweep
    gen = REGISTRY["shapes"]
    for n in range(1, sweep_max + 1):
        for rep in range(sweep_reps):
            rng = np.random.default_rng(stable_seed("sweep", master_seed, n, rep))
            sc = _counting_scene(rng, n)
            if len(sc["shapes"]) != n:
                continue
            img, meta = gen.render(sc, rng, 1)
            c = str(rng.choice(sc["colors"]))
            qs = [Question("count_total", "counting", "How many shapes are there in total?", n, "int"),
                  Question("count_color", "counting", f"How many {c} shapes are in the image?",
                           sum(s["color"] == c for s in sc["shapes"]), "int")]
            checks = gen.verify(img, sc, meta, qs)
            if not all(ch.passed for ch in checks):
                stats["rejected_sweep"] += 1
                continue
            tid = f"sweep-n{n:02d}-r{rep}"
            emit(tid, "shapes", 1, rep, sc, img, qs, checks, {"group": tid, "probe_kind": "sweep", "variant": f"n={n}", "sweep_n": n})
            stats["sweep"] += 1
    tasks_f.close()
    qs_f.close()
    manifest = {"name": "PixelProof counterfactual probes", "stats": dict(stats), "master_seed": master_seed,
                "n_tasks": sum(1 for _ in open(os.path.join(out_dir, "tasks.jsonl"))),
                "n_questions": sum(1 for _ in open(os.path.join(out_dir, "questions.jsonl"))),
                "families": sorted(REGISTRY), "generator_version": "1.0.0", "build_seconds": 0, "dataset_sha256": "",
                "cells": {}}
    with open(os.path.join(out_dir, "manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=2)
    return manifest


def analyze_probes(probe_dir: str) -> dict:
    qmeta = {}
    with open(os.path.join(probe_dir, "questions.jsonl")) as fh:
        for line in fh:
            q = json.loads(line)
            qmeta[q["qid"]] = q
    out = {}
    for model, run in load_runs(probe_dir).items():
        recs = {r["qid"]: r for r in run["records"]}
        base = {qmeta[q]["base_q"]: r for q, r in recs.items() if qmeta.get(q, {}).get("variant") == "base"}
        per = defaultdict(lambda: {"pairs": 0, "base_correct": 0, "var_correct": 0, "flips": 0, "answer_changed": 0,
                                   "broke": 0, "fixed": 0, "kind": ""})
        for qid, r in recs.items():
            m = qmeta.get(qid)
            if not m or m["probe_kind"] in ("base", "sweep"):
                continue
            b = base.get(m["base_q"])
            if not b:
                continue
            p = per[m["variant"]]
            p["kind"] = m["probe_kind"]
            p["pairs"] += 1
            p["base_correct"] += b["correct"]
            p["var_correct"] += r["correct"]
            p["flips"] += b["correct"] != r["correct"]
            p["broke"] += b["correct"] and not r["correct"]
            p["fixed"] += (not b["correct"]) and r["correct"]
            p["answer_changed"] += str(b.get("parsed")) != str(r.get("parsed"))
        variants = {}
        for v, p in per.items():
            n = max(p["pairs"], 1)
            variants[v] = {**p, "base_acc": p["base_correct"] / n, "var_acc": p["var_correct"] / n,
                           "flip_rate": p["flips"] / n, "answer_change_rate": p["answer_changed"] / n}
        inv = [p for p in per.values() if p["kind"] == "invariance"]
        pr = [p for p in per.values() if p["kind"] == "prompt"]
        prompt_consistency = (1 - sum(p["answer_changed"] for p in pr) / max(sum(p["pairs"] for p in pr), 1)) if pr else None
        tot = sum(p["pairs"] for p in inv) or 1
        sweep = defaultdict(lambda: [0, 0])
        preds = defaultdict(list)
        for qid, r in recs.items():
            m = qmeta.get(qid)
            if m and m["probe_kind"] == "sweep" and m["template"] == "count_total":
                sweep[m["sweep_n"]][0] += r["correct"]
                sweep[m["sweep_n"]][1] += 1
                if r.get("parsed") is not None:
                    preds[m["sweep_n"]].append(float(r["parsed"]))
        out[model] = {"kind": run["meta"].get("kind"), "variants": variants, "prompt_consistency": prompt_consistency,
                      "invariance_consistency": 1 - sum(p["answer_changed"] for p in inv) / tot,
                      "invariance_flip_rate": sum(p["flips"] for p in inv) / tot,
                      "counting_curve": {int(k): {"acc": v[0] / v[1], "n": v[1], "ci": wilson(*v),
                                                  "mean_pred": (sum(preds[k]) / len(preds[k])) if preds[k] else None}
                                           for k, v in sorted(sweep.items())}}
    with open(os.path.join(probe_dir, "probe_analysis.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    return out
