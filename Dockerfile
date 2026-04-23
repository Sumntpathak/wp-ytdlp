FROM python:3.12-slim

WORKDIR /app

# ffmpeg: yt-dlp uses it for HLS manifest parsing on some sites
# ca-certificates: TLS to upstream CDNs
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

ENV API_PORT=9000 PYTHONUNBUFFERED=1
EXPOSE 9000

# 2 workers, 60s timeout (some sites take time to resolve)
CMD ["gunicorn", "-b", "0.0.0.0:9000", "-w", "2", "-t", "60", "--access-logfile", "-", "app:app"]
