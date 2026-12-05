# PixelProof: a self-verifying Visual Task Factory

**Innodata AI Hackathon 2026 · Challenge 02: Visual Task Factory**

> Multimodal models can describe images, read charts and answer visual questions. **How often are they actually right?**
> PixelProof generates unlimited synthetic visual tasks whose answers are **known by construction and then independently re-derived from the rendered pixels**. Only tasks that pass that second check go into the benchmark. It then scores any vision-language model and shows exactly where it fails.

![Task families](docs/img/families.png)

| | |
|---|---|
| **6 task families** | bar charts · line charts · pie charts · shape scenes · data tables · analog clocks |
| **9 visual skills** | counting · comparison · value reading · OCR lookup · spatial relations · existence (hallucination probe) · time reading · multi-step reasoning · trend |
| **3 difficulty levels** | each one changes object count, density, labels, themes, rotation, and noise/blur/JPEG |
| **32 question templates** | e.g. *"How many purple stars?"*, *"What was the value of the South series in 2016?"*, *"What time is shown?"* |
| **Independent verification** | colour masks, contour shape classifier, bar/line pixel read-back, pie pixel areas, glyph OCR, clock-hand angle detection |
| **Validated verifiers** | mutation testing: **90/90 injected label errors caught (100%)** |
| **Reproducible** | same seed → **byte-identical PNG + answers** (36/36 regenerations checked); dataset SHA-256 fingerprint |
| **Any model** | Gemini · OpenAI · Claude · OpenRouter (Qwen-VL, Llama-Vision, Pixtral…) · Groq · Together · local Ollama · any OpenAI-compatible server |

---

## Quick start (about 30 seconds, no API key needed)

```bash
pip install -r requirements.txt
python -m pixelproof demo            # generate → evaluate → audit → bench/report.html
python -m pixelproof serve           # interactive playground on http://localhost:8000
python -m pytest -q                  # 41 tests: verification, reproducibility, grader, mutation
```

### Evaluate a real model

```bash
# Google Gemini has a free tier. Get a key at https://aistudio.google.com/apikey
export GEMINI_API_KEY=...
python -m pixelproof eval --model gemini:gemini-2.5-flash --limit 240 --rpm 9
python -m pixelproof report                      # leaderboard now includes the real model

# others
python -m pixelproof eval --model openai:gpt-4o-mini                       # OPENAI_API_KEY
python -m pixelproof eval --model openrouter:qwen/qwen2.5-vl-72b-instruct  # OPENROUTER_API_KEY
python -m pixelproof eval --model anthropic:claude-sonnet-4-5              # ANTHROPIC_API_KEY
python -m pixelproof eval --model ollama:qwen2.5vl:7b                      # free, local
```

Runs are **cached and resumable**: re-running skips questions that are already answered, and failed or rate-limited calls are retried. `--limit N` takes a stratified subset (equal coverage of every family × difficulty).

---

## Why a task factory needs a *verifier*

A synthetic benchmark is only as good as its labels. A typical generator writes `answer = max(values)` and trusts the renderer. But renderers have bugs: labels overlap, bars get clipped, a line hides another, two slices share a colour, clock hands sit on top of each other. Then the "ground truth" is wrong, and models get penalised for being right.

PixelProof treats every task as a claim that has to be proven from the pixels:

```
 seed ─► 1 sample scene ─► 2 ambiguity guards ─► 3 render ─► 4 ask questions ─► 5 VERIFY FROM PIXELS ─► 6 accept / resample
          (values, objects,   (ties, near-equal     (themes,     (truth computed     (independent code path      (only tasks whose pixel
           style, knobs)       values, occlusion,     noise,       from the spec)      reads the image back)       evidence re-derives every
                               overlapping hands)     blur, JPEG)                                                  answer are kept)
```

| Family | How the verifier reads the answer back from the **pixels** |
|---|---|
| Shapes | per-colour masks → connected components → contour classifier (vertices, solidity, enclosing-circle fill) → counts, positions, sizes; every question is re-answered from the blobs |
| Bar charts | scans each bar's colour run from the baseline, converts pixels to values via axis calibration (max error 1.5% of the axis) |
| Line charts | nearest-palette colour classification per tick column → value per point; checks that no point is hidden by another series |
| Pie charts | pixel area of each slice colour inside the disk → percentage (≤ 1.2 pp) |
| Tables | built-in **glyph-template OCR** (normalised cross-correlation, with splitting of touching glyphs) reads every numeric cell back |
| Clocks | radial darkness profiles in two radius bands separate the minute hand from the hour hand → angles → time |

**We also check the checkers.** `pixelproof/mutation.py` injects realistic label bugs, re-renders the image, and verifies it against the *original* truth. Examples: a bar shifted by 10% of the axis, a shape recoloured or deleted, 5 percentage points moved between pie slices, a table cell +1, a clock 7 minutes off. **Result: 90/90 caught.**

---

## Meaningful variation (not template spam)

* **Scene space:** random categories (6 vocabularies), scales (10 to 5000), 1–4 line series, 3–21 shapes, 3 themes (light / paper / dark), horizontal vs vertical bars, Arabic / Roman / no clock numerals, distractor second hands, rotation, capture noise.
* **Audit (`python -m pixelproof audit`):** 216/216 unique scene specs, 0 exact duplicate images, 10 near-duplicate pairs out of 23,220 (mostly clocks, which share a face by design and differ in the hands that matter), and a mean 256-bit perceptual-hash distance of 55–112 bits per family.
* **No answer shortcuts:** correct-option position entropy is 0.97 (1 = perfectly uniform), yes/no answers are balanced, and counting answers range from 0 to 21. That includes **zero-count questions** (e.g. "How many green stars?" when there are none) to catch hallucination.
* **A difficulty knob that works:** accuracy falls from easy to medium to hard for every non-trivial model (see the report).

---

## Fair, robust grading

`pixelproof/grading.py` extracts answers deterministically from free-form replies:

* "There are **five** red circles" → 5
* "quarter past three" → 3:15
* "3:05 PM" → 3:05 (compared on a 12-hour clock)
* "**Mango**" → Mango
* colour aliases (violet → purple)
* `<think>` reasoning traces are stripped

Each answer type has its own tolerance, set by difficulty: exact when values are labelled, ±4–6% of the axis when values must be estimated, ±1–2 minutes on hard clocks. *Unparseable* replies are counted separately from *wrong* ones. Accuracy is reported with 95% Wilson confidence intervals.

---

## Outputs

```
bench/
  images/*.png            verified task images
  tasks.jsonl             scene spec, questions, verification checks, attempts, rejection log
  questions.jsonl         flat VQA records (image, prompt, answer, type, tolerance, skill, difficulty)
  manifest.json           seed, version, per-cell acceptance rate, dataset SHA-256
  audit.json              diversity, bias, reproducibility, mutation-test results
  runs/<model>/responses.jsonl
  report.html             self-contained dashboard (works offline)
```

![Report](docs/img/report_top.png)
![Playground](docs/img/playground.png)

> **About the bundled numbers:** the leaderboard shipped in `bench/report.html` contains `oracle` (a grader sanity check, 100%), `random` (chance) and two **SIMULATED** profiles (`sim:frontier`, `sim:small`). The simulated profiles reproduce failure modes reported in the literature so the dashboard can be shown offline. They are clearly labelled and are **not** real measurements. Run any real model with the commands above to add actual results.

---

## Architecture

```
pixelproof/
  core.py          Task / Question / Check data model, generator registry, deterministic seeding
  render.py        fonts, colour palette with distinctness guarantees, themes, axis maths, degradations
  generators/      bars · lines · pie · shapes · table (with glyph OCR) · clock; each does sample → render → questions → verify
  factory.py       rejection-sampling loop, benchmark builder, exports + manifest
  grading.py       answer extraction and type-aware scoring
  models.py        API adapters (OpenAI-compatible, Anthropic) + oracle / random / simulated
  evaluate.py      concurrent, cached, resumable evaluation; rate limiting; Wilson CIs
  audit.py         diversity / bias / reproducibility audit
  mutation.py      mutation testing of the verifiers
  report.py        HTML dashboard
  webapp.py        Flask playground (generate live, see pixel checks, "beat the AI", ask a model)
tests/             41 pytest tests
```

**Adding a new task family** takes about 150 lines: subclass `Generator`, implement `sample`, `render`, `questions` and `verify`, then decorate it with `@register`. The factory, audit, evaluation, report and playground pick it up automatically.

## Practical impact

* **Model selection:** find out whether a VLM can really read your dashboards or invoices *before* deploying it.
* **Regression testing:** fixed seeds give a frozen benchmark, and new seeds give a fresh, uncontaminated one (no training-set leakage).
* **Training data:** verified, unlimited image–question–answer triples for fine-tuning, with labels you can trust.
* **Targeted diagnostics:** per-skill × per-difficulty breakdown shows *what* to fix (e.g. hour/minute hand confusion, counting beyond 8 objects).

## License

MIT. Bundled DejaVu fonts are under the Bitstream Vera / DejaVu license.
