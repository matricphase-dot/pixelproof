# PixelProof: technical explanation

**Innodata AI Hackathon 2026 · Challenge 02: Visual Task Factory** · Aditya Mehra (aadityamehra289@gmail.com)

Live demo: https://pixelproof-axxg.onrender.com · Code: https://github.com/matricphase-dot/pixelproof

**Track 2 framing (Visual Problem & Model Evaluation).**
- *Image family:* data graphics and business documents (bar, line and pie charts, tables, analog clocks, shape scenes and GST invoices).
- *Visual problem with practical impact:* can a vision-language model be trusted to **read and check** the charts and bills that businesses hand to AI? PixelProof answers this with tasks whose answers are proven from the pixels.

## 1. Problem
To measure how well a vision-language model (VLM) understands an image, you need questions whose answers are *certainly* correct.
Static benchmarks leak into training data and go stale. Naive synthetic generators trust their own renderer, so overlapping labels, clipped bars or hidden lines silently corrupt the "ground truth".

## 2. Approach: every task is a claim that must be proven from pixels
```
seed → sample scene spec → guard (reject ties / near-equal values / overlaps) → render (theme, layout, noise, blur, JPEG)
     → ask (38 templates; answer computed from the spec)
     → VERIFY: an independent computer-vision code path reads the rendered PNG and re-derives every answer
     → accept only if both paths agree (else resample, logging the reason) → evaluate any VLM → taxonomy, probes, report
```

| Family | Independent pixel verifier |
|---|---|
| Shapes | colour masks → connected components → fill-ratio/contour shape classifier → counts, positions |
| Bar charts | pixel run per bar + axis calibration → values (±1.5% of axis) |
| Line charts | nearest-palette pixel classification per tick, de-occlusion → series values |
| Pie charts | slice pixel areas → percentages (±1.2 pp) |
| Tables | built-in glyph-template OCR (normalised cross-correlation) reads every numeric cell back |
| Clocks | radial darkness profiles → minute and hour hand angles → time (hands < 12° apart rejected as ambiguous) |
| GST invoices | glyph OCR of every printed quantity, rate, amount and total + row count from the ink profile → arithmetic and planted errors re-derived |

## 3. Validation evidence (`validation/`, `bench/audit.json`, `bench/report.html`)
* **One-command end-to-end check:** `python scripts/reproduce.py`, also runnable inside the Docker image, starts from an empty directory.
  - It regenerates the full benchmark (the SHA-256 must equal the committed one), re-runs the audit and baselines, re-grades all 1,590 stored real-model answers and reproduces the ablation.
  - Latest run: **13/13 checks passed in 145 s** (`validation/REPRODUCE_LOG.md`, `validation/metrics.json`).
  - `validation/README.md` also lists the failure cases and the documented manual fixes. No output was edited by hand; every fix went into the code, followed by a full regeneration.
* **Acceptance:** 256 generation attempts → 252 accepted (98.4%; 3 ambiguity-guard rejections, 1 verification failure). Each rejection is logged with its reason.
* **Does verification matter? Naive-generator study** (`naive_study/naive_study.json`): same sampler and renderer, 90 seeds per family, one attempt each. A naive generator that trusts its renderer ships **28.7%** wrong or unprovable labels (181/630; pie 56%, shapes 54%, bars 37%, lines 34%, tables 12%, clocks 8%). Guard rules alone still leave **1.5%** (9/614, hidden line points). PixelProof ships **0%**.
* **Mutation testing of the verifiers:** 105 label bugs were injected, 15 per family (bar shifted by 10%, shape recoloured or deleted, 5 pp moved between pie slices, table cell +1, clock 7 min off, invoice quantity +1 / total altered). **105/105 were caught.**
* **Reproducibility:** 42/42 tasks regenerate **byte-identically** from their seed. The dataset SHA-256 is recorded in `manifest.json`.
* **Grader sanity:** the oracle model scores 100% and random scores 16.7%. Accuracy is reported with Wilson 95% CIs. Unparseable replies are counted separately from wrong ones.
* **Tests:** 58 pytest tests and the reproduction script run in GitHub Actions CI.

## 4. Meaningful variation
252 unique scene specs, 0 exact duplicate images, and 10 near-duplicate pairs out of 31,626 (perceptual hash). Answer-position entropy is 0.97, and yes/no and left/right answers are balanced.
7 families × 9 skills × 3 difficulty levels, 38 templates, multiple vocabularies and 7 invoice vendors, scales from 10 to over 50,000, 3 themes, orientations, numeral styles and capture artefacts.

## 5. Results on real models (offline, CPU, no API key)
| Model | Accuracy (95% CI) | n |
|---|---|---|
| SmolVLM-500M | 44.7% (40.4–49.1) | 492 (stratified 300 + all 192 invoice questions) |
| SmolVLM-256M | 30.4% (27.8–33.2) | 1098 |
| Random chance | 16.7% (14.6–19.0) | 1098 |

On the identical 492 questions, 256M scores 32.9% and 500M scores 44.7% (26.7% → 38.3% on the 300 non-invoice ones). Bar charts improve from 38% to 65%; clocks stay at 8–10% for both models.

**Invoices: read ≠ check.** SmolVLM-256M reads the printed total correctly 94% of the time and looks up quantities at 83%, but answers *"does this bill add up?"* correctly only 33% of the time (below a coin flip): it flags 12/14 correct bills as wrong while approving 4/10 bills with a planted error. It counts line items at 6% and sums quantities at 0%. SmolVLM-500M reads totals at 100% and quantities at 97%, yet scores a coin-flip 54% on the audit because it **approves 9 of 10 wrong bills**.

**Counterfactual probes** (`probes/`, 290 images, 1,054 questions): the same verified scene is re-rendered with one factor changed, or the question is re-worded / its options reversed.
SmolVLM-256M keeps its answer in only **49.1%** of invariance pairs. Reversing the answer options flips 28% of answers, a colour-theme swap 22%, re-wording 21%, noise 20% and a layout change 20%. Prompt-only consistency is 48%. Adding value labels raises accuracy from 29% to 47%.
In the counting sweep (1–16 objects, everything else fixed), at 16 objects the model's mean answer is 10.

**Error taxonomy** (`bench/diagnosis.json`): 1/36 clocks read correctly. 103 under-counts vs 108 over-counts. Existence questions: "no" to present objects 81% of the time, but only 13% false "yes". 40% of wrong multiple-choice answers are the first listed option. Invoice audit: 40% of wrong bills approved, 86% false-alarm rate on correct ones. Median relative error on value reading is 33%.

## 6. Engineering
Plugin generator registry (a new family is about 150 lines). The evaluator is cached, resumable and concurrent, with rate limiting and retry. Robust answer parsing handles number words, "quarter past three" and `<think>` traces.
Model adapters: Gemini, OpenAI, Anthropic, xAI Grok, OpenRouter, Groq, Together, Ollama, any OpenAI-compatible server, and local ONNX SmolVLM.
Training-data export to LLaVA, Hugging Face and OpenAI fine-tuning formats with verification provenance and a seed-based split.
Web product (`pixelproof/webapp.py`, `service.py`): home page, live playground, a benchmark-your-model page (bring-your-own key held only in memory, stratified sample, comparison with reference models on the same questions, failure gallery) and a dataset generator with zip download; deployable via Docker / Render (`render.yaml`) with a `/healthz` check.
Also included: a Flask playground, a self-contained HTML report, a Dockerfile and Hugging Face Space instructions.

## 7. Design decisions, assumptions, reused components and models
**Design decisions**
- **Generate, then prove.** Each answer is computed from the scene spec and independently re-derived from the rendered PNG by classic computer vision. The pixel checks use no ML model, so the checker cannot share the mistakes of the models it evaluates.
- **Reject rather than repair.** Ambiguous or unverifiable tasks are resampled and the reason is logged.
- **Seeded determinism.** It makes every task reproducible byte for byte.

**Core assumptions**
- Verification is by construction plus pixel read-back within stated tolerances, for example bars ±1.5% of the axis and pie slices ±1.2 pp. Questions whose evidence falls inside those tolerances are rejected as ambiguous.
- Synthetic images stand in for real charts and bills. Capture artefacts (noise, blur, JPEG, rotation, themes) narrow the gap but don't close it.
- Accuracy compares the parsed reply with the verified answer using numeric tolerances. Unparseable replies are counted separately.

**Reused components** (all open source)
- NumPy, Pillow (rendering) and OpenCV (pixel verification and template matching).
- Flask and gunicorn (web app), pytest.
- For local models: ONNX Runtime, Hugging Face `transformers` (processor and tokenizer) and `huggingface_hub`.
- All renderers, verifiers, the glyph OCR, grader, audit, probes and taxonomy were written for this project.

**Model choices**
- **SmolVLM-256M and SmolVLM-500M Instruct** (Hugging Face, Apache-2.0), run through their official ONNX exports. They need no API key or GPU, so anyone can reproduce the results on a laptop CPU.
- **Frontier APIs** are supported through adapters: Gemini, OpenAI, Anthropic, xAI Grok, OpenRouter, Groq, Together and Ollama.
- `oracle`, `random` and two seeded simulated models check the grader and act as reference points.

**Tools declared**
- Python 3.11/3.13, Docker, GitHub Actions and Render (hosting).
- Development was assisted by an AI coding agent (Arena.ai Agent Mode). Every result and claim is checked by the automated tests and `scripts/reproduce.py`, not by hand.

## 8. Limitations and next steps
* Real-model numbers come from small open models; frontier APIs plug in with one flag (`--model gemini:gemini-2.5-flash`) but were not run here, because no API keys were used.
* SmolVLM-500M was evaluated on a stratified 300-question subset plus all 192 invoice questions because of CPU time.
* Roadmap: invoices, forms and IDs in Indic scripts verified with the same OCR approach, adaptive difficulty search, and maps, gauges, flowcharts and multi-panel dashboards.

## 9. Reproduce
```bash
python scripts/reproduce.py              # everything above, checked automatically (13 checks, ~2.5 min)
docker build -t pixelproof . && docker run --rm pixelproof python scripts/reproduce.py
pip install -r requirements.txt
python -m pixelproof demo                 # generate → evaluate → audit → report (about 25 s)
python -m pixelproof serve                # playground at http://localhost:8000
pip install -r requirements-local.txt && python -m pixelproof eval --model local:smolvlm-256m --workers 1
python -m pixelproof probes && python -m pixelproof eval --bench probes --model local:smolvlm-256m --workers 1 && python -m pixelproof probes --analyze
python -m pixelproof naive-study --out naive_study --per-cell 30
python -m pixelproof export --bench bench --format llava --out export
python -m pixelproof diagnose && python -m pixelproof report
```
