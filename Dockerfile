# PixelProof web product: home, playground, benchmark-your-model, dataset generator, report.
# Works on Render, Railway, Koyeb, Fly.io, Google Cloud Run and Hugging Face Docker Spaces (all honour $PORT).
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MPLCONFIGDIR=/tmp/mpl PORT=7860
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn==23.0.0
COPY . .
RUN useradd -m app && chown -R app /app
USER app
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request,os;urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"7860\")}/healthz')"
# ONE worker process (background jobs live in memory) with threads for concurrency
CMD ["sh", "-c", "gunicorn -w 1 --threads 8 --timeout 180 -b 0.0.0.0:${PORT} 'pixelproof.webapp:create_app()'"]
