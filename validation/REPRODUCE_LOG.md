# PixelProof: end-to-end reproduction log

Started 2026-12-06 16:35:32 UTC · Python 3.11.18 · Linux x86_64 · 2 CPUs · offline, no API keys
numpy 2.4.6 · Pillow 13.0.0 · OpenCV 5.1.0 · Flask 3.1.3

### 1. Test suite (pytest)
`/home/user/.cache/venv311/bin/python -m pytest -q -p no:cacheprovider`
```
.........................................................                [100%]
57 passed in 29.62s
```
exit 0 · 30.8 s
- PASS · **all tests pass** · 57 passed in 29.62s

### 2. Generate the full benchmark from scratch
`/home/user/.cache/venv311/bin/python -m pixelproof generate --out /home/user/ctx/repro/bench --n 12 --seed 2026`
```
  shapes  d1: 12 tasks ✓  (19.2s)
  shapes  d2: 12 tasks ✓  (20.1s)
  shapes  d3: 12 tasks ✓  (22.8s)
  table   d1: 12 tasks ✓  (23.0s)
  table   d2: 12 tasks ✓  (23.3s)
  table   d3: 12 tasks ✓  (24.4s)
{
  "n_tasks": 252,
  "n_questions": 1098,
  "dataset_sha256": "c1e57e522215a01e3b557f13eff02d95cca5834d925e0e0ee0459aae3114bada",
  "build_seconds": 24.4
}
```
exit 0 · 24.8 s
- PASS · **benchmark regenerates bit-for-bit** · fresh c1e57e522215a01e… vs committed c1e57e522215a01e… · 252 tasks / 1098 questions in 24.4 s
- PASS · **every shipped task passed pixel verification** · 252 accepted of 256 attempts; rejected ones were resampled, never shipped

### 3. Audit (mutation testing, regeneration, duplicates, bias)
`/home/user/.cache/venv311/bin/python -m pixelproof audit --bench /home/user/ctx/repro/bench`
```
    "checked": 42,
    "identical": 42,
    "mismatches": []
  },
  "verification": {
    "acceptance_rate": 0.984,
    "rejections_by_reason": {
      "ambiguity_guard": 3,
      "verification_failed": 1
    }
  }
}
```
exit 0 · 20.2 s
- PASS · **mutation testing: verifiers catch every planted label bug** · 105/105 caught across 7 families
- PASS · **byte-identical regeneration from seeds** · 42/42 tasks identical
- PASS · **no duplicate images** · 0 exact duplicates · 10 near-duplicate pairs of 31626
- PASS · **answer position is not guessable** · normalised answer-position entropy 0.972

### 4. Evaluate baselines on the fresh build
`/home/user/.cache/venv311/bin/python -m pixelproof eval --bench /home/user/ctx/repro/bench --model oracle --model random --model sim:frontier --model sim:small --workers 4`
```
  925/1098  running acc=60.6%
  950/1098  running acc=60.8%
  975/1098  running acc=61.4%
  1000/1098  running acc=62.0%
  1025/1098  running acc=62.3%
  1050/1098  running acc=62.0%
  1075/1098  running acc=61.7%
  1098/1098  running acc=61.5%
oracle                                   acc=100.0%  n=1098
random                                   acc=16.7%  n=1098
sim:frontier                             acc=83.9%  n=1098
sim:small                                acc=61.5%  n=1098
```
exit 0 · 1.0 s
  - oracle: 100.0% (n=1098, 95% CI 99.7%–100.0%)
  - random: 16.7% (n=1098, 95% CI 14.6%–19.0%)
  - sim:frontier: 83.9% (n=1098, 95% CI 81.6%–85.9%)
  - sim:small: 61.5% (n=1098, 95% CI 58.6%–64.3%)
- PASS · **grader sanity: oracle scores 100 %** · 100.0% on 1098 questions
- PASS · **grader sanity: random is near chance** · 16.7%

### 5. Re-grade every committed real-model response
- PASS · **local:smolvlm-256m: stored verdicts reproduce** · 1098/1098 identical · accuracy 30.4%
- PASS · **local:smolvlm-500m: stored verdicts reproduce** · 492/492 identical · accuracy 44.7%

### 6. Naive-generator ablation (no guards, no pixel verification)
`/home/user/.cache/venv311/bin/python -m pixelproof naive-study --out /home/user/ctx/repro/naive_study --per-cell 30`
```
    shapes    54.4%
    table     12.2%
guarded   label-error rate 1.5%  (9/614 tasks)
    bars       0.0%
    clock      0.0%
    lines     10.3%
    pie        0.0%
    receipt    0.0%
    shapes     0.0%
    table      0.0%
pixelproof label-error rate 0.0% (every shipped task passes all pixel checks)
wrote /home/user/ctx/repro/naive_study/naive_study.json
```
exit 0 · 70.7 s
  - naive generator (trusts its renderer): 181/630 labels wrong or unprovable = 28.7%
  - guard rules only, no pixel verification: 9/614 = 1.5%
  - PixelProof (guards + pixel verification): 0 shipped (every shipped task passes all pixel checks)
- PASS · **naive-generator ablation reproduces** · naive 28.7% vs guarded 1.5% vs PixelProof 0% · committed study: 181 naive errors, fresh: 181

### 7a. Export verified tasks as training data (LLaVA)
`/home/user/.cache/venv311/bin/python -m pixelproof export --bench /home/user/ctx/repro/bench --format llava --out /home/user/ctx/repro/export`
```
exported 984 train + 114 test examples (llava) -> /home/user/ctx/repro/export
```
exit 0 · 1.4 s

### 7b. Build the HTML report
`/home/user/.cache/venv311/bin/python -m pixelproof report --bench /home/user/ctx/repro/bench`
```
wrote /home/user/ctx/repro/bench/report.html
```
exit 0 · 1.0 s
- PASS · **export + report build** · repro/export/, repro/bench/report.html

## Result: 13/13 checks passed in 150.8 s
