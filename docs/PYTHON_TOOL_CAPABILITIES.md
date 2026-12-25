# Yemen AI — Python capability packs

This repository separates Python capabilities by runtime cost. The main application installs the
interactive charting, tabular analysis, scientific-computing, basic geospatial, image and audio
processing libraries in `requirements.txt`. The Docker image also installs Tesseract with Arabic
and English language data, Graphviz, and FFmpeg.

## Enabled API tools

All routes require an authenticated Yemen AI session:

- `GET /api/tools/catalog` — reports installed Python packages by capability group.
- `POST /api/tools/analyze` — bounded descriptive analysis for JSON records (up to 10,000 rows).
- `POST /api/tools/chart` — creates Plotly JSON for bar, line, scatter, histogram, and box charts.
- `POST /api/tools/analyze-file` — analyzes CSV/XLSX uploads (up to 8 MB and 10,000 rows).
- `POST /api/tools/chart-file` — builds a Plotly chart directly from an uploaded CSV/XLSX file.
- `POST /api/tools/ocr` — OCR for PNG/JPEG/WEBP/TIFF images using Tesseract (`ara+eng` by default).
- The assistant UI exposes these OCR, table-analysis, and interactive-chart actions in its Python tools panel.

These endpoints execute fixed, allow-listed operations. They do not execute arbitrary Python,
shell commands, user-supplied SQL, or unrestricted browser actions.

## Optional heavy profiles

Install only after verifying host RAM, disk, build duration, model licenses, and runtime constraints:

- `requirements-tools-media.txt`: faster-whisper, Piper, Kokoro, EasyOCR, PaddleOCR, Docling,
  and Unstructured. Several pull large ML runtimes. Model weights are not included and are never
  downloaded automatically at request time.
- `requirements-tools-automation.txt`: Playwright, Prefect, RQ, and MCP. Playwright additionally
  requires browser binaries and Linux system libraries; a package install alone does not provide
  a working browser.
- `requirements-tools-geospatial.txt`: GeoPandas and its native geospatial dependency stack.

## Important runtime distinctions

A package being installed is not the same as a complete capability being ready:

- Speech-to-text and text-to-speech need compatible model/voice files and a verified Arabic test.
- EasyOCR/PaddleOCR need model downloads and memory checks.
- Browser automation needs browser binaries, a strict URL allowlist/SSRF guard, per-user isolation,
  timeouts, and action auditing before it can be exposed to chat.
- Prefect/RQ need a durable broker/database and worker lifecycle for persistent jobs. APScheduler
  in a web process is not a durable distributed queue.
- GeoPandas needs a verified native geospatial stack.

No paid APIs, services, or infrastructure are introduced by these packages. Optional packs are not
installed in the Render Free production image by default because their transitive ML/browser/native
dependencies can exceed its resource budget or destabilize builds.
