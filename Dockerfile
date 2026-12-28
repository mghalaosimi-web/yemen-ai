FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
# System tools required by OCR, graph rendering and audio metadata/decoding.
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-ara tesseract-ocr-eng fonts-dejavu-core \
    graphviz ffmpeg \
    && rm -rf /var/lib/apt/lists/*
RUN tesseract --list-langs 2>/dev/null | grep -qx ara && tesseract --list-langs 2>/dev/null | grep -qx eng
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p /app/data/uploads/courses /app/data/exports /app/data/backups \
    && groupadd --system yemenai \
    && useradd --system --gid yemenai --home-dir /app --shell /usr/sbin/nologin yemenai \
    && chown -R yemenai:yemenai /app/data
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD ["python", "-c", "import json, os, urllib.request; response = urllib.request.urlopen('http://127.0.0.1:' + os.getenv('PORT', '8000') + '/api/health', timeout=3); payload = json.load(response); assert payload.get('status') == 'ok'"]
USER yemenai
EXPOSE 8000 7860
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
