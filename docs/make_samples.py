"""Build samples/README.md: human-readable sample outputs taken straight from the shipped benchmark.

For the official Challenge 02 example (bar chart -> "which bar is highest?" -> auto-verify) and for one task of
every family it shows: the image, the known scene values, every question with its verified answer, the
independent pixel-verification evidence, and what the real models answered (graded automatically).

    python docs/make_samples.py
"""
import json
import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BENCH = os.path.join(ROOT, "bench")
OUT = os.path.join(ROOT, "samples")
MODELS = [("local:smolvlm-256m", "local_smolvlm-256m", "SmolVLM-256M"), ("local:smolvlm-500m", "local_smolvlm-500m", "SmolVLM-500M")]
FAM_NAME = {"bars": "Bar chart", "lines": "Line chart", "pie": "Pie chart", "shapes": "Shape scene", "table": "Data table",
            "clock": "Analog clock", "receipt": "GST invoice"}


def load():
    tasks = [json.loads(l) for l in open(os.path.join(BENCH, "tasks.jsonl"))]
    resp = {}
    for _, d, nice in MODELS:
        p = os.path.join(BENCH, "runs", d, "responses.jsonl")
        resp[nice] = {}
        if os.path.exists(p):
            for l in open(p):
                r = json.loads(l)
                resp[nice][r["qid"]] = r
    return tasks, resp


def short(s, n=70):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1] + "…"


def scene_facts(t):
    s = t["scene"]
    f = t["family"]
    if f == "bars":
        return "values: " + ", ".join(f"{c} = {v}" for c, v in zip(s["categories"], s["values"])) + f" ({s['metric']})"
    if f == "lines":
        return "; ".join(f"{k}: {v}" for k, v in s["series"].items()) + f" over {s['years'][0]}–{s['years'][-1]}"
    if f == "pie":
        return "slices: " + ", ".join(f"{n} {p}%" for n, p in zip(s["names"], s["pct"]))
    if f == "table":
        return "rows: " + ", ".join(s["names"]) + "; columns: " + ", ".join(s["columns"])
    if f == "clock":
        return f"time {s['h']}:{int(s['m']):02d}, numerals: {s['numerals']}, distractor second hand: {'yes' if s.get('second_angle') is not None else 'no'}"
    if f == "shapes":
        from collections import Counter
        c = Counter(f"{x['color']} {x['type']}" for x in s["shapes"])
        return f"{len(s['shapes'])} shapes: " + ", ".join(f"{n}× {k}" for k, n in c.most_common())
    if f == "receipt":
        e = s.get("error")
        return (f"{s['vendor']}, {len(s['items'])} line items, subtotal ₹{s['subtotal']}, GST {s['gst_rate']}%, total ₹{s['total']}; "
                f"planted error: {e if e else 'none (bill is correct)'}")
    return ""


def pick(tasks, resp, fam, d, want=None):
    cands = [t for t in tasks if t["family"] == fam and t["difficulty"] == d and t["verified"]]
    if fam == "receipt":
        cands = [t for t in cands if t["scene"].get("error")] or cands
    both = [t for t in cands if all(q["qid"] in resp["SmolVLM-500M"] for q in t["questions"])]
    pool = both or cands
    if want:
        pool = [t for t in pool if want(t)] or pool
    return pool[0]


def mark(r):
    if r is None:
        return "not run"
    if r.get("error"):
        return "error"
    v = r.get("parsed") if r.get("parsed") not in (None, "") else r.get("response")
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return ("✅ " if r.get("correct") else "❌ ") + short(v, 28)


def task_block(t, resp, title):
    img = os.path.join(BENCH, t["image"])
    rel = f"img/{t['task_id']}.png"
    im = Image.open(img).convert("RGB")
    im.thumbnail((640, 640))
    im.save(os.path.join(OUT, rel), optimize=True)
    L = [f"### {title}", "", f"`{t['task_id']}` · difficulty {t['difficulty']} · seed {t['seed']} · accepted after {t['attempts']} attempt(s)", "",
         f"<img src=\"{rel}\" width=\"520\">", "", f"**Known by construction:** {scene_facts(t)}", "",
         "| Question | Verified answer | " + " | ".join(n for _, _, n in MODELS) + " |", "|---|---|" + "---|" * len(MODELS)]
    for q in t["questions"]:
        ans = q["answer"]
        if q.get("tolerance"):
            ans = f"{ans} (±{q['tolerance']:g})"
        L.append(f"| {short(q['prompt'], 90)} | **{short(ans, 30)}** | " + " | ".join(mark(resp[n].get(q["qid"])) for _, _, n in MODELS) + " |")
    L += ["", "**Independent pixel verification (a separate code path reads the PNG back):**", ""]
    L += [f"- {'✅ PASS' if c['passed'] else '❌ FAIL'} `{c['name']}`: {c['detail']}" for c in t["checks"]]
    if t.get("rejections"):
        L += ["", "Rejected earlier attempts for this seed: " + "; ".join(short(r.get("reason", r) if isinstance(r, dict) else r, 80) for r in t["rejections"])]
    return L + [""]


def main():
    os.makedirs(os.path.join(OUT, "img"), exist_ok=True)
    tasks, resp = load()
    man = json.load(open(os.path.join(BENCH, "manifest.json")))
    L = ["# PixelProof: sample outputs", "",
         f"Taken directly from the shipped benchmark (`bench/`: {man['n_tasks']} verified images, {man['n_questions']} questions; "
         "regenerate with `python docs/make_samples.py`). Every answer below was computed from the scene spec **and** independently "
         "re-derived from the pixels before any model saw the image. Model answers are real outputs of SmolVLM-256M / 500M run "
         "offline, graded automatically (✅ correct, ❌ wrong). \"not run\" means that question was outside the 500M model's stratified subset.", "",
         "## 1. The official Challenge 02 example", "",
         "> *\"Generate a bar chart with known values, ask an AI model to identify the tallest bar, and automatically verify whether its answer is correct.\"*", "",
         "PixelProof does exactly this, plus one more step: before the question is used, it **measures every bar from the pixels** "
         "and rejects the chart if the tallest bar is not clearly separable (ties or near-equal bars are ambiguous to a human too).", ""]
    off = pick(tasks, resp, "bars", 2, want=lambda t: any(q["template"] == "max_category" and not resp["SmolVLM-256M"].get(q["qid"], {}).get("correct", True)
                                                           and resp["SmolVLM-500M"].get(q["qid"], {}).get("correct") for q in t["questions"]))
    L += task_block(off, resp, "Bar chart: “which category has the highest value?”")
    L += ["The same flow from code:", "", "```python",
          "from dataclasses import asdict",
          "from pixelproof.factory import generate_task",
          "from pixelproof.models import load_model",
          "from pixelproof.grading import grade",
          "",
          f"task = generate_task('bars', 2, {off['seed']})     # known values; rejected and resampled unless pixel-verified",
          "task.image.save('chart.png')",
          "q = asdict(next(q for q in task.questions if q.template == 'max_category'))",
          "reply = load_model('local:smolvlm-500m').answer(q, 'chart.png')    # or gemini:… / openai:… / xai:…",
          "print(q['answer'], '|', reply, '|', grade(q, reply))               # automatic verdict",
          "```", "",
          "## 2. One verified task from every family", ""]
    for fam in ["bars", "lines", "pie", "shapes", "table", "clock", "receipt"]:
        t = pick(tasks, resp, fam, 3 if fam == "receipt" else 2)
        if t["task_id"] == off["task_id"]:
            t = [x for x in tasks if x["family"] == fam and x["difficulty"] == 3 and x["verified"]][0]
        L += task_block(t, resp, FAM_NAME[fam])
    L += ["## 3. Where to find the rest", "",
          "| Output | File |", "|---|---|",
          "| all images | `bench/images/*.png` |",
          "| every task: scene spec, questions, pixel checks, rejection log | `bench/tasks.jsonl` |",
          "| flat VQA records | `bench/questions.jsonl` |",
          "| raw model replies + grades | `bench/runs/<model>/responses.jsonl` |",
          "| dashboard (leaderboard, per-skill, failures gallery) | `bench/report.html` |",
          "| validation evidence (mutation test, reproducibility, diversity, bias) | `bench/audit.json` |",
          "| error taxonomy | `bench/diagnosis.json` |",
          "| counterfactual probes | `probes/probe_analysis.json` |",
          "| naive-generator study | `naive_study/naive_study.json` |", ""]
    open(os.path.join(OUT, "README.md"), "w").write("\n".join(L))
    print("samples ->", os.path.join(OUT, "README.md"), "|", len(os.listdir(os.path.join(OUT, "img"))), "images")


if __name__ == "__main__":
    main()
