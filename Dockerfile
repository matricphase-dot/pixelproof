# One-command deploy (also works as a Hugging Face Docker Space: exposes port 7860)
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn
COPY . .
ENV MPLCONFIGDIR=/tmp/mpl PORT=7860
EXPOSE 7860
CMD ["sh", "-c", "gunicorn -w 2 -b 0.0.0.0:${PORT} 'pixelproof.webapp:create_app(\"bench\")'"]
