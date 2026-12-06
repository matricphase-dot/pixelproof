# Submission checklist (deadline: 6 Dec 2026, 11:59 PM IST)

Everything is already built: code, real-model results, report, pitch deck and narrated demo video.
What's left is **publishing** (about 20 minutes).

## 1. Push to GitHub
```bash
cd pixelproof
# create an EMPTY public repo named 'pixelproof' on github.com (no README), then:
git remote add origin https://github.com/matricphase-dot/pixelproof.git
git branch -M main && git push -u origin main
```
Large files: the repo is about 40 MB, including the 22 MB demo video, which is fine for GitHub (the per-file limit is 100 MB).

## 2. Put your GitHub URL on the closing slide (optional, 1 min)
```bash
pip install playwright python-pptx pillow qrcode && python -m playwright install chromium
PIXELPROOF_GITHUB="github.com/matricphase-dot/pixelproof" python docs/build_deck.py
git commit -am "deck: github link" && git push
```

## 3. Upload the demo video
Upload `docs/PixelProof_Demo.mp4` (4:49, 1080p, narrated) to **YouTube (unlisted)** or Google Drive ("anyone with the link").
Open the link in an incognito window to check it plays.

## 4. (Optional, 15 min) Public live demo
Create a free Hugging Face Space (Docker SDK) and push this repo to it. See `deploy/HUGGINGFACE_SPACE.md`.
A clickable live link strongly supports "Working Implementation".

## 5. (Optional) Add a frontier model
```bash
export GEMINI_API_KEY=...        # free key: https://aistudio.google.com/apikey
python -m pixelproof eval --bench bench --model gemini:gemini-2.5-flash --limit 240 --rpm 9
python -m pixelproof diagnose && python -m pixelproof report
python docs/make_figures.py && python docs/build_deck.py
```

## 6. Submit on Hack2skill
Dashboard → https://hack2skill.com/event/innodata/dashboard/roadmap
- Challenge: **Challenge 02 · Visual Task Factory**
- GitHub repo link
- Live demo link: https://pixelproof-axxg.onrender.com
- Demo video link
- Validation evidence: `validation/README.md` (reproduction log 13/13, failure cases, manual-fix log)
- Technical explanation: link to `docs/TECHNICAL_EXPLANATION.md` in the repo (they ask for "a brief technical explanation")
- Deck: `docs/PixelProof_Pitch.pptx` (or `docs/PixelProof_Pitch.pdf` if they ask for PDF)
- Short description (copy-paste):

> **PixelProof** (live: https://pixelproof-axxg.onrender.com) is a self-verifying visual task factory. It generates unlimited synthetic visual tasks across 7 families (bar, line and pie charts, shape scenes, data tables, analog clocks and Indian GST invoices), 9 skills and 3 difficulty levels. Every answer is computed from a seeded scene spec and then **independently re-derived from the rendered pixels** (colour masks, contour classification, pixel read-back, glyph OCR, clock-hand angles, invoice arithmetic); only tasks that pass are accepted. We show why this matters: from the same seeds, a **naive generator ships 28.7% wrong labels**, guard rules alone 1.5%, PixelProof 0%. Mutation testing shows the verifiers catch **105/105** injected label errors, and every task regenerates byte-identically. One command (`python scripts/reproduce.py`, also inside Docker) rebuilds the whole benchmark from scratch, matches its SHA-256, and re-checks every claim: **13/13 checks pass**. We evaluated **real VLMs fully offline** on 252 tasks / 1,098 questions (SmolVLM-256M 30.4%, SmolVLM-500M 44.7%, random 16.7%). On invoices, the model reads the total correctly 94% of the time but answers "does this bill add up?" correctly only 33%, and the bigger 500M model reads totals at 100% yet approves 9 of 10 wrong bills: **models can read a bill but cannot check it**. **Counterfactual probes** re-render the same verified scene with one irrelevant change (or reverse the answer options): the model keeps its answer only 49% of the time. An automatic **error taxonomy** explains failures (1/36 clocks read, 81% of present objects denied, first-option bias). Any API model (Gemini, OpenAI, Claude, Grok, OpenRouter, Ollama) plugs in with one flag; verified data exports to LLaVA / Hugging Face / OpenAI fine-tuning formats. It ships as a deployable web product: a live playground, a **benchmark-your-model** page (bring your own API key, results on the exact same verified questions as the reference models, failure gallery) and a **dataset generator** that downloads pixel-verified training data, plus an HTML report, Docker / Render deploy configs and 57 tests.

Submit **early** (a few hours before 11:59 PM). Portals get slow near the deadline.
