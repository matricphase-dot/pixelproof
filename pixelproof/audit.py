"""Benchmark quality audit: diversity, answer-bias balance, reproducibility, verification stats."""
from __future__ import annotations

import json
import math
import os
from collections import Counter, defaultdict

import numpy as np
from PIL import Image

from .core import png_bytes, sha256_bytes
from .factory import generate_task, load_questions, load_tasks


def dhash(path: str, size: int = 16) -> int:
    im = Image.open(path).convert("L").resize((size + 1, size), Image.LANCZOS)
    a = np.asarray(im, dtype=np.int16)
    bits = (a[:, 1:] > a[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def norm_entropy(counter: Counter) -> float:
    n = sum(counter.values())
    if n == 0 or len(counter) < 2:
        return 0.0
    h = -sum((c / n) * math.log(c / n) for c in counter.values() if c)
    return h / math.log(len(counter))


def run_audit(bench_dir: str, repro_samples: int = 2) -> dict:
    tasks = load_tasks(bench_dir)
    qs = load_questions(bench_dir)
    manifest = json.load(open(os.path.join(bench_dir, "manifest.json")))

    # --- visual diversity (perceptual hash distances)
    hashes = {t["task_id"]: dhash(os.path.join(bench_dir, t["image"])) for t in tasks}
    fam_of = {t["task_id"]: t["family"] for t in tasks}
    ids = list(hashes)
    H = np.packbits(np.array([[int(b) for b in f"{hashes[i]:0256b}"] for i in ids], dtype=np.uint8), axis=1)
    POP = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint16)
    D = np.zeros((len(ids), len(ids)), dtype=np.uint16)
    for k in range(len(ids)):                       # memory-friendly popcount of XORs
        D[k] = POP[H[k] ^ H].sum(-1)
    iu = np.triu_indices(len(ids), 1)
    near_dupes = int((D[iu] <= 12).sum())
    per_family = {}
    for fam in sorted(set(fam_of.values())):
        idx = [k for k, i in enumerate(ids) if fam_of[i] == fam]
        sub = D[np.ix_(idx, idx)][np.triu_indices(len(idx), 1)]
        per_family[fam] = {"mean_dhash_distance": round(float(sub.mean()), 2) if len(sub) else 0,
                           "min_dhash_distance": int(sub.min()) if len(sub) else 0}
    exact_dupes = len(tasks) - len({t["image_sha256"] for t in tasks})

    # --- question / answer diversity & bias
    templates = Counter(f"{q['family']}/{q['template']}" for q in qs)
    unique_prompts = len({(q["image"], q["prompt"]) for q in qs})
    pos = Counter()
    yes = Counter()
    per_template_answers = defaultdict(Counter)
    for q in qs:
        per_template_answers[f"{q['family']}/{q['template']}"][str(q["answer"])] += 1
        if q["answer_type"] == "choice" and q.get("choices") and len(q["choices"]) > 2 and q["template"] not in ("peak_year",):
            # relative position of the correct option among listed options (detects position bias)
            i = [str(c) for c in q["choices"]].index(str(q["answer"]))
            pos[min(int(4 * i / len(q["choices"])), 3)] += 1
        if q["answer_type"] == "yesno":
            yes[q["answer"]] += 1
    lr = Counter(q["answer"] for q in qs if q["template"] in ("relative_lr", "relative_ab", "trend"))
    count_answers = Counter(int(q["answer"]) for q in qs if q["skill"] == "counting")

    # --- scene parameter coverage
    themes = Counter(t["scene"].get("theme", "n/a") for t in tasks)
    n_objects = Counter(len(t["scene"]["shapes"]) for t in tasks if t["family"] == "shapes")

    # --- reproducibility: regenerate a sample from seeds and compare bytes + answers
    repro = {"checked": 0, "identical": 0, "mismatches": []}
    seen = Counter()
    for t in tasks:
        key = (t["family"], t["difficulty"])
        if seen[key] >= repro_samples:
            continue
        seen[key] += 1
        t2 = generate_task(t["family"], t["difficulty"], t["seed"])
        same = sha256_bytes(png_bytes(t2.image)) == t["image_sha256"] and \
            [q.answer for q in t2.questions] == [q["answer"] for q in t["questions"]]
        repro["checked"] += 1
        repro["identical"] += int(same)
        if not same:
            repro["mismatches"].append(t["task_id"])

    # --- verification statistics
    cells = manifest["cells"]
    total_attempts = sum(c["attempts"] for c in cells.values())
    rej = Counter()
    for c in cells.values():
        rej.update(c["rejections"])
    checks = Counter()
    for t in tasks:
        for c in t["checks"]:
            checks[c["name"]] += 1

    from .mutation import run_mutation_tests
    mutation = run_mutation_tests(per_family=15)

    result = {
        "n_tasks": len(tasks), "n_questions": len(qs),
        "mutation_testing": mutation,
        "visual": {"exact_duplicate_images": exact_dupes, "near_duplicate_pairs": near_dupes, "near_duplicate_rule": "256-bit dHash distance <= 12",
                   "unique_scene_specs": len({json.dumps(t["scene"], sort_keys=True) for t in tasks}),
                   "pairs_compared": int(len(iu[0])), "per_family": per_family},
        "questions": {"templates": dict(templates), "n_templates": len(templates),
                      "unique_image_prompt_pairs": unique_prompts,
                      "template_entropy": round(norm_entropy(templates), 3)},
        "bias": {"choice_answer_position_quartiles": dict(sorted(pos.items())),
                 "position_entropy": round(norm_entropy(pos), 3),
                 "yes_no": dict(yes), "binary_direction_answers": dict(lr),
                 "counting_answer_histogram": dict(sorted(count_answers.items()))},
        "coverage": {"themes": dict(themes), "shapes_objects_per_scene": dict(sorted(n_objects.items()))},
        "reproducibility": repro,
        "verification": {"total_generation_attempts": total_attempts, "accepted": len(tasks),
                         "acceptance_rate": round(len(tasks) / max(total_attempts, 1), 3),
                         "rejections_by_reason": dict(rej), "checks_passed_on_accepted": dict(checks),
                         "per_cell_acceptance": {k: v["acceptance_rate"] for k, v in cells.items()}},
    }
    with open(os.path.join(bench_dir, "audit.json"), "w") as fh:
        json.dump(result, fh, indent=2)
    return result
