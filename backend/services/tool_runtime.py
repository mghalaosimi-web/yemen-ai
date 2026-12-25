"""Safe, bounded Python tool runtime for Yemen AI.

This module exposes explicit data/chart/OCR operations. It never executes arbitrary
Python supplied by a user and never downloads model weights at request time.
"""
from __future__ import annotations

import importlib.util
import io
import json
from typing import Any

MAX_ROWS = 10_000
MAX_COLUMNS = 50
MAX_IMAGE_BYTES = 8 * 1024 * 1024


def _available(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def catalog() -> dict[str, Any]:
    groups = {
        "visualization": {
            "plotly": "plotly", "matplotlib": "matplotlib", "seaborn": "seaborn",
            "altair": "altair", "bokeh": "bokeh", "networkx": "networkx",
            "graphviz": "graphviz",
        },
        "data_science": {
            "pandas": "pandas", "polars": "polars", "duckdb": "duckdb",
            "numpy": "numpy", "scipy": "scipy", "statsmodels": "statsmodels",
            "scikit_learn": "sklearn", "sympy": "sympy",
        },
        "geospatial": {
            "shapely": "shapely", "pyproj": "pyproj", "folium": "folium",
            "geopy": "geopy", "geopandas": "geopandas",
        },
        "image_audio": {
            "pillow": "PIL", "opencv": "cv2", "scikit_image": "skimage",
            "pytesseract": "pytesseract", "librosa": "librosa",
            "soundfile": "soundfile", "faster_whisper": "faster_whisper",
            "piper": "piper", "kokoro": "kokoro", "easyocr": "easyocr",
            "paddleocr": "paddleocr",
        },
        "automation_documents": {
            "playwright": "playwright", "apscheduler": "apscheduler",
            "prefect": "prefect", "rq": "rq", "docling": "docling",
            "unstructured": "unstructured", "mcp": "mcp",
        },
    }
    result = {
        group: {name: {"installed": _available(module)} for name, module in packages.items()}
        for group, packages in groups.items()
    }
    result["runtime_notes"] = {
        "speech_models": "Package presence does not mean an Arabic voice/model is installed.",
        "browser": "Playwright requires browser binaries and system dependencies.",
        "ocr": "Arabic OCR requires the tesseract-ocr-ara language data.",
        "automation": "No arbitrary shell or unrestricted browser execution is exposed.",
    }
    return result


def analyze_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    if not records:
        raise ValueError("records must contain at least one row")
    if len(records) > MAX_ROWS:
        raise ValueError(f"maximum rows is {MAX_ROWS}")
    import pandas as pd

    frame = pd.DataFrame.from_records(records)
    if frame.empty or len(frame.columns) > MAX_COLUMNS:
        raise ValueError(f"maximum columns is {MAX_COLUMNS}")
    numeric = frame.select_dtypes(include="number")
    summary = {}
    if not numeric.empty:
        summary = json.loads(numeric.describe().to_json())
    missing = {str(k): int(v) for k, v in frame.isna().sum().items()}
    return {
        "rows": int(len(frame)),
        "columns": [str(c) for c in frame.columns],
        "dtypes": {str(k): str(v) for k, v in frame.dtypes.items()},
        "missing_values": missing,
        "numeric_summary": summary,
        "sample": json.loads(frame.head(10).to_json(orient="records", date_format="iso")),
    }


def build_chart(records: list[dict[str, Any]], x: str, y: str, kind: str = "bar") -> dict[str, Any]:
    if not records or len(records) > MAX_ROWS:
        raise ValueError(f"records must contain 1 to {MAX_ROWS} rows")
    if kind not in {"bar", "line", "scatter", "histogram", "box"}:
        raise ValueError("unsupported chart type")
    if kind != "histogram" and not y:
        raise ValueError("y is required for this chart type")
    import pandas as pd
    import plotly.express as px

    frame = pd.DataFrame.from_records(records)
    if x not in frame.columns or (kind != "histogram" and y not in frame.columns):
        raise ValueError("requested chart columns do not exist")
    constructors = {
        "bar": px.bar, "line": px.line, "scatter": px.scatter,
        "histogram": px.histogram, "box": px.box,
    }
    figure = constructors[kind](frame, x=x, y=None if kind == "histogram" else y)
    return json.loads(figure.to_json())


def recognize_image(image: bytes, language: str = "ara+eng") -> dict[str, Any]:
    if language not in {"ara+eng", "ara", "eng"}:
        raise ValueError("language must be ara+eng, ara, or eng")
    if not image:
        raise ValueError("image is empty")
    if len(image) > MAX_IMAGE_BYTES:
        raise ValueError(f"image exceeds {MAX_IMAGE_BYTES} bytes")
    from PIL import Image
    import pytesseract

    with Image.open(io.BytesIO(image)) as source:
        source.verify()
    with Image.open(io.BytesIO(image)) as source:
        text = pytesseract.image_to_string(source, lang=language)
    return {"text": text.strip(), "language": language, "engine": "tesseract"}
