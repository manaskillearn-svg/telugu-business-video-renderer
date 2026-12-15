FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg fonts-noto-core fonts-noto-extra fontconfig \
    && fc-cache -f \
    && fc-match "Noto Sans Telugu" \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .

ENV PORT=8000
ENV OUTPUT_DIR=/app/videos
RUN mkdir -p /app/videos

CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${PORT}"]
