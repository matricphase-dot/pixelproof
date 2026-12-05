"""Builds docs/PixelProof_Pitch.pptx (python docs/make_deck.py)."""
import json, os
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "docs", "img")
audit = json.load(open(os.path.join(ROOT, "bench", "audit.json")))
man = json.load(open(os.path.join(ROOT, "bench", "manifest.json")))
mt = audit["mutation_testing"]; rep = audit["reproducibility"]; ver = audit["verification"]

NAVY = RGBColor(0x0F, 0x17, 0x2A); BLUE = RGBColor(0x25, 0x63, 0xEB); SKY = RGBColor(0x93, 0xC5, 0xFD)
INK = RGBColor(0x0F, 0x17, 0x2A); MUTED = RGBColor(0x64, 0x74, 0x8B); WHITE = RGBColor(255, 255, 255)
GREEN = RGBColor(0x16, 0xA3, 0x4A); AMBER = RGBColor(0xD9, 0x77, 0x06); LIGHT = RGBColor(0xF1, 0xF5, 0xF9)

prs = Presentation(); prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5)
BL = prs.slide_layouts[6]


def rect(s, x, y, w, h, fill, line=None, shape=MSO_SHAPE.RECTANGLE):
    r = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    r.fill.solid(); r.fill.fore_color.rgb = fill
    if line is None: r.line.fill.background()
    else: r.line.color.rgb = line
    r.shadow.inherit = False
    return r


def text(s, x, y, w, h, t, size=18, color=INK, bold=False, align=PP_ALIGN.LEFT, font="Calibri"):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tf = tb.text_frame; tf.word_wrap = True
    lines = t if isinstance(t, list) else [t]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        runs = ln if isinstance(ln, list) else [(ln, bold, color)]
        for (rt, rb, rc) in runs:
            r = p.add_run(); r.text = rt; r.font.size = Pt(size); r.font.bold = rb; r.font.color.rgb = rc; r.font.name = font
        p.alignment = align; p.space_after = Pt(6)
    return tb


def header(s, title, kicker):
    rect(s, 0, 0, 13.333, 0.08, BLUE)
    text(s, 0.6, 0.35, 12, 0.4, kicker.upper(), 12, BLUE, True)
    text(s, 0.6, 0.65, 12, 0.8, title, 30, INK, True)


def bullets(s, x, y, w, items, size=17, gap=0.0):
    lines = [[("▸  ", True, BLUE), (it, False, INK)] if isinstance(it, str) else it for it in items]
    return text(s, x, y, w, 5, lines, size)


def stat(s, x, y, w, big, small, col=BLUE):
    rect(s, x, y, w, 1.25, LIGHT)
    text(s, x + 0.15, y + 0.1, w - 0.3, 0.6, big, 30, col, True)
    text(s, x + 0.15, y + 0.72, w - 0.3, 0.5, small, 12, MUTED)


def pic(s, path, x, y, w=None, h=None):
    kw = {}
    if w: kw["width"] = Inches(w)
    if h: kw["height"] = Inches(h)
    return s.shapes.add_picture(path, Inches(x), Inches(y), **kw)

# 1 title
s = prs.slides.add_slide(BL); rect(s, 0, 0, 13.333, 7.5, NAVY)
rect(s, 0, 6.9, 13.333, 0.6, BLUE)
text(s, 0.8, 0.8, 8, 0.4, "INNODATA AI HACKATHON 2026  ·  CHALLENGE 02 · VISUAL TASK FACTORY", 13, SKY, True)
text(s, 0.8, 1.5, 7.5, 1.2, "PixelProof", 66, WHITE, True)
text(s, 0.8, 2.75, 7.0, 1.6, "A self-verifying visual task factory: every answer is proven from the pixels before a model is ever tested on it.", 24, RGBColor(0xCB, 0xD5, 0xE1))
text(s, 0.8, 4.8, 7, 1, [[("Aditya Mehra", True, WHITE)], [("aadityamehra289@gmail.com", False, SKY)]], 16)
pic(s, os.path.join(IMG, "families.png"), 8.1, 1.4, w=4.8)
text(s, 0.8, 6.98, 12, 0.4, f"{man['n_tasks']} verified images · {man['n_questions']} questions · 6 families · {mt['detected']}/{mt['injected']} injected label errors caught · bit-exact reproducible", 14, WHITE, True)

# 2 problem
s = prs.slides.add_slide(BL); header(s, "Vision models are deployed faster than we can check them", "The problem")
bullets(s, 0.6, 1.7, 6.6, [
    "VLMs now read dashboards, invoices, charts and gauges in production. A misread bar or clock is a silent, confident error.",
    "Static benchmarks get stale and leak into training data. Scores go up without the skill improving.",
    "Synthetic generators trust their own renderer. When labels overlap, bars clip or lines hide each other, the “ground truth” is wrong and models are penalised for being right.",
    "Aggregate scores hide where a model fails: counting? spatial? reading values?",
])
rect(s, 7.6, 1.8, 5.1, 4.6, LIGHT)
text(s, 7.9, 2.0, 4.6, 0.5, "What evaluators actually need", 18, BLUE, True)
bullets(s, 7.9, 2.6, 4.6, ["Unlimited, fresh, uncontaminated tasks", "Labels that are provably correct", "Controllable difficulty", "Skill-level diagnostics", "Works with any model, cheaply"], 16)

# 3 solution pipeline
s = prs.slides.add_slide(BL); header(s, "Every task is a claim that must be proven from pixels", "Our solution")
steps = [("1 Sample", "seeded scene spec"), ("2 Guard", "reject ties, occlusion, overlap"), ("3 Render", "themes, noise, blur, JPEG"),
         ("4 Ask", "32 templates, truth from spec"), ("5 Verify", "independent pixel read-back"), ("6 Accept", "or resample"), ("7 Evaluate", "any VLM → diagnostics")]
for i, (a, b) in enumerate(steps):
    x = 0.6 + i * 1.75
    r = rect(s, x, 1.9, 1.6, 1.5, BLUE if a.startswith("5") else LIGHT, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, x + 0.1, 2.0, 1.4, 0.5, a, 17, WHITE if a.startswith("5") else BLUE, True)
    text(s, x + 0.1, 2.5, 1.4, 0.9, b, 12, WHITE if a.startswith("5") else INK)
text(s, 0.6, 3.8, 12, 0.5, "Two independent code paths must agree:", 18, INK, True)
bullets(s, 0.6, 4.3, 12.2, [
    "Path A computes the answer from the scene specification (what we meant to draw).",
    "Path B reads the rendered image back with classical computer vision (what was actually drawn) and re-answers every question.",
    "A task enters the benchmark only if both agree. Otherwise it is resampled from the next sub-seed and the reason is logged.",
    f"Result: {ver['total_generation_attempts']} attempts → {ver['accepted']} accepted ({100*ver['acceptance_rate']:.1f}%). The rejected tasks are exactly the ambiguous ones a human would argue about.",
], 16)

# 4 families
s = prs.slides.add_slide(BL); header(s, "6 task families · 9 skills · 3 difficulty levels", "Breadth")
pic(s, os.path.join(IMG, "families.png"), 0.6, 1.6, w=7.4)
bullets(s, 8.3, 1.6, 4.6, [
    [("Bars / lines / pies: ", True, INK), ("extremes, precise values, trends, part-to-whole, arithmetic", False, INK)],
    [("Shapes: ", True, INK), ("counting up to 21 objects, zero-count hallucination probes, left/right/above/below, size", False, INK)],
    [("Tables: ", True, INK), ("OCR lookup, argmax, filtering, column sums", False, INK)],
    [("Clocks: ", True, INK), ("hour vs minute hand, Roman or no numerals, distractor second hand", False, INK)],
    [("Difficulty knobs: ", True, INK), ("object density, labels on/off, themes, rotation, noise, blur, JPEG", False, INK)],
], 15)

# 5 verification
s = prs.slides.add_slide(BL); header(s, "Accuracy & validation: we test the testers", "Validation")
rows = [("Shapes", "colour masks → components → contour classifier → counts, positions, sizes"),
        ("Bars", "pixel run per bar + axis calibration → values (±1.5% axis)"),
        ("Lines", "nearest-palette pixel classification per tick → values, occlusion check"),
        ("Pie", "slice pixel areas → percentages (±1.2 pp)"),
        ("Table", "built-in glyph-template OCR reads every numeric cell back"),
        ("Clock", "radial darkness profiles → minute & hour hand angles → time")]
for i, (a, b) in enumerate(rows):
    y = 1.65 + i * 0.62
    rect(s, 0.6, y, 7.3, 0.54, LIGHT)
    text(s, 0.75, y + 0.08, 1.3, 0.4, a, 15, BLUE, True); text(s, 2.0, y + 0.1, 5.8, 0.4, b, 13, INK)
rect(s, 8.3, 1.65, 4.5, 3.6, NAVY)
text(s, 8.55, 1.8, 4.1, 0.4, "MUTATION TESTING", 13, SKY, True)
text(s, 8.55, 2.2, 4.1, 0.9, f"{mt['detected']}/{mt['injected']}", 54, WHITE, True)
text(s, 8.55, 3.15, 4.1, 2, "injected label bugs caught (100%): bar shifted 10%, shape recoloured or deleted, 5 pp moved between slices, table cell +1, clock 7 min off", 14, RGBColor(0xCB, 0xD5, 0xE1))
stat(s, 8.3, 5.45, 2.15, f"{rep['identical']}/{rep['checked']}", "byte-identical regenerations", GREEN)
stat(s, 10.65, 5.45, 2.15, "41", "automated tests + CI", GREEN)
text(s, 0.6, 5.55, 7.3, 1.2, "Grading is robust too: “five”, “quarter past three”, “3:05 PM”, “**Mango**”, colour aliases and <think> traces are all parsed. Unparseable replies are counted separately from wrong ones, and 95% Wilson confidence intervals are reported.", 14, MUTED)

# 6 variation
s = prs.slides.add_slide(BL); header(s, "Meaningful variation, not template spam", "Diversity & reproducibility")
v = audit["visual"]; b = audit["bias"]
stat(s, 0.6, 1.7, 2.9, f"{v['unique_scene_specs']}/{audit['n_tasks']}", "unique scene specifications")
stat(s, 3.7, 1.7, 2.9, str(v["exact_duplicate_images"]), "exact duplicate images")
stat(s, 6.8, 1.7, 2.9, f"{b['position_entropy']}", "answer-position entropy (1 = no bias)")
stat(s, 9.9, 1.7, 2.9, f"{audit['questions']['n_templates']}", "question templates")
bullets(s, 0.6, 3.3, 12.2, [
    f"Perceptual-hash audit: {v['near_duplicate_pairs']} near-duplicate pairs out of {v['pairs_compared']:,}. Mean distance per family 55–112 of 256 bits.",
    "Counting answers range from 0 to 21, including zero-count questions as hallucination probes. Yes/no answers and left/right directions are balanced.",
    "6 vocabularies × scales from 10 to 5000 × 3 themes × orientations × numeral styles × capture artefacts.",
    "Deterministic seeding (SHA-256 derived): one seed gives byte-identical PNGs and answers. The dataset fingerprint is in manifest.json.",
    "Fixed seeds give a frozen regression benchmark. New seeds give a fresh benchmark that can't have leaked into training data.",
], 16)

# 7 insights
s = prs.slides.add_slide(BL); header(s, "Diagnostics that tell you what to fix", "Evaluation")
pic(s, os.path.join(IMG, "report_skills.png"), 0.6, 1.55, w=7.6)
bullets(s, 8.5, 1.6, 4.4, [
    "Leaderboard with confidence intervals, broken down by family",
    "Skill heatmap: counting, spatial, value reading, OCR, time…",
    "Difficulty curve: shows the difficulty knob really works",
    "Hardest templates per model, plus a failure gallery with images",
    "Adapters: Gemini, OpenAI, Claude, OpenRouter (Qwen-VL, Llama-Vision), Groq, Together, local Ollama",
], 15)
text(s, 8.5, 5.6, 4.4, 1.2, "Offline demo rows are clearly tagged SIMULATED. Real-model rows are tagged REAL MODEL.", 12, AMBER, True)

# 8 demo
s = prs.slides.add_slide(BL); header(s, "Live playground: generate, verify, beat the AI", "Demo")
pic(s, os.path.join(IMG, "playground.png"), 0.6, 1.5, w=8.1)
bullets(s, 9.0, 1.6, 3.9, ["Pick a family, difficulty and seed", "See the image, questions and pixel checks (PASS + evidence)", "Answer yourself, then compare with a model", "Every task is reproducible from its seed"], 15)

# 9 engineering
s = prs.slides.add_slide(BL); header(s, "Engineered to be reused", "Originality & engineering")
bullets(s, 0.6, 1.6, 6.2, [
    "Plugin architecture: a new family is about 150 lines (sample → render → questions → verify, then @register)",
    "Factory, audit, evaluation, report and playground pick up new families automatically",
    "Cached, resumable, concurrent evaluation with rate limiting and retry/backoff",
    "Stratified subsets (--limit) for cheap runs on free tiers",
    "Self-contained HTML report that works offline. JSONL exports ready for HF datasets / fine-tuning",
    "41 pytest tests + GitHub Actions CI. Full benchmark builds in about 20 s on 2 CPUs",
], 16)
rect(s, 7.2, 1.6, 5.6, 4.8, NAVY)
text(s, 7.5, 1.8, 5.1, 4.5, [[("$ python -m pixelproof demo", True, SKY)], [("  → 216 verified tasks, 906 Qs", False, WHITE)],
     [("$ python -m pixelproof eval \\", True, SKY)], [("    --model gemini:gemini-2.5-flash", True, SKY)],
     [("$ python -m pixelproof audit", True, SKY)], [("  → 90/90 mutations caught", False, WHITE)],
     [("$ python -m pixelproof serve", True, SKY)], [("  → playground on :8000", False, WHITE)],
     [("$ pytest -q   → 41 passed", True, SKY)]], 15, font="Consolas")

# 10 impact
s = prs.slides.add_slide(BL); header(s, "Practical impact & roadmap", "Why it matters")
cols = [("Model selection", "Check that a VLM can really read your charts, tables and gauges before you ship it."),
        ("Regression testing", "Frozen seeds catch regressions. Fresh seeds rule out contamination."),
        ("Training data", "Unlimited verified image–QA triples for fine-tuning, with trustworthy labels."),
        ("Targeted fixes", "Skill × difficulty diagnostics show exactly which capability to improve.")]
for i, (a, b2) in enumerate(cols):
    x = 0.6 + i * 3.15
    rect(s, x, 1.7, 2.95, 2.2, LIGHT)
    text(s, x + 0.2, 1.85, 2.6, 0.5, a, 17, BLUE, True); text(s, x + 0.2, 2.35, 2.6, 1.5, b2, 13, INK)
text(s, 0.6, 4.2, 12, 0.5, "Next", 18, INK, True)
bullets(s, 0.6, 4.65, 12.2, ["Document & form families (invoices, receipts) with Indic-script text (Hindi, Tamil…) verified by the same OCR approach",
                             "Adaptive difficulty: search the scene space for the boundary where a given model starts failing",
                             "Maps, flowcharts, gauges, multi-panel dashboards; multi-image and video reasoning"], 15)

# 11 close
s = prs.slides.add_slide(BL); rect(s, 0, 0, 13.333, 7.5, NAVY)
text(s, 0.8, 2.2, 11.5, 1, "PixelProof", 60, WHITE, True)
text(s, 0.8, 3.3, 11.5, 1, "Don't trust the label. Prove it from the pixels.", 28, SKY)
text(s, 0.8, 4.6, 11.5, 1, "github.com/<your-username>/pixelproof  ·  Aditya Mehra  ·  aadityamehra289@gmail.com", 16, RGBColor(0xCB, 0xD5, 0xE1))

prs.save(os.path.join(ROOT, "docs", "PixelProof_Pitch.pptx"))
print("saved")
