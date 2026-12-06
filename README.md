# PixelProof: a self-verifying Visual Task Factory

**Innodata AI Hackathon 2026 · Challenge 02: Visual Task Factory**

### 🔴 Live demo: **[pixelproof-axxg.onrender.com](https://pixelproof-axxg.onrender.com)** · try the [Playground](https://pixelproof-axxg.onrender.com/playground), [Benchmark a model](https://pixelproof-axxg.onrender.com/evaluate) and the [Dataset generator](https://pixelproof-axxg.onrender.com/dataset)

*(free hosting: the first visit after a quiet period takes up to a minute to wake up)*

[![CI](https://github.com/matricphase-dot/pixelproof/actions/workflows/ci.yml/badge.svg)](https://github.com/matricphase-dot/pixelproof/actions/workflows/ci.yml) ![tests](https://img.shields.io/badge/tests-58%20passing-brightgreen) ![reproduce](https://img.shields.io/badge/reproduce.py-13%2F13%20checks-brightgreen) ![python](https://img.shields.io/badge/python-3.11%20%7C%203.13-blue) ![license](https://img.shields.io/badge/license-MIT-blue)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/matricphase-dot/pixelproof)

> Multimodal models can describe images, read charts and answer visual questions. **How often are they actually right?**
> PixelProof generates unlimited synthetic visual tasks whose answers are **known by construction and then independently re-derived from the rendered pixels**. Only tasks that pass that second check go into the benchmark. It then scores any vision-language model and shows exactly where it fails.

![Task families](docs/img/families.png)

| | |
|---|---|
| **7 task families** | bar charts · line charts · pie charts · shape scenes · data tables · analog clocks · **GST invoices** (documents) |
| **9 visual skills** | counting · comparison · value reading · OCR lookup · spatial relations · existence (hallucination probe) · time reading · multi-step reasoning · trend |
| **3 difficulty levels** | each one changes object count, density, labels, themes, rotation, and noise/blur/JPEG |
| **38 question templates** | e.g. *"How many purple stars?"*, *"What was the value of the South series in 2016?"*, *"What time is shown?"*, *"Does this invoice add up?"* |
| **Independent verification** | colour masks, contour shape classifier, bar/line pixel read-back, pie pixel areas, glyph OCR (tables and invoices), clock-hand angle detection, invoice arithmetic re-check |
| **Validated verifiers** | mutation testing: **105/105 injected label errors caught (100%)** |
| **Verification measurably matters** | naive-generator study: without pixel verification **28.7%** of synthetic labels are wrong or unprovable (181/630); guard rules alone still leave 1.5%; PixelProof ships 0% |
| **Reproducible** | same seed → **byte-identical PNG + answers** (42/42 regenerations checked); dataset SHA-256 fingerprint |
| **Real models, offline** | SmolVLM-256M / 500M run on CPU via ONNX Runtime, no API key: **30.4%** (all 1,098 questions) and **44.7%** (492) vs 16.7% random chance |
| **Documents: read ≠ check** | SmolVLM-256M reads an invoice total correctly **94%** of the time, but answers *"does this bill add up?"* correctly only **33%** of the time (worse than a coin flip); SmolVLM-500M reads totals at 100% yet approves 9 of 10 wrong bills |
| **Counterfactual probes** | same verified scene re-rendered with one factor changed; SmolVLM keeps its answer in only **49%** of cases; reversing the answer options alone flips 28% |
| **Error taxonomy** | every wrong answer is classified automatically: hand swap, under/over-count, hallucination, option-order bias, near miss |
| **Training-data export** | `export --format llava | hf | openai` with provenance and a seed-based train/test split |
| **Any model** | Gemini · OpenAI · Claude · Grok (xAI) · OpenRouter (Qwen-VL, Llama-Vision, Pixtral…) · Groq · Together · local Ollama · any OpenAI-compatible server |

---

## For judges: verify everything in one command (Docker, offline, about 3 minutes)

```bash
git clone https://github.com/matricphase-dot/pixelproof && cd pixelproof
docker build -t pixelproof .
docker run --rm pixelproof python scripts/reproduce.py     # 13 automated checks, exit code 0 = all pass
docker run --rm -p 7860:7860 pixelproof                   # the web app at http://localhost:7860
```

Without Docker: `pip install -r requirements.txt && python scripts/reproduce.py`.
The script starts from an empty directory and works through these steps:
1. runs the 58 tests;
2. **regenerates the whole 252-task benchmark and checks its SHA-256 against the committed one**;
3. re-runs mutation testing (105/105 planted label bugs caught) and the byte-identical regeneration check;
4. checks the grader with the oracle (100%) and random (chance level) models;
5. **re-grades all 1,590 stored SmolVLM answers** and confirms every verdict matches;
6. reproduces the naive-generator ablation (28.7% → 0%);
7. builds the export and the report.

Latest run: **13/13 passed in 145 s on 2 CPUs**. See [`validation/`](validation/README.md), which also covers failure cases, documented manual fixes (none to outputs) and deployment evidence.

## Official submission checklist (Hack2skill · Challenge 02)

| Official requirement | Where it is in this repo |
|---|---|
| *A pipeline that generates synthetic images and visual questions* | `pixelproof/generators/` (7 families) + `pixelproof/factory.py` → `bench/images/`, `bench/questions.jsonl` (252 images, 1,098 questions) |
| *Verified answers to evaluate model responses* | answers computed from the scene spec **and** re-derived from pixels (`verify()` in every generator); `pixelproof/grading.py` scores replies automatically |
| *A testing framework that reveals where multimodal AI succeeds or struggles* | `eval`, `diagnose`, `probes`, `report` → per-family / skill / difficulty accuracy, error taxonomy, counterfactual probes (`bench/report.html`) |
| *Example: bar chart with known values → tallest bar → auto-verify* | [`samples/README.md` §1](samples/README.md): exactly this, with real model answers and the pixel evidence |
| **Working AI solution** | **live at [pixelproof-axxg.onrender.com](https://pixelproof-axxg.onrender.com)**: playground, benchmark-your-model, dataset generator; also `serve` / Docker; real VLMs evaluated offline |
| **Source code** | this repository (MIT) |
| **Setup instructions** | [Quick start](#quick-start-about-30-seconds-no-api-key-needed) below, `requirements.txt`, `Dockerfile`, one-command check `scripts/reproduce.py` |
| **Sample outputs** | [`samples/README.md`](samples/README.md) (one verified task per family with model answers), `bench/`, `bench/report.html` |
| **Validation evidence** | **[`validation/`](validation/README.md)**: reproduction log (13/13 checks), metrics, failure cases, manual-fix log · `bench/audit.json` (mutation test 105/105, 42/42 byte-identical regenerations, diversity, bias), `naive_study/naive_study.json` (28.7% → 0% wrong labels), 58 tests + CI |
| **Brief technical explanation** | [`docs/TECHNICAL_EXPLANATION.md`](docs/TECHNICAL_EXPLANATION.md) |
| Demo video / pitch deck | [`docs/PixelProof_Demo.mp4`](docs/PixelProof_Demo.mp4) · [`docs/PixelProof_Pitch.pptx`](docs/PixelProof_Pitch.pptx) / [`.pdf`](docs/PixelProof_Pitch.pdf) |

Judging criteria → evidence: **Working implementation** (demo, playground, Docker, real-model runs) · **Accuracy & validation** (pixel verifiers, mutation test, naive-generator study) · **Meaningful variation** (7 families × 9 skills × 3 difficulties, audit: 0 duplicates, entropy 0.97) · **Originality & engineering** (self-verifying generation, counterfactual probes, error taxonomy, plugin registry, cached evaluator) · **Practical impact & clarity** (invoice audit finding, training-data export, report, docs).

---

## The web product

`python -m pixelproof serve` (or the Docker image) runs a complete web app:

| Page | What it does |
|---|---|
| **Home** `/` | the story, live numbers from the shipped benchmark, leaderboard, key findings |
| **Playground** `/playground` | generate any task live from a seed, see every pixel check, answer it yourself, ask a model |
| **Benchmark a model** `/evaluate` | pick a provider (Gemini, OpenAI, Claude, Grok, OpenRouter, Groq, Together, any OpenAI-compatible server), paste **your own key**, get accuracy + CI, a comparison with reference models **on the exact same questions**, per-family / skill / difficulty bars, a failure gallery and a JSON download. Keys live only in server memory for that run and are never stored, logged or returned. |
| **Dataset** `/dataset` | choose families, difficulties, size and seed → PixelProof generates and pixel-verifies the tasks and gives you a zip (native, LLaVA, Hugging Face or OpenAI format); the same settings always give a byte-identical dataset |
| **Report** `/report` | the full benchmark dashboard |

![Home](docs/img/web_home.jpg)
![Benchmark a model](docs/img/web_evaluate.jpg)
![Dataset generator](docs/img/web_dataset.jpg)

## Deploy (free)

The repo deploys as-is from GitHub; every option below uses the included `Dockerfile` (gunicorn, one worker with 8 threads, health check at `/healthz`).

* **Render** (recommended): push to GitHub → [dashboard.render.com](https://dashboard.render.com) → **New → Blueprint** → pick the repo (it reads `render.yaml`) → Deploy. Or **New → Web Service → Docker**. Free plan; the first build takes about 5 minutes.
* **Hugging Face Spaces**: see [`deploy/HUGGINGFACE_SPACE.md`](deploy/HUGGINGFACE_SPACE.md).
* **Railway / Koyeb / Fly.io / Cloud Run**: point them at the repo; they detect the `Dockerfile` and set `$PORT`.
* **Local Docker**: `docker build -t pixelproof . && docker run -p 7860:7860 pixelproof` → http://localhost:7860

Optional environment variables: `PIXELPROOF_GITHUB` (nav-bar link, e.g. `github.com/you/pixelproof`), `PIXELPROOF_MAX_EVAL_Q` (default 200), `PIXELPROOF_MAX_GEN_PER_CELL` (default 10), `PIXELPROOF_MAX_JOBS` (default 3), and any provider key (e.g. `GEMINI_API_KEY`) to enable "Ask model" in the playground.

---

## Quick start (about 30 seconds, no API key needed)

```bash
pip install -r requirements.txt
python -m pixelproof demo            # generate → evaluate → audit → bench/report.html
python -m pixelproof serve           # web app on http://localhost:8000 (home, playground, benchmark a model, dataset)
python scripts/reproduce.py          # full end-to-end check: regenerate, verify SHA-256, mutation tests, re-grade (~2.5 min)
python -m pytest -q                  # 58 tests: verification, reproducibility, grader, mutation, probes, taxonomy, invoices, export
```

### Evaluate a real model with no API key (local, CPU only)

```bash
pip install -r requirements-local.txt                       # onnxruntime + tokenizer, int8 weights downloaded once (~250 MB)
python -m pixelproof eval --model local:smolvlm-256m --workers 1    # ~3.5 s per question on 2 CPU cores
python -m pixelproof eval --model local:smolvlm-500m --workers 1 --limit 300
python -m pixelproof diagnose && python -m pixelproof report
```

### Evaluate an API model

```bash
# Google Gemini has a free tier. Get a key at https://aistudio.google.com/apikey
export GEMINI_API_KEY=...
python -m pixelproof eval --model gemini:gemini-2.5-flash --limit 240 --rpm 9
python -m pixelproof report                      # leaderboard now includes the real model

# others
python -m pixelproof eval --model openai:gpt-4o-mini                       # OPENAI_API_KEY
python -m pixelproof eval --model openrouter:qwen/qwen2.5-vl-72b-instruct  # OPENROUTER_API_KEY
python -m pixelproof eval --model anthropic:claude-sonnet-4-5              # ANTHROPIC_API_KEY
python -m pixelproof eval --model xai:grok-2-vision-1212 --rpm 30          # XAI_API_KEY
python -m pixelproof eval --model ollama:qwen2.5vl:7b                      # free, local
```

Runs are **cached and resumable**: re-running skips questions that are already answered, and failed or rate-limited calls are retried. `--limit N` takes a stratified subset (equal coverage of every family × difficulty).

---

## Results on real vision-language models

![Leaderboard](docs/img/fig_leaderboard.png)

| Model | Accuracy | 95% CI | n |
|---|---|---|---|
| oracle (grader sanity check) | 100% | | 1098 |
| **SmolVLM-500M** (real, offline) | **44.7%** | 40.4–49.1% | 492 (stratified 300 + all 192 invoice questions) |
| **SmolVLM-256M** (real, offline) | **30.4%** | 27.8–33.2% | 1098 |
| random chance | 16.7% | 14.6–19.0% | 1098 |

* **Scale helps, but not everywhere.** On the *identical* 492 questions, 256M scores 32.9% and 500M scores 44.7% (on the 300 non-invoice ones: 26.7% → 38.3%). Bar charts jump from 38% to 65%, but clocks stay at 8–10% for both models.
* **Skills.** 256M: OCR lookup 80%, existence 47%, trend 39%, value reading 36%, comparison 32%, spatial 29%, reasoning 27%, **counting 12%**, **time reading 8%**. Accuracy falls with difficulty: 43% → 27% → 25%.
* **Hardest templates.** `shapes/count_total` 0%, `table/column_sum` 0%, `clock/read_time` 3%.

### Documents: models can *read* a bill but cannot *check* it

The `receipt` family renders realistic Indian GST tax invoices (7 vendors, 3–10 line items, CGST/SGST or IGST, paper textures). At medium and hard difficulty about half the invoices contain a **planted arithmetic error** (a line amount ≠ qty × rate, or a wrong total), so *"does this bill add up?"* is a real audit question with a verified yes/no answer. The verifier OCRs every printed number back from the pixels, counts rows from the ink profile and re-checks the arithmetic.

![Invoices](docs/img/fig_invoice.png)

| SmolVLM-256M on 192 invoice questions | accuracy |
|---|---|
| read the printed total | **94%** |
| look up a quantity | 83% |
| which line has the largest amount | 22% |
| **does the bill add up?** (audit) | **33%**: flags 12/14 correct bills as wrong, yet approves 4/10 wrong ones |
| count the line items | 6% |
| sum the quantities | 0% |

The bigger **SmolVLM-500M** is even more striking: it reads the total **100%** correctly and looks up quantities at 97%, but its audit accuracy is 54% (a coin flip) because it **approves 9 of 10 wrong bills** (count line items 31%, sum quantities 0%).

Reading is solved; **checking** is not. That is the gap that matters for invoice processing, expense claims and KYC automation.

### Why verification matters: the naive-generator study

`python -m pixelproof naive-study` builds the same tasks three ways from the same seeds and judges each with the independent pixel verifier (90 seeds per family, one attempt each, no resampling):

![Naive study](docs/img/fig_naive.png)

| Pipeline | wrong or unprovable labels |
|---|---|
| **Naive** (trust the renderer: no ambiguity guards, no verification) | **28.7%** (181/630) |
| Guards only (rules, no pixel verification) | 1.5% (9/614): e.g. a line-chart point hidden behind another series |
| **PixelProof** (guards + pixel verification + resampling) | **0%** |

Per family (naive): pie 56%, shapes 54%, bars 37%, lines 34%, tables 12%, clocks 8%. Typical failures: *"label says 5 teal shapes, pixels show 4"* (overlap), clock hands 9° apart, top two pie slices within 2.4 pp, a tie in a table column. Invoices are 0% by construction here; their protection is OCR read-back plus mutation testing.

![Naive examples](docs/img/fig_naive_examples.png)

### Counterfactual probes: does the answer survive a change that shouldn't matter?

Because PixelProof owns the generator, it can re-render the **exact same verified scene** with one factor changed. The correct answer provably stays the same (or changes in a known way). Static datasets can't do this.

```bash
python -m pixelproof probes --out probes                 # 290 images, 1,054 questions, all pixel-verified
python -m pixelproof eval --bench probes --model local:smolvlm-256m --workers 1
python -m pixelproof probes --out probes --analyze       # → probes/probe_analysis.json + report section
```

![Probes](docs/img/fig_probes.png)

| Change (answer must not change) | SmolVLM-256M flip rate | sim:frontier | random |
|---|---|---|---|
| colour theme swapped | 22% | 16% | 27% |
| noise + blur + JPEG | 20% | 17% | 20% |
| layout changed | 20% | 18% | 20% |
| question re-worded (framing) | 21% | 19% | 25% |
| **answer options reversed** | **28%** | 10% | 33% |
| **invariance consistency** | **49.1%** | 75.2% | 17.4% |

Prompt-only consistency (same image, re-worded question or reversed options): SmolVLM-256M **48%**.

Aids help in a known direction: adding value labels raises SmolVLM's bar accuracy from 29% to 47%. The **counting sweep** (1–16 objects, everything else fixed) shows it over-counts small scenes and under-counts busy ones by about 40%: at 16 objects its mean answer is 10.

![Counting](docs/img/fig_counting.png)

### Error taxonomy (`python -m pixelproof diagnose`)

Structured truth lets every wrong answer be classified automatically (`bench/diagnosis.json`). For SmolVLM-256M:

* **Clocks:** 1/36 read correctly; 26 have both hands wrong, 2 are hour/minute hand swaps.
* **Counting:** 103 under-counts vs 108 over-counts; 15% exact at 0–2 objects → 0% at 6+.
* **Existence:** says "no" to objects that **are** present 81% of the time, but only 13% false "yes" (it under-claims rather than hallucinates).
* **Multiple choice:** 40% of wrong answers are simply the first listed option; 42/176 aren't even one of the options.
* **Invoice audit:** approves 40% of wrong bills and raises a false alarm on 86% of correct ones.
* **Values:** median relative error 33%; 43/153 within tolerance.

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
| Clocks | radial darkness profiles in two radius bands separate the minute hand from the hour hand → angles → time; hands closer than 12° are rejected as ambiguous |
| Invoices | glyph OCR reads every printed quantity, rate, amount and total; row count from the horizontal ink profile; arithmetic (and any planted error) re-derived |

**We also check the checkers.** `pixelproof/mutation.py` injects realistic label bugs, re-renders the image, and verifies it against the *original* truth. Examples: a bar shifted by 10% of the axis, a shape recoloured or deleted, 5 percentage points moved between pie slices, a table cell +1, a clock 7 minutes off, an invoice quantity +1. **Result: 105/105 caught (15 per family).**

---

## Meaningful variation (not template spam)

* **Scene space:** random categories (multiple vocabularies, 7 invoice vendors), scales (10 to over 50,000), 1–4 line series, 3–21 shapes, 3 themes (light / paper / dark), horizontal vs vertical bars, Arabic / Roman / no clock numerals, distractor second hands, rotation, capture noise.
* **Audit (`python -m pixelproof audit`):** 252/252 unique scene specs, 0 exact duplicate images, 10 near-duplicate pairs out of 31,626 (mostly clocks, which share a face by design and differ in the hands that matter), and a mean 256-bit perceptual-hash distance of 55–112 bits per family.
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
naive_study/naive_study.json   naive vs guarded vs verified label-error rates (+ examples/)
probes/probe_analysis.json     counterfactual probe results
export/                        LLaVA / HF / OpenAI fine-tuning files (python -m pixelproof export)
```

**Training-data export:** `python -m pixelproof export --bench bench --format llava|hf|openai --out export` writes train/test splits (test = seed % 10 == 0) with the verification provenance attached to every record.

![Report](docs/img/report_top.png)
![Playground](docs/img/playground.png)

> **About the bundled numbers:** the leaderboard in `bench/report.html` contains **two real models** (SmolVLM-256M and SmolVLM-500M, run locally), `oracle` (a grader sanity check, 100%), `random` (chance) and two **SIMULATED** profiles (`sim:frontier`, `sim:small`). The simulated profiles reproduce failure modes reported in the literature and are clearly labelled; they are **not** real measurements.

---

## Architecture

```
pixelproof/
  core.py          Task / Question / Check data model, generator registry, deterministic seeding
  render.py        fonts, colour palette with distinctness guarantees, themes, axis maths, degradations
  generators/      bars · lines · pie · shapes · table (with glyph OCR) · clock · receipt (GST invoices); each does sample → render → questions → verify
  factory.py       rejection-sampling loop, benchmark builder, exports + manifest
  grading.py       answer extraction and type-aware scoring
  models.py        API adapters (OpenAI-compatible, Anthropic) + oracle / random / simulated + local
  local_vlm.py     offline SmolVLM (ONNX Runtime int8, CPU, tile-by-tile, about 750 MB RAM)
  probes.py        counterfactual probe builder (theme / noise / layout / label / numeral variants, counting sweep) + analysis
  diagnose.py      automatic error taxonomy (incl. invoice audit approvals / false alarms)
  naive.py         naive-generator study (what verification buys you)
  export.py        LLaVA / Hugging Face / OpenAI fine-tuning export
  evaluate.py      concurrent, cached, resumable evaluation; rate limiting; Wilson CIs
  audit.py         diversity / bias / reproducibility audit
  mutation.py      mutation testing of the verifiers
  report.py        HTML dashboard
  webapp.py        Flask web product: home, playground, benchmark-your-model, dataset generator, report
  web_pages.py     page templates (no external assets)
  service.py       background jobs: bring-your-own-key evaluation, dataset generation + zip export
tests/             58 pytest tests
docs/build_deck.py   pitch deck (PDF + PPTX) built from live results
docs/build_video.py  narrated demo video (slides + live browser recording)
Dockerfile           one-command deploy (also a Hugging Face Space)
```

**Adding a new task family** takes about 150 lines: subclass `Generator`, implement `sample`, `render`, `questions` and `verify`, then decorate it with `@register`. The factory, audit, evaluation, report and playground pick it up automatically.

## Submission materials

* Pitch deck: [`docs/PixelProof_Pitch.pptx`](docs/PixelProof_Pitch.pptx) / [`.pdf`](docs/PixelProof_Pitch.pdf), rebuilt from results with `python docs/make_figures.py && python docs/build_deck.py`
* Technical explanation: [`docs/TECHNICAL_EXPLANATION.md`](docs/TECHNICAL_EXPLANATION.md) (approach, validation evidence, results, limitations)
* Demo video: [`docs/PixelProof_Demo.mp4`](docs/PixelProof_Demo.mp4), about 6 minutes with narration, rebuilt with `python docs/build_video.py`

## Practical impact

* **Model selection:** find out whether a VLM can really read your dashboards or invoices *before* deploying it.
* **Regression testing:** fixed seeds give a frozen benchmark, and new seeds give a fresh, uncontaminated one (no training-set leakage).
* **Training data:** verified, unlimited image–question–answer triples for fine-tuning, with labels you can trust.
* **Targeted diagnostics:** per-skill × per-difficulty breakdown shows *what* to fix (e.g. hour/minute hand confusion, counting beyond 8 objects).

## License

MIT. Bundled DejaVu fonts are under the Bitstream Vera / DejaVu license.
