FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-noto-core && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py ai.py voice_text.py speakers.py voice_preview.py delivery.py .
COPY public ./public
ENV PORT=3000 MEDEAR_BIND=0.0.0.0 MEDEAR_DB=/app/data/medear.db
EXPOSE 3000
CMD ["python", "server.py"]
