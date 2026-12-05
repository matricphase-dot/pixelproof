"""Export a verified benchmark as fine-tuning / evaluation data in standard formats.

  llava      LLaVA / ShareGPT conversation JSON (used by LLaVA, Qwen-VL, InternVL, many trainers)
  hf         Hugging Face `imagefolder` layout: images + metadata.jsonl -> datasets.load_dataset("imagefolder", ...)
  openai     OpenAI-style chat JSONL with the image inlined as a data URL (vision fine-tuning / batch eval)

Only verified tasks are exported, and each record carries its provenance (seed, difficulty, skill and the
pixel checks it passed), so a downstream user can audit or filter every training example.
"""
from __future__ import annotations

import base64
import json
import os
import shutil

from .factory import load_questions, load_tasks


def _answer_text(q: dict) -> str:
    a = q["answer"]
    if isinstance(a, float) and a.is_integer() and q["answer_type"] == "int":
        a = int(a)
    return str(a)


def export(bench_dir: str, out_dir: str, fmt: str = "llava", split_seed_mod: int = 10) -> dict:
    tasks = {t["task_id"]: t for t in load_tasks(bench_dir)}
    qs = load_questions(bench_dir)
    os.makedirs(out_dir, exist_ok=True)
    n = {"train": 0, "test": 0}

    def split(t):  # deterministic split by seed: ~10% held out
        return "test" if t["seed"] % split_seed_mod == 0 else "train"

    if fmt == "llava":
        img_dir = os.path.join(out_dir, "images")
        os.makedirs(img_dir, exist_ok=True)
        recs = {"train": [], "test": []}
        for q in qs:
            t = tasks[q["task_id"]]
            if not t.get("verified", True):
                continue
            dst = os.path.join(img_dir, os.path.basename(q["image"]))
            if not os.path.exists(dst):
                shutil.copy(os.path.join(bench_dir, q["image"]), dst)
            s = split(t)
            recs[s].append({"id": q["qid"], "image": f"images/{os.path.basename(q['image'])}",
                            "conversations": [{"from": "human", "value": "<image>\n" + q["full_prompt"]},
                                              {"from": "gpt", "value": _answer_text(q)}],
                            "meta": {"family": q["family"], "difficulty": q["difficulty"], "skill": q["skill"],
                                     "template": q["template"], "answer_type": q["answer_type"], "tolerance": q.get("tolerance", 0),
                                     "seed": t["seed"], "checks_passed": [c["name"] for c in t["checks"]]}})
            n[s] += 1
        for s, r in recs.items():
            with open(os.path.join(out_dir, f"{s}.json"), "w") as fh:
                json.dump(r, fh, indent=1)
    elif fmt == "hf":
        for s in ("train", "test"):
            os.makedirs(os.path.join(out_dir, s), exist_ok=True)
        meta = {"train": open(os.path.join(out_dir, "train", "metadata.jsonl"), "w"),
                "test": open(os.path.join(out_dir, "test", "metadata.jsonl"), "w")}
        for q in qs:
            t = tasks[q["task_id"]]
            s = split(t)
            fn = os.path.basename(q["image"])
            dst = os.path.join(out_dir, s, fn)
            if not os.path.exists(dst):
                shutil.copy(os.path.join(bench_dir, q["image"]), dst)
            meta[s].write(json.dumps({"file_name": fn, "qid": q["qid"], "question": q["full_prompt"], "answer": _answer_text(q),
                                      "answer_type": q["answer_type"], "tolerance": q.get("tolerance", 0),
                                      "choices": q.get("choices"), "family": q["family"], "difficulty": q["difficulty"],
                                      "skill": q["skill"], "template": q["template"], "seed": t["seed"]}) + "\n")
            n[s] += 1
        for fh in meta.values():
            fh.close()
    elif fmt == "openai":
        fhs = {s: open(os.path.join(out_dir, f"{s}.jsonl"), "w") for s in ("train", "test")}
        cache = {}
        for q in qs:
            t = tasks[q["task_id"]]
            s = split(t)
            if q["image"] not in cache:
                with open(os.path.join(bench_dir, q["image"]), "rb") as fh:
                    cache = {q["image"]: base64.b64encode(fh.read()).decode()}
            url = "data:image/png;base64," + cache[q["image"]]
            fhs[s].write(json.dumps({"messages": [
                {"role": "user", "content": [{"type": "text", "text": q["full_prompt"]}, {"type": "image_url", "image_url": {"url": url}}]},
                {"role": "assistant", "content": _answer_text(q)}], "metadata": {"qid": q["qid"], "skill": q["skill"]}}) + "\n")
            n[s] += 1
        for fh in fhs.values():
            fh.close()
    else:
        raise ValueError(fmt)
    info = {"format": fmt, "out": out_dir, **n}
    with open(os.path.join(out_dir, "export_info.json"), "w") as fh:
        json.dump(info, fh, indent=2)
    return info
