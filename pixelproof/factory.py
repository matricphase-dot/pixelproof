"""The factory: deterministic generation + rejection sampling + verification gate + export."""
from __future__ import annotations

import hashlib
import json
import os
import time
from collections import Counter, defaultdict
from dataclasses import asdict

import numpy as np

from . import generators  # noqa: F401  (registers all generators)
from .core import REGISTRY, Reject, Task, png_bytes, sha256_bytes, stable_seed

VERSION = "1.0.0"


def generate_task(family: str, difficulty: int, seed: int, max_attempts: int = 30) -> Task:
    """Generate ONE verified task. Fully determined by (family, difficulty, seed)."""
    gen = REGISTRY[family]
    rejections: list[str] = []
    for attempt in range(max_attempts):
        rng = np.random.default_rng(stable_seed(family, difficulty, seed, attempt))
        try:
            scene = gen.sample(rng, difficulty)
            img, meta = gen.render(scene, rng, difficulty)
            qs = gen.questions(scene, rng, difficulty)
            if not qs:
                raise Reject("no unambiguous question could be asked")
        except Reject as e:
            rejections.append(f"ambiguity_guard: {e}")
            continue
        checks = gen.verify(img, scene, meta, qs)
        if checks and all(c.passed for c in checks):
            tid = f"{family}-d{difficulty}-{seed:x}"[:40]
            for i, q in enumerate(qs):
                q.qid = f"{tid}-q{i}"
            task = Task(tid, family, difficulty, seed, scene, qs, meta, checks, attempt + 1, rejections, img)
            task.image_sha256 = sha256_bytes(png_bytes(img))
            return task
        failed = [c.name for c in checks if not c.passed]
        rejections.append("verification_failed: " + ",".join(failed))
    raise RuntimeError(f"{family} d{difficulty} seed {seed}: no verified task after {max_attempts} attempts: {rejections[-3:]}")


def build_benchmark(out_dir: str, n_per_cell: int = 10, families=None, difficulties=(1, 2, 3),
                    master_seed: int = 2026, progress: bool = True) -> dict:
    families = families or sorted(REGISTRY)
    os.makedirs(os.path.join(out_dir, "images"), exist_ok=True)
    t0 = time.time()
    tasks_f = open(os.path.join(out_dir, "tasks.jsonl"), "w")
    qs_f = open(os.path.join(out_dir, "questions.jsonl"), "w")
    stats = defaultdict(lambda: {"tasks": 0, "questions": 0, "attempts": 0, "rejections": Counter()})
    digest = hashlib.sha256()
    n_tasks = n_q = 0
    for fam in families:
        for d in difficulties:
            for i in range(n_per_cell):
                seed = stable_seed(master_seed, fam, d, i) % (1 << 40)
                task = generate_task(fam, d, seed)
                png = png_bytes(task.image)
                rel = f"images/{task.task_id}.png"
                with open(os.path.join(out_dir, rel), "wb") as fh:
                    fh.write(png)
                rec = task.to_record()
                rec["image"] = rel
                tasks_f.write(json.dumps(rec) + "\n")
                for q in task.questions:
                    qrec = asdict(q)
                    qrec.update({"task_id": task.task_id, "family": fam, "difficulty": d, "image": rel,
                                 "full_prompt": q.full_prompt()})
                    qs_f.write(json.dumps(qrec, default=str) + "\n")
                    digest.update(json.dumps([q.qid, q.answer], default=str).encode())
                digest.update(task.image_sha256.encode())
                s = stats[f"{fam}/d{d}"]
                s["tasks"] += 1
                s["questions"] += len(task.questions)
                s["attempts"] += task.attempts
                for r in task.rejections:
                    s["rejections"][r.split(":")[0]] += 1
                n_tasks += 1
                n_q += len(task.questions)
            if progress:
                print(f"  {fam:<7} d{d}: {n_per_cell} tasks ✓  ({time.time() - t0:.1f}s)", flush=True)
    tasks_f.close()
    qs_f.close()
    manifest = {
        "name": "PixelProof benchmark",
        "generator_version": VERSION,
        "master_seed": master_seed,
        "n_per_cell": n_per_cell,
        "families": families,
        "difficulties": list(difficulties),
        "n_tasks": n_tasks,
        "n_questions": n_q,
        "dataset_sha256": digest.hexdigest(),
        "build_seconds": round(time.time() - t0, 1),
        "cells": {k: {**v, "rejections": dict(v["rejections"]),
                      "acceptance_rate": round(v["tasks"] / max(v["attempts"], 1), 3)} for k, v in stats.items()},
    }
    with open(os.path.join(out_dir, "manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=2)
    return manifest


def load_tasks(bench_dir: str) -> list[dict]:
    with open(os.path.join(bench_dir, "tasks.jsonl")) as fh:
        return [json.loads(l) for l in fh]


def load_questions(bench_dir: str) -> list[dict]:
    with open(os.path.join(bench_dir, "questions.jsonl")) as fh:
        return [json.loads(l) for l in fh]
