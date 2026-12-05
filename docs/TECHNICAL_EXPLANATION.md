# PixelProof: technical explanation

**Innodata AI Hackathon 2026 · Challenge 02: Visual Task Factory** · Aditya Mehra (aadityamehra289@gmail.com)

## 1. Problem
To measure how well a vision-language model (VLM) understands an image, you need questions whose answers are *certainly* correct.
Static benchmarks leak into training data and go stale. Naive synthetic generators trust their own renderer, so overlapping labels, clipped bars or hidden lines silently corrupt the "ground truth".

## 2. Approach: every task is a claim that must be proven from pixels
```
seed → sample scene spec → guard (reject ties / near-equal values / overlaps) → render (theme, layout, noise, blur, JPEG)
     → ask (32 templates; answer computed from the spec)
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
| Clocks | radial darkness profiles → minute and hour hand angles → time |

## 3. Validation evidence (`bench/audit.json`, `bench/report.html`)
* **Acceptance:** 219 generation attempts → 216 accepted (98.6%). Each rejection is logged with its reason.
* **Mutation testing of the verifiers:** 90 label bugs were injected (bar shifted by 10%, shape recoloured or deleted, 5 pp moved between pie slices, table cell +1, clock 7 min off). **90/90 were caught.**
* **Reproducibility:** 36/36 tasks regenerate **byte-identically** from their seed. The dataset SHA-256 is recorded in `manifest.json`.
* **Grader sanity:** the oracle model scores 100% and random scores 17.2%. Accuracy is reported with Wilson 95% CIs. Unparseable replies are counted separately from wrong ones.
* **Tests:** 43 pytest tests run in GitHub Actions CI.

## 4. Meaningful variation
216 unique scene specs, 0 exact duplicate images, and 10 near-duplicate pairs out of 23,220 (perceptual hash). Answer-position entropy is 0.97, and yes/no and left/right answers are balanced.
6 families × 9 skills × 3 difficulty levels, 32 templates, 6 vocabularies, scales from 10 to 5,000, 3 themes, orientations, numeral styles and capture artefacts.

## 5. Results on real models (offline, CPU, no API key)
| Model | Accuracy (95% CI) | n |
|---|---|---|
| SmolVLM-500M | 38.3% (33.0–43.9) | 300 (stratified) |
| SmolVLM-256M | 27.8% (25.0–30.8) | 906 |
| Random chance | 17.2% (15–20) | 906 |

On the identical 300 questions, 256M scores 26.7% and 500M scores 38.3%. Bar charts improve from 38% to 65%; clocks stay at 8–10% for both models.

**Counterfactual probes** (`probes/`, 188 tasks, 691 questions): the same verified scene is re-rendered with one factor changed.
SmolVLM-256M keeps its answer in only **48.2%** of invariance pairs. A colour-theme swap flips 23% of answers, noise flips 19% and a layout change flips 18%. Adding value labels raises accuracy from 29% to 47%.
In the counting sweep (1–16 objects, everything else fixed), at 16 objects the model's mean answer is 10.

**Error taxonomy** (`bench/diagnosis.json`): 1/36 clocks read correctly. 69 under-counts vs 108 over-counts. Existence questions: "no" to present objects 81% of the time, but only 13% false "yes". 39% of wrong multiple-choice answers are the first listed option. Median relative error on value reading is 33%.

## 6. Engineering
Plugin generator registry (a new family is about 150 lines). The evaluator is cached, resumable and concurrent, with rate limiting and retry. Robust answer parsing handles number words, "quarter past three" and `<think>` traces.
Model adapters: Gemini, OpenAI, Anthropic, OpenRouter, Groq, Together, Ollama, any OpenAI-compatible server, and local ONNX SmolVLM.
Also included: a Flask playground, a self-contained HTML report, a Dockerfile and Hugging Face Space instructions.

## 7. Limitations and next steps
* Real-model numbers come from small open models; frontier APIs plug in with one flag (`--model gemini:gemini-2.5-flash`) but were not run here, because no API keys were used.
* SmolVLM-500M was evaluated on a stratified 300-question subset because of CPU time.
* Roadmap: documents and forms in Indic scripts verified with the same OCR approach, adaptive difficulty search, and maps, gauges, flowcharts and multi-panel dashboards.

## 8. Reproduce
```bash
pip install -r requirements.txt
python -m pixelproof demo                 # generate → evaluate → audit → report (about 25 s)
python -m pixelproof serve                # playground at http://localhost:8000
pip install -r requirements-local.txt && python -m pixelproof eval --model local:smolvlm-256m --workers 1
python -m pixelproof probes && python -m pixelproof eval --bench probes --model local:smolvlm-256m --workers 1 && python -m pixelproof probes --analyze
python -m pixelproof diagnose && python -m pixelproof report
```
