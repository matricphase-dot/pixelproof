# Submission checklist (deadline: 6 Dec 2026, 11:59 PM IST)

## 1. (Strongly recommended, ~20 min) Add one REAL model result
Real numbers beat simulated ones for "Accuracy & Validation" and "Practical Impact".

**Option A: Google Gemini (free tier, no card)**
1. Go to https://aistudio.google.com/apikey → *Create API key*.
2. Run:
   ```bash
   export GEMINI_API_KEY=your_key          # Windows PowerShell: $env:GEMINI_API_KEY="your_key"
   python -m pixelproof eval --bench bench --model gemini:gemini-2.5-flash --limit 240 --rpm 9
   python -m pixelproof report --bench bench
   python docs/make_deck.py               # refresh deck numbers (optional)
   ```
   If you hit the daily free quota, use `gemini:gemini-2.5-flash-lite` or a smaller `--limit`.
   The run is resumable, so just run the same command again.

**Option B: local & free:** install Ollama, run `ollama pull qwen2.5vl:7b`, then
`python -m pixelproof eval --model ollama:qwen2.5vl:7b --limit 240`.

## 2. Push to GitHub
```bash
cd pixelproof
git init && git add . && git commit -m "PixelProof: self-verifying visual task factory"
# create an empty public repo named 'pixelproof' on github.com, then:
git remote add origin https://github.com/<your-username>/pixelproof.git
git branch -M main && git push -u origin main
```
Then replace `<your-username>` on the last slide of the deck (`docs/make_deck.py`, last slide) and re-run it.

## 3. Record the demo video (3 min)
Follow `docs/DEMO_VIDEO_SCRIPT.md`. Upload it to YouTube (unlisted) or Google Drive (anyone with the link can view).
Test the link in an incognito window.

## 4. Submit on Hack2skill
Dashboard → https://hack2skill.com/event/innodata/dashboard/roadmap
- Challenge: **Challenge 02 · Visual Task Factory**
- GitHub repo link
- Demo video link
- Deck: `docs/PixelProof_Pitch.pptx` (export to PDF if they ask for PDF)
- Short description (copy-paste):

> **PixelProof** is a self-verifying visual task factory. It generates unlimited synthetic visual tasks across 6 families (bar, line and pie charts, shape scenes, data tables, analog clocks), 9 skills and 3 difficulty levels. Every answer is computed from a seeded scene spec and then independently re-derived from the rendered pixels (colour masks, contour classification, pixel read-back, glyph OCR, clock-hand angles). Only tasks that pass are accepted. Mutation testing shows the verifiers catch 100% (90/90) of injected label errors, and every task regenerates byte-identically from its seed. It evaluates any VLM (Gemini, OpenAI, Claude, OpenRouter, Ollama) with robust answer parsing and produces a dashboard of per-skill and per-difficulty failures, plus a live playground where you can beat the AI.

Submit **early** (a few hours before 11:59 PM). Portals get slow near the deadline.
