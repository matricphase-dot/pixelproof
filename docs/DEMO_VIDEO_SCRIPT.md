# PixelProof: 3-minute demo video script

**Setup before recording:** run `python -m pixelproof demo` once, then start `python -m pixelproof serve`.
Open the playground (http://localhost:8000) in one tab and `bench/report.html` in another. Have a terminal ready.
If you added a real model (Gemini etc.), re-run `python -m pixelproof report` so it appears in the leaderboard.
Record at 1080p with OBS or Loom. Speak slowly. It's fine to cut between takes.

---

### 0:00–0:20 · Hook (show slide 1 / title)
> "AI models now read charts, tables and dashboards in production. But how do we know when they're right?
> And who checks the answer key? I built **PixelProof**: a visual task factory where every answer is proven from the pixels before any model is tested on it."

### 0:20–0:50 · The idea (slide 3, pipeline)
> "Each task starts from a seed. We sample a scene, reject anything ambiguous like ties, overlaps or hidden lines, render it, and ask questions whose answers come from the scene spec.
> Then a **second, independent code path** reads the rendered image back with computer vision and re-answers every question. A task is accepted only if both paths agree."

### 0:50–1:40 · Live playground (browser)
1. Family **bars**, difficulty **Medium**, click **Generate**.
   > "Here's a generated chart and its questions. Under 'Independent pixel verification' you can see the pixel read-back. Every bar was measured from the image to within one unit of the truth."
2. Switch to **clock**, **Hard**, seed **42**.
   > "Clocks are famously hard for VLMs. Our verifier finds both hands from radial pixel profiles: minute hand at 47.8 degrees, hour hand at 154, so 5:08."
3. Type answers yourself → **Check my answers**. Then choose a model → **Ask model**.
   > "You can play against the AI. Here the model got the time right but misidentified the hour hand."
4. Click **🎲 Random** twice.
   > "Every click is a new verified task. The same seed always gives the exact same bytes."

### 1:40–2:20 · Report (browser tab)
- Top cards: "216 verified images, 906 questions, 99% pass verification, 36/36 bit-exact regenerations, and 90/90 injected label errors caught."
- Leaderboard + skill heatmap:
  > "Results by family and by skill. Time reading and multi-step reasoning break first, and accuracy falls as difficulty rises, which shows the difficulty knob works."
  (If you only have simulated rows, say: "the orange-tagged rows are simulated stand-ins for the offline demo. Plugging in a real model is one command.")
- Scroll to **Validation** and **Meaningful variation**:
  > "We test our testers: we inject label bugs like a shifted bar, a recoloured shape or a clock 7 minutes off, and the verifiers catch all 90. Zero duplicate images, balanced answers, no position bias."
- Show the failure gallery briefly.

### 2:20–2:45 · Terminal
```bash
python -m pixelproof generate --n 12        # ~20 s
python -m pixelproof eval --model gemini:gemini-2.5-flash --limit 240 --rpm 9
python -m pytest -q                          # 41 passed
```
> "It's all a CLI. It works with Gemini, OpenAI, Claude, OpenRouter, Groq or a local Ollama model. Adding a new task family is about 150 lines."

### 2:45–3:00 · Close
> "PixelProof gives unlimited, uncontaminated, provably correct visual tasks, with diagnostics that show exactly where a model fails. Don't trust the label. Prove it from the pixels. Thank you!"
