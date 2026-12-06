# Validation evidence

Everything here is produced by code. **No output was edited by hand.**
To re-create every number from an empty directory, offline and without API keys, run one command:

```bash
python scripts/reproduce.py            # or: make reproduce   ·   docker run --rm pixelproof python scripts/reproduce.py
```

**Latest run: 13/13 checks passed in 151 s, Python 3.11 (same as the Docker image), 2 CPUs, clean environment with only `requirements.txt`.** See [`REPRODUCE_LOG.md`](REPRODUCE_LOG.md) and [`metrics.json`](metrics.json). The script exits non-zero if any check fails.

## 1. What the reproduction script checks

| # | Check | Result |
|---|---|---|
| 1 | Test suite (`pytest`) | 58/58 pass |
| 2 | Regenerate the full benchmark from seed 2026 → dataset SHA-256 equals the committed one | `c1e57e52…` identical (252 tasks, 1,098 questions, 24 s) |
| 3 | Every shipped task passed pixel verification | 252 accepted of 256 attempts; the 4 rejected were resampled |
| 4 | **Mutation testing**: planted label bugs must be caught by the pixel verifiers | **105/105 caught** (15 per family × 7) |
| 5 | Byte-identical regeneration of individual tasks | 42/42 |
| 6 | No duplicate images | 0 exact, 10 near-duplicate pairs out of 31,626 |
| 7 | Answer position not guessable | entropy 0.972 |
| 8 | Grader sanity: oracle | 100.0% (n=1,098) |
| 9 | Grader sanity: random | 16.7% (chance level) |
| 10 | Re-grade every stored SmolVLM-256M answer | 1,098/1,098 verdicts identical (30.4%) |
| 11 | Re-grade every stored SmolVLM-500M answer | 492/492 verdicts identical (44.7%) |
| 12 | Naive-generator ablation reproduces | naive 28.7% wrong labels · guards only 1.5% · PixelProof 0% |
| 13 | Training-data export and HTML report build | OK |

## 2. Evidence files

| File | What it is |
|---|---|
| `bench/manifest.json` | seed, generator version, per-cell attempts / acceptances / rejection reasons, dataset SHA-256 |
| `bench/audit.json` | mutation testing, reproducibility, duplicates, answer-position and yes/no balance, coverage |
| `bench/runs/*/responses.jsonl` | every model answer: raw reply, parsed value, verdict, latency |
| `bench/diagnosis.json` | error taxonomy per model (under/over-counting, first-option bias, hallucinated "yes", clock errors, invoice audit errors) |
| `bench/report.html` | self-contained dashboard with failure gallery |
| `naive_study/naive_study.json` | ablation: what goes wrong without pixel verification, with reasons per family |
| `probes/` (repo only) | counterfactual robustness set: 290 images, 1,054 questions, SmolVLM-256M answers |
| `samples/` | inspectable sample tasks, including the organisers' bar-chart example |
| `.github/workflows/ci.yml` | CI: tests + quick reproduction on every push |

## 3. Failure cases

**Generation failures, caught and never shipped.** Logged in `bench/manifest.json`:
- `clock/d3`: 3 × `ambiguity_guard`. Hour and minute hands under 12° apart, so the time could not be proven from the pixels.
- `receipt/d3`: 1 × `verification_failed`. The glyph OCR could not re-read every printed amount, so the invoice was resampled.

The naive study shows the failures this prevents: overlapping shapes counted wrong, pie slices too close to rank, and hidden line-chart points. Examples are in `naive_study/examples/`.

**Model failures.** Analysed in `bench/diagnosis.json` and shown in the report's failure gallery:
- SmolVLM-256M reads 1/36 clocks correctly.
- It answers "no" to 81% of objects that are present.
- 40% of its wrong multiple-choice answers are simply the first option.
- SmolVLM-500M approves 9 of 10 invoices with a planted arithmetic error.

## 4. Documented manual fixes

**No generated task, label or result was ever corrected by hand.** When the verifier exposed a problem during development, the fix went into the generator or verifier code, and the whole benchmark was regenerated.

| Problem found | Fix in code |
|---|---|
| Overlapping or similar shapes made counts and shape labels unprovable | Shape classifier switched from circularity to fill ratio; minimum colour distance between object colours; overlap guard |
| Bar and pie values too close to rank reliably | Ambiguity guards: bars separated by ≥ 3% of the axis; pie slices ≥ 2.4 pp apart and ≥ 2.5% each |
| Line-chart points hidden behind other series | De-occlusion in the pixel reader, plus rejection when a point is unreadable |
| Table and invoice digits misread by the first OCR | Glyph templates matched with normalised cross-correlation (`TM_CCOEFF_NORMED`) |
| Clock hands overlapping | Reject when the hands are < 12° apart |
| Invoice "largest amount" ties | Reject when the top two amounts are within ₹1.00 |
| Running the local VLM on full image tiles exhausted 2 GB of RAM | Sequential tile processing (`--workers 1`) |
| Partial model runs showed misleading per-family scores | The report only compares models on questions they have all answered |

## 5. Cross-machine and deployment evidence

- **Cross-machine reproducibility.** GitHub Actions runs the reproduction on every push (a different machine: Python 3.11, 4 CPUs). There the full benchmark also rebuilt to the **same SHA-256** (`c1e57e52…`). The CI run also exposed one line in `report.py` that only Python ≥ 3.12 accepts; it is fixed, and a test now imports every module.

- **Live:** https://pixelproof-axxg.onrender.com, built by Render from this repo's `Dockerfile`, so the Docker image builds and runs on a standard host.
- **Smoke test of the live site:**
  - all pages returned HTTP 200, and `/healthz` returned `{"ok": true}`;
  - a benchmark job on 60 questions finished, with a comparison against the reference models and a failure gallery;
  - a dataset job (24 tasks / 111 questions) built in 16 s and produced a valid 1.9 MB zip;
  - the playground ask and grade endpoints answered correctly.
