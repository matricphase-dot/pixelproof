# Submission checklist (deadline: 6 Dec 2026, 11:59 PM IST)

Everything is already built: code, real-model results, report, pitch deck and narrated demo video.
What's left is **publishing** (about 20 minutes).

## 1. Push to GitHub
```bash
cd pixelproof
# create an EMPTY public repo named 'pixelproof' on github.com (no README), then:
git remote add origin https://github.com/<your-username>/pixelproof.git
git branch -M main && git push -u origin main
```
Large files: the repo is about 40 MB, including the 22 MB demo video, which is fine for GitHub (the per-file limit is 100 MB).

## 2. Put your GitHub URL on the closing slide (optional, 1 min)
```bash
pip install playwright python-pptx pillow && python -m playwright install chromium
PIXELPROOF_GITHUB="github.com/<your-username>/pixelproof" python docs/build_deck.py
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
- Demo video link
- Technical explanation: link to `docs/TECHNICAL_EXPLANATION.md` in the repo (they ask for "a brief technical explanation")
- Deck: `docs/PixelProof_Pitch.pptx` (or `docs/PixelProof_Pitch.pdf` if they ask for PDF)
- Short description (copy-paste):

> **PixelProof** is a self-verifying visual task factory. It generates unlimited synthetic visual tasks across 6 families (bar, line and pie charts, shape scenes, data tables, analog clocks), 9 skills and 3 difficulty levels. Every answer is computed from a seeded scene spec and then **independently re-derived from the rendered pixels** (colour masks, contour classification, pixel read-back, glyph OCR, clock-hand angles); only tasks that pass are accepted. Mutation testing shows the verifiers catch **90/90** injected label errors, and every task regenerates byte-identically from its seed. We evaluated **real VLMs fully offline** (SmolVLM-256M: 27.8%, SmolVLM-500M: 38.3%, random: 17.2%). **Counterfactual probes** re-render the same verified scene with one irrelevant change: the model keeps its answer only 48% of the time. An automatic **error taxonomy** shows why answers fail: 1/36 clocks read correctly, existence questions under-claimed 81% of the time, and option-order bias. Any API model (Gemini, OpenAI, Claude, OpenRouter, Ollama) plugs in with one flag. It ships with an HTML report, a live playground, Docker and 43 tests.

Submit **early** (a few hours before 11:59 PM). Portals get slow near the deadline.
