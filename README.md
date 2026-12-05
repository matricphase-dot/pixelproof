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
| **Real models, offline** | SmolVLM-256M / 500M run on CPU via ONNX Runtime, no API key: **27.8%** and **38.3%** vs 17.2% random chance |
| **Counterfactual probes** | same verified scene re-rendered with one factor changed; SmolVLM keeps its answer in only **48%** of cases |
| **Error taxonomy** | every wrong answer is classified automatically: hand swap, under/over-count, hallucination, option-order bias, near miss |
| **Any model** | Gemini · OpenAI · Claude · OpenRouter (Qwen-VL, Llama-Vision, Pixtral…) · Groq · Together · local Ollama · any OpenAI-compatible server |

---

## Quick start (about 30 seconds, no API key needed)

```bash
pip install -r requirements.txt
python -m pixelproof demo            # generate → evaluate → audit → bench/report.html
python -m pixelproof serve           # interactive playground on http://localhost:8000
python -m pytest -q                  # 43 tests: verification, reproducibility, grader, mutation, probes, taxonomy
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
python -m pixelproof eval --model ollama:qwen2.5vl:7b                      # free, local
```

Runs are **cached and resumable**: re-running skips questions that are already answered, and failed or rate-limited calls are retried. `--limit N` takes a stratified subset (equal coverage of every family × difficulty).

---

## Results on real vision-language models

![Leaderboard](docs/img/fig_leaderboard.png)

| Model | Accuracy | 95% CI | n |
|---|---|---|---|
| oracle (grader sanity check) | 100% | | 906 |
| **SmolVLM-500M** (real, offline) | **38.3%** | 33.0–43.9% | 300 (stratified) |
| **SmolVLM-256M** (real, offline) | **27.8%** | 25.0–30.8% | 906 |
| random chance | 17.2% | 15–20% | 906 |

* **Scale helps, but not everywhere.** On the *identical* 300 questions, 256M scores 26.7% and 500M scores 38.3%. Bar charts jump from 38% to 65%, but clocks stay at 8–10% for both models.
* **Skills.** 256M: OCR lookup 61%, existence 47%, trend 39%, value reading 36%, comparison 33%, spatial 29%, **counting 13%**, **time reading 8%**. Accuracy falls with difficulty: 41% → 26% → 21%.
* **Hardest templates.** `shapes/count_total` 0%, `table/column_sum` 0%, `clock/read_time` 3%.

### Counterfactual probes: does the answer survive a change that shouldn't matter?

Because PixelProof owns the generator, it can re-render the **exact same verified scene** with one factor changed. The correct answer provably stays the same (or changes in a known way). Static datasets can't do this.

```bash
python -m pixelproof probes --out probes                 # 188 tasks, 691 questions, all pixel-verified
python -m pixelproof eval --bench probes --model local:smolvlm-256m --workers 1
python -m pixelproof probes --out probes --analyze       # → probes/probe_analysis.json + report section
```

![Probes](docs/img/fig_probes.png)

| Change (answer must not change) | SmolVLM-256M flip rate | sim:frontier | random |
|---|---|---|---|
| colour theme swapped | 23% | 14% | 29% |
| noise + blur + JPEG | 19% | 16% | 22% |
| layout changed | 18% | 18% | 23% |
| **invariance consistency** | **48.2%** | 74.2% | 19.2% |

Aids help in a known direction: adding value labels raises SmolVLM's bar accuracy from 29% to 47%. The **counting sweep** (1–16 objects, everything else fixed) shows it over-counts small scenes and under-counts busy ones by about 40%: at 16 objects its mean answer is 10.

![Counting](docs/img/fig_counting.png)

### Error taxonomy (`python -m pixelproof diagnose`)

Structured truth lets every wrong answer be classified automatically (`bench/diagnosis.json`). For SmolVLM-256M:

* **Clocks:** 1/36 read correctly; 26 have both hands wrong, 2 are hour/minute hand swaps.
* **Counting:** 69 under-counts vs 108 over-counts; 15% exact at 0–2 objects → 0% at 6+.
* **Existence:** says "no" to objects that **are** present 81% of the time, but only 13% false "yes" (it under-claims rather than hallucinates).
* **Multiple choice:** 39% of wrong answers are simply the first listed option; 35/148 aren't even one of the options.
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

> **About the bundled numbers:** the leaderboard in `bench/report.html` contains **two real models** (SmolVLM-256M and SmolVLM-500M, run locally), `oracle` (a grader sanity check, 100%), `random` (chance) and two **SIMULATED** profiles (`sim:frontier`, `sim:small`). The simulated profiles reproduce failure modes reported in the literature and are clearly labelled; they are **not** real measurements.

---

## Architecture

```
pixelproof/
  core.py          Task / Question / Check data model, generator registry, deterministic seeding
  render.py        fonts, colour palette with distinctness guarantees, themes, axis maths, degradations
  generators/      bars · lines · pie · shapes · table (with glyph OCR) · clock; each does sample → render → questions → verify
  factory.py       rejection-sampling loop, benchmark builder, exports + manifest
  grading.py       answer extraction and type-aware scoring
  models.py        API adapters (OpenAI-compatible, Anthropic) + oracle / random / simulated + local
  local_vlm.py     offline SmolVLM (ONNX Runtime int8, CPU, tile-by-tile, about 750 MB RAM)
  probes.py        counterfactual probe builder (theme / noise / layout / label / numeral variants, counting sweep) + analysis
  diagnose.py      automatic error taxonomy
  evaluate.py      concurrent, cached, resumable evaluation; rate limiting; Wilson CIs
  audit.py         diversity / bias / reproducibility audit
  mutation.py      mutation testing of the verifiers
  report.py        HTML dashboard
  webapp.py        Flask playground (generate live, see pixel checks, "beat the AI", ask a model)
tests/             43 pytest tests
docs/build_deck.py   pitch deck (PDF + PPTX) built from live results
docs/build_video.py  narrated demo video (slides + live browser recording)
Dockerfile           one-command deploy (also a Hugging Face Space)
```

**Adding a new task family** takes about 150 lines: subclass `Generator`, implement `sample`, `render`, `questions` and `verify`, then decorate it with `@register`. The factory, audit, evaluation, report and playground pick it up automatically.

## Deploy

```bash
docker build -t pixelproof . && docker run -p 7860:7860 pixelproof     # playground on http://localhost:7860
```

For a free public demo on Hugging Face Spaces, see [`deploy/HUGGINGFACE_SPACE.md`](deploy/HUGGINGFACE_SPACE.md).

## Submission materials

* Pitch deck: [`docs/PixelProof_Pitch.pptx`](docs/PixelProof_Pitch.pptx) / [`.pdf`](docs/PixelProof_Pitch.pdf), rebuilt from results with `python docs/make_figures.py && python docs/build_deck.py`
* Technical explanation: [`docs/TECHNICAL_EXPLANATION.md`](docs/TECHNICAL_EXPLANATION.md) (approach, validation evidence, results, limitations)
* Demo video: [`docs/PixelProof_Demo.mp4`](docs/PixelProof_Demo.mp4), about 4:49 with narration, rebuilt with `python docs/build_video.py`

## Practical impact

* **Model selection:** find out whether a VLM can really read your dashboards or invoices *before* deploying it.
* **Regression testing:** fixed seeds give a frozen benchmark, and new seeds give a fresh, uncontaminated one (no training-set leakage).
* **Training data:** verified, unlimited image–question–answer triples for fine-tuning, with labels you can trust.
* **Targeted diagnostics:** per-skill × per-difficulty breakdown shows *what* to fix (e.g. hour/minute hand confusion, counting beyond 8 objects).

## License

MIT. Bundled DejaVu fonts are under the Bitstream Vera / DejaVu license.
