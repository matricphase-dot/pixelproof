"""Mutation testing of the verifiers.

Question: if the image and the claimed ground truth ever disagree (a rendering bug, a label bug),
do our pixel verifiers notice?  We inject a small, realistic corruption into the scene, re-render
it, and verify the corrupted image against the ORIGINAL truth. A good verifier must reject it.
"""
from __future__ import annotations

import copy

import numpy as np

from .core import REGISTRY, Reject, stable_seed
from .factory import generate_task
from .render import nice_axis


def mutate(family: str, scene: dict, rng: np.random.Generator) -> tuple[dict, str]:
    s = copy.deepcopy(scene)
    if family == "bars":
        i = int(rng.integers(0, len(s["values"])))
        ax, _ = nice_axis(max(s["values"]))
        delta = max(1, int(round(0.10 * ax)))
        s["values"][i] = s["values"][i] - delta if s["values"][i] > delta + 1 else s["values"][i] + delta
        return s, f"bar '{s['categories'][i]}' shifted by {delta}"
    if family == "lines":
        nm = list(s["series"])[int(rng.integers(0, len(s["series"])))]
        i = int(rng.integers(0, len(s["years"])))
        ax, _ = nice_axis(max(max(v) for v in s["series"].values()))
        delta = int(round(0.12 * ax))
        v = s["series"][nm][i]
        s["series"][nm][i] = v - delta if v - delta > 0 else v + delta
        return s, f"{nm}@{s['years'][i]} shifted by {delta}"
    if family == "pie":
        i = int(np.argmax(s["pct"]))
        j = int(np.argmin(s["pct"]))
        s["pct"][i] -= 5
        s["pct"][j] += 5
        return s, f"5pp moved from '{s['names'][i]}' to '{s['names'][j]}'"
    if family == "shapes":
        k = int(rng.integers(0, len(s["shapes"])))
        if rng.random() < 0.5 and len(s["shapes"]) > 1:
            gone = s["shapes"].pop(k)
            return s, f"removed a {gone['color']} {gone['type']}"
        others = [c for c in s["colors"] if c != s["shapes"][k]["color"]]
        old = s["shapes"][k]["color"]
        s["shapes"][k]["color"] = str(rng.choice(others))
        return s, f"recoloured a {old} {s['shapes'][k]['type']} to {s['shapes'][k]['color']}"
    if family == "table":
        col = s["columns"][int(rng.integers(0, len(s["columns"])))]
        r = int(rng.integers(0, len(s["names"])))
        step = 1.0 if s["decimals"][col] else 1
        s["data"][col][r] = round(s["data"][col][r] + step, 1)
        return s, f"cell {s['names'][r]}/{col} +{step}"
    if family == "clock":
        s["m"] = (s["m"] + 7) % 60
        return s, "minute hand moved by 7 minutes"
    if family == "receipt":
        r = int(rng.integers(0, len(s["qty"])))
        if rng.random() < 0.5:
            s["qty"][r] += 1
            return s, f"qty of '{s['items'][r]}' +1"
        s["total"] = round(s["total"] + 1.0, 2)
        return s, "total payable +1.00"
    raise ValueError(family)


def run_mutation_tests(families=None, per_family: int = 12, seed: int = 99) -> dict:
    families = families or sorted(REGISTRY)
    out = {"per_family": {}, "examples": []}
    tot = caught = 0
    for fam in families:
        gen = REGISTRY[fam]
        n = c = 0
        for i in range(per_family):
            d = 1 + i % 3
            task = generate_task(fam, d, stable_seed("mut", seed, fam, i) % (1 << 40))
            rng = np.random.default_rng(stable_seed("mutate", fam, i))
            bad_scene, desc = mutate(fam, task.scene, rng)
            try:
                img, _ = gen.render(bad_scene, np.random.default_rng(stable_seed("render", fam, i)), d)
            except Reject:
                continue
            checks = gen.verify(img, task.scene, task.meta, task.questions)
            detected = not all(ch.passed for ch in checks)
            n += 1
            c += detected
            if True:
                out["examples"].append({"family": fam, "task": task.task_id, "mutation": desc, "detected": detected,
                                        "failed_checks": [ch.name for ch in checks if not ch.passed]})
        out["per_family"][fam] = {"injected": n, "detected": c}
        tot += n
        caught += c
    out["injected"], out["detected"] = tot, caught
    out["detection_rate"] = round(caught / max(tot, 1), 4)
    return out
