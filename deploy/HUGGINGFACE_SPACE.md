# Deploy the playground as a free public demo (Hugging Face Spaces, ~5 minutes)

1. Create a Space at https://huggingface.co/new-space → SDK: **Docker** → Blank → Public.
2. Push this repo to it:
   ```bash
   git remote add space https://huggingface.co/spaces/<your-hf-username>/pixelproof
   git push space main
   ```
3. Add this header at the very top of `README.md` in the Space (HF reads it):
   ```yaml
   ---
   title: PixelProof
   emoji: 🔍
   colorFrom: blue
   colorTo: indigo
   sdk: docker
   app_port: 7860
   ---
   ```
4. Wait for the build (~3 min). Your live link `https://huggingface.co/spaces/<you>/pixelproof` can go into the submission form.

Optional: in Space settings → *Variables and secrets*, add `GEMINI_API_KEY` to enable "Ask model" with a real model in the live demo.

Local Docker: `docker build -t pixelproof . && docker run -p 7860:7860 pixelproof`
