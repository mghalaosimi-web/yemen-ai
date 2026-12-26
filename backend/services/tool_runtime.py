"""Safe, bounded Python tool runtime for Yemen AI.

This module exposes explicit data/chart/OCR operations. It never executes arbitrary
Python supplied by a user and never downloads model weights at request time.
"""
from __future__ import annotations

import importlib.util
import io
import json
from typing import Any

from app.core.config import MAX_MESSAGE_CHARS

MAX_ROWS = 10_000
MAX_COLUMNS = 50
MAX_IMAGE_BYTES = 8 * 1024 * 1024


def _available(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def catalog() -> dict[str, Any]:
    """Describe installed packages separately from capabilities exposed by public tool routes."""
    import shutil
    import subprocess

    groups = {
        "visualization": {
            "plotly": ("plotly", "إنشاء رسوم تفاعلية من ملفات CSV وXLSX.", "يتطلب pandas وPlotly؛ تُحمّل مكتبة العرض من مسار الخادم المحلي."),
            "matplotlib": ("matplotlib", "إنشاء رسوم ثابتة وتحليلات مرئية.", "مثبتة وحدها لا تكفي؛ لا يوجد مسار عام يشغلها حالياً."),
            "seaborn": ("seaborn", "رسوم إحصائية مبنية على Matplotlib.", "تتطلب Matplotlib وبيانات مناسبة؛ لا يوجد مسار عام مخصص لها."),
            "altair": ("altair", "تصوير البيانات التصريحي.", "تتطلب Vega-Lite renderer؛ لا يوجد مسار عام مخصص لها."),
            "bokeh": ("bokeh", "تصوير تفاعلي للبيانات.", "تتطلب BokehJS؛ لا يوجد مسار عام مخصص لها."),
            "networkx": ("networkx", "تحليل الشبكات والرسوم البيانية.", "تتطلب بيانات شبكة؛ لا يوجد مسار عام مخصص لها."),
            "graphviz": ("graphviz", "تخطيط الرسوم والعلاقات.", "يتطلب برنامج dot من Graphviz؛ لا يوجد مسار عام مخصص لها."),
        },
        "data_science": {
            "pandas": ("pandas", "تحليل CSV وXLSX والإحصاءات والقيم المفقودة.", "يتطلب openpyxl لقراءة XLSX؛ حدود الرفع 8 MB و10,000 صف و50 عموداً."),
            "polars": ("polars", "معالجة جداول البيانات بكفاءة.", "لا يوجد مسار عام يربط Polars حالياً."),
            "duckdb": ("duckdb", "استعلامات تحليلية على البيانات.", "لا يوجد مسار SQL عام مخصص لها."),
            "numpy": ("numpy", "الحسابات والمصفوفات العددية.", "تُستخدم تبعياً لبعض حزم التحليل؛ لا يوجد زر تشغيل عام مستقل."),
            "scipy": ("scipy", "الخوارزميات العلمية والإحصائية.", "لا يوجد مسار عام مخصص لها."),
            "statsmodels": ("statsmodels", "النمذجة الإحصائية.", "لا يوجد مسار عام مخصص لها."),
            "scikit_learn": ("sklearn", "التعلم الآلي التقليدي.", "لا يوجد مسار عام لتدريب أو تشغيل نماذج المستخدم."),
            "sympy": ("sympy", "الجبر الرمزي والحسابات الرياضية.", "لا يوجد مسار عام مخصص لها."),
        },
        "geospatial": {
            "shapely": ("shapely", "معالجة الأشكال الهندسية المكانية.", "لا يوجد مسار GIS عام مخصص لها."),
            "pyproj": ("pyproj", "تحويل الإحداثيات وأنظمة الإسقاط.", "لا يوجد مسار GIS عام مخصص لها."),
            "folium": ("folium", "إنشاء خرائط Leaflet.", "لا يوجد مسار خرائط عام مخصص لها."),
            "geopy": ("geopy", "عمليات الترميز الجغرافي.", "يتطلب مزود ترميز جغرافي؛ لا يوجد مسار عام مخصص لها."),
            "geopandas": ("geopandas", "تحليل البيانات الجغرافية.", "تتطلب محركات GIS إضافية؛ لا يوجد مسار عام مخصص لها."),
        },
        "image_audio": {
            "pillow": ("PIL", "قراءة الصور والتحقق من سلامتها قبل OCR.", "تُستخدم مع pytesseract وTesseract."),
            "opencv": ("cv2", "معالجة الصور والرؤية الحاسوبية.", "لا يوجد مسار عام مخصص لها."),
            "scikit_image": ("skimage", "معالجة الصور العلمية.", "لا يوجد مسار عام مخصص لها."),
            "pytesseract": ("pytesseract", "استخراج النص من الصور عبر Tesseract.", "يتطلب برنامج Tesseract وبيانات اللغتين ara وeng."),
            "librosa": ("librosa", "تحليل الإشارات والخصائص الصوتية.", "لا يوجد مسار تفريغ صوتي عام مخصص لها."),
            "soundfile": ("soundfile", "قراءة وكتابة ملفات الصوت.", "لا يوجد مسار صوتي عام مخصص لها."),
            "faster_whisper": ("faster_whisper", "تفريغ الصوت باستخدام Whisper.", "غير مثبت افتراضياً؛ يتطلب أوزان نموذج وموارد CPU/RAM، ولا يوجد endpoint مفعّل."),
            "piper": ("piper", "تحويل النص إلى كلام محلياً.", "يتطلب نموذج صوت محلياً؛ لا يوجد endpoint مفعّل."),
            "kokoro": ("kokoro", "تحويل النص إلى كلام.", "يتطلب أوزان النموذج؛ لا يوجد endpoint مفعّل."),
            "easyocr": ("easyocr", "OCR متعدد اللغات.", "يتطلب أوزان النماذج؛ لا يوجد endpoint مفعّل."),
            "paddleocr": ("paddleocr", "OCR متعدد اللغات.", "يتطلب نماذج Paddle؛ لا يوجد endpoint مفعّل."),
        },
        "automation_documents": {
            "playwright": ("playwright", "أتمتة المتصفح والاختبارات.", "يتطلب تثبيت browser binaries؛ لا يُعرض كأداة متصفح عامة للمستخدم."),
            "apscheduler": ("apscheduler", "جدولة المهام داخل التطبيق.", "المكتبة وحدها لا تشغل جدولة مستمرة؛ لا يوجد مسار عام لها."),
            "prefect": ("prefect", "تنسيق تدفقات العمل.", "لا يوجد worker أو deployment مفعّل."),
            "rq": ("rq", "طوابير المهام.", "يتطلب Redis وworker؛ لا توجد خدمة خلفية مفعّلة."),
            "docling": ("docling", "استخراج المستندات وتحويلها.", "يتطلب نماذج وموارد إضافية؛ لا يوجد مسار عام مربوط به."),
            "unstructured": ("unstructured", "استخراج محتوى المستندات.", "قد يتطلب أدوات نظام إضافية؛ لا يوجد مسار عام مربوط به."),
            "mcp": ("mcp", "بروتوكول توصيل الأدوات.", "لا يوجد خادم MCP عام مفعّل."),
            "openpyxl": ("openpyxl", "قراءة ملفات Excel بصيغة XLSX.", "يُستخدم عبر pandas في مسار تحليل الملفات."),
        },
    }

    ocr_runtime = False
    tesseract = shutil.which("tesseract")
    if tesseract and _available("PIL") and _available("pytesseract"):
        try:
            import pytesseract
            languages = set(pytesseract.get_languages(config=""))
            ocr_runtime = {"ara", "eng"}.issubset(languages)
        except Exception:
            ocr_runtime = False

    pandas_ready = _available("pandas")
    xlsx_ready = pandas_ready and _available("openpyxl")
    plotly_ready = pandas_ready and _available("plotly")
    exposed = {
        "pandas": pandas_ready,
        "openpyxl": xlsx_ready,
        "plotly": plotly_ready,
        "PIL": ocr_runtime,
        "pytesseract": ocr_runtime,
    }
    result: dict[str, Any] = {}
    for group, packages in groups.items():
        result[group] = {}
        for name, (module, purpose, requirements) in packages.items():
            installed = _available(module)
            available = installed and exposed.get(module, False)
            result[group][name] = {
                "installed": installed,
                "available": available,
                "purpose": purpose,
                "requirements": requirements,
                "status": "available" if available else ("installed_not_exposed" if installed else "not_installed"),
            }
    result["runtime_notes"] = {
        "speech_models": "Package presence does not mean an Arabic speech model is installed or a transcription endpoint is active.",
        "browser": "Playwright is used by CI tests; arbitrary user browser automation is not exposed.",
        "ocr": "OCR is available only when Tesseract and both ara/eng language packs are detected.",
        "data": "CSV/XLSX analysis is bounded to 8 MB, 10,000 rows and 50 columns.",
        "security": "No arbitrary Python or Shell execution is exposed to chat users.",
    }
    result["automatic_chat_routing"] = {
        "enabled": True,
        "tools": ["tabular_analysis", "csv_file_analysis", "xlsx_file_analysis"],
        "trigger": "Explicit analysis request plus a recognizable inline Markdown/CSV/TSV table, or an authenticated CSV/XLSX chat attachment.",
        "mode": "local_deterministic",
        "manual_tool_selection_required": False,
        "limitations": "CSV/XLSX chat attachments are indexed and analyzed automatically. Other document types are indexed for grounded questions; chart creation remains an explicit tool action.",
    }
    return result


def registry() -> dict[str, Any]:
    """Return the live capability registry with real dependencies, routes and access boundaries."""
    state = catalog()

    def package(group: str, name: str) -> dict[str, Any]:
        return state.get(group, {}).get(name, {})

    def status_for(
        dependencies: list[tuple[str, str]],
        *,
        automatically_routable: bool = False,
        api_only: bool = False,
        configured: bool = True,
    ) -> str:
        entries = [package(group, name) for group, name in dependencies]
        if any(not item.get("installed", False) for item in entries):
            return "NOT_INSTALLED"
        if not configured or any(
            item.get("installed", False) and not item.get("available", False)
            for item in entries
        ):
            return "NOT_CONFIGURED"
        if automatically_routable:
            return "AUTOMATICALLY_ROUTABLE"
        if api_only:
            return "API_ONLY"
        return "AVAILABLE"

    ocr_available = bool(package("image_audio", "pytesseract").get("available"))

    tools = [
        {
            "name": "inline_table_analysis",
            "description": "Analyze explicit Markdown/CSV/TSV tables supplied in a chat message.",
            "method": "POST /api/chat",
            "input_schema": {"message": "string containing an explicit analysis request and table"},
            "output_schema": {"answer": "string", "evidence": "computed statistics"},
            "permission": "public chat with existing rate limits; authenticated users also supported",
            "limits": {"rows": MAX_ROWS, "columns": MAX_COLUMNS, "message_characters": MAX_MESSAGE_CHARS},
            "dependencies": ["pandas"],
            "status": status_for([("data_science", "pandas")], automatically_routable=True),
            "automatically_routable": True,
        },
        {
            "name": "analyze_file",
            "description": "Analyze uploaded CSV and XLSX data and return descriptive statistics.",
            "method": "POST /api/tools/analyze-file",
            "input_schema": {"file": "CSV or XLSX multipart upload"},
            "output_schema": {"rows": "integer", "columns": "array", "numeric_statistics": "object", "missing_values": "object"},
            "permission": "authenticated",
            "limits": {"file_bytes": 8 * 1024 * 1024, "rows": MAX_ROWS, "columns": MAX_COLUMNS},
            "dependencies": ["pandas", "openpyxl for XLSX"],
            "status": status_for(
                [("data_science", "pandas"), ("automation_documents", "openpyxl")],
                automatically_routable=True,
            ),
            "automatically_routable": True,
        },
        {
            "name": "chart_file",
            "description": "Build a local Plotly chart from an uploaded CSV or XLSX file.",
            "method": "POST /api/tools/chart-file",
            "input_schema": {"file": "CSV or XLSX", "x": "column name", "y": "column name", "kind": "bar|line|scatter|histogram|box|pie"},
            "output_schema": {"chart": "Plotly figure JSON"},
            "permission": "authenticated",
            "limits": {"file_bytes": 8 * 1024 * 1024, "rows": MAX_ROWS, "columns": MAX_COLUMNS},
            "dependencies": ["pandas", "openpyxl for XLSX", "plotly"],
            "status": status_for(
                [
                    ("data_science", "pandas"),
                    ("automation_documents", "openpyxl"),
                    ("visualization", "plotly"),
                ],
                api_only=True,
            ),
            "automatically_routable": False,
        },
        {
            "name": "ocr_image",
            "description": "Extract Arabic and English text from uploaded PNG/JPEG/WEBP/TIFF images.",
            "method": "POST /api/tools/ocr",
            "input_schema": {"file": "image upload", "language": "ara|eng|ara+eng"},
            "output_schema": {"text": "string", "language": "string", "engine": "tesseract"},
            "permission": "authenticated",
            "limits": {"file_bytes": MAX_IMAGE_BYTES},
            "dependencies": ["Pillow", "pytesseract", "Tesseract binary", "ara and eng tessdata"],
            "status": "AVAILABLE" if ocr_available else (
                "NOT_CONFIGURED" if package("image_audio", "pillow").get("installed")
                and package("image_audio", "pytesseract").get("installed")
                else "NOT_INSTALLED"
            ),
            "automatically_routable": False,
        },
        {
            "name": "export_content",
            "description": "Export conversation content as PDF, DOCX, XLSX, PPTX, CSV, Markdown or TXT.",
            "method": "POST /api/export/content",
            "input_schema": {"format": "pdf|docx|xlsx|pptx|csv|md|txt", "title": "string", "content": "string"},
            "output_schema": {"file": "download attachment"},
            "permission": "authenticated",
            "limits": {"content_bytes": 200 * 1024},
            "dependencies": ["reportlab", "python-docx", "openpyxl", "python-pptx"],
            "status": "AVAILABLE" if all(
                _available(module) for module in ("reportlab", "docx", "openpyxl", "pptx")
            ) else "NOT_INSTALLED",
            "automatically_routable": False,
        },
        {
            "name": "geospatial_analysis",
            "description": "GIS processing is not exposed through a dedicated public tool route in this deployment.",
            "method": None,
            "input_schema": None,
            "output_schema": None,
            "permission": "not exposed",
            "limits": {},
            "dependencies": ["shapely", "pyproj", "geopandas"],
            "status": "UNAVAILABLE" if any(_available(module) for module in ("shapely", "pyproj", "geopandas")) else "NOT_INSTALLED",
            "automatically_routable": False,
        },
        {
            "name": "arbitrary_python_execution",
            "description": "Running user-supplied Python, shell or SQL code on the application server is intentionally unsupported.",
            "method": None,
            "input_schema": None,
            "output_schema": None,
            "permission": "not exposed",
            "limits": {},
            "dependencies": [],
            "status": "UNSUPPORTED",
            "automatically_routable": False,
        },
    ]
    return {
        "version": "1.0",
        "tools": tools,
        "status_values": [
            "AVAILABLE", "UNAVAILABLE", "NOT_INSTALLED", "NOT_CONFIGURED",
            "UNSUPPORTED", "API_ONLY", "AUTOMATICALLY_ROUTABLE",
        ],
    }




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
    numeric_summary = json.loads(numeric.describe().to_json()) if not numeric.empty else {}
    numeric_statistics: dict[str, Any] = {}
    outlier_summary: dict[str, Any] = {}

    for column in numeric.columns:
        values = numeric[column].dropna()
        if values.empty:
            numeric_statistics[str(column)] = {
                "count": 0, "mean": None, "median": None, "std": None,
                "min": None, "max": None,
            }
            outlier_summary[str(column)] = {
                "method": "iqr_1_5", "count": 0,
                "lower_bound": None, "upper_bound": None,
            }
            continue

        def finite_number(value: Any) -> float | None:
            return float(value) if pd.notna(value) else None

        q1 = float(values.quantile(0.25))
        q3 = float(values.quantile(0.75))
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        outliers = values[(values < lower) | (values > upper)]

        numeric_statistics[str(column)] = {
            "count": int(values.count()),
            "mean": finite_number(values.mean()),
            "median": finite_number(values.median()),
            "std": finite_number(values.std()),
            "min": finite_number(values.min()),
            "max": finite_number(values.max()),
            "q1": q1,
            "q3": q3,
        }
        outlier_summary[str(column)] = {
            "method": "iqr_1_5",
            "count": int(outliers.count()),
            "lower_bound": lower,
            "upper_bound": upper,
        }

    categorical_summary: dict[str, Any] = {}
    categorical = frame.select_dtypes(exclude="number")
    for column in categorical.columns:
        values = frame[column].dropna()
        counts = values.astype(str).value_counts().head(5)
        categorical_summary[str(column)] = {
            "unique_count": int(values.nunique()),
            "top_values": [
                {"value": str(value), "count": int(count)}
                for value, count in counts.items()
            ],
        }

    grouped_summary: dict[str, Any] = {}
    if not numeric.empty:
        for column in list(categorical.columns)[:5]:
            grouped = frame.groupby(column, dropna=False, sort=False)
            group_rows = []
            for group_value, subset in grouped:
                if len(group_rows) >= 20:
                    break
                numeric_values: dict[str, Any] = {}
                for numeric_column in list(numeric.columns)[:10]:
                    values = subset[numeric_column].dropna()
                    numeric_values[str(numeric_column)] = {
                        "count": int(values.count()),
                        "mean": float(values.mean()) if not values.empty else None,
                        "median": float(values.median()) if not values.empty else None,
                    }
                group_rows.append({
                    "group": None if pd.isna(group_value) else str(group_value),
                    "rows": int(len(subset)),
                    "numeric": numeric_values,
                })
            grouped_summary[str(column)] = {
                "groups": group_rows,
                "truncated": int(grouped.ngroups) > 20 or len(numeric.columns) > 10,
            }

    time_trends: dict[str, Any] = {}
    date_candidates = [column for column in frame.columns if column not in numeric.columns][:5]
    for date_column in date_candidates:
        if date_column in numeric.columns:
            continue
        raw_dates = frame[date_column]
        if pd.api.types.is_datetime64_any_dtype(raw_dates):
            parsed_dates = pd.to_datetime(raw_dates, errors="coerce", utc=True)
        else:
            date_strings = raw_dates.astype(str)
            if not date_strings.str.contains(r"[-/:T]", regex=True).any():
                continue
            parsed_dates = pd.to_datetime(raw_dates, errors="coerce", utc=True)
        valid_dates = parsed_dates.notna()
        if int(valid_dates.sum()) < 3 or float(valid_dates.mean()) < 0.8:
            continue
        for numeric_column in list(numeric.columns)[:10]:
            points = pd.DataFrame({
                "date": parsed_dates,
                "value": numeric[numeric_column],
            }).dropna().sort_values("date")
            series = points.groupby("date")["value"].mean().sort_index()
            if len(series) < 3:
                continue
            first_value = float(series.iloc[0])
            last_value = float(series.iloc[-1])
            direction = (
                "increasing" if last_value > first_value
                else "decreasing" if last_value < first_value
                else "stable"
            )
            time_trends[f"{date_column}:{numeric_column}"] = {
                "date_column": str(date_column),
                "value_column": str(numeric_column),
                "points": int(len(series)),
                "method": "first_vs_last_mean",
                "direction": direction,
                "start_value": first_value,
                "end_value": last_value,
            }

    correlation = (
        json.loads(numeric.corr().to_json())
        if len(numeric.columns) > 1
        else {}
    )
    missing = {str(k): int(v) for k, v in frame.isna().sum().items()}
    return {
        "rows": int(len(frame)),
        "columns": [str(c) for c in frame.columns],
        "dtypes": {str(k): str(v) for k, v in frame.dtypes.items()},
        "missing_values": missing,
        "numeric_summary": numeric_summary,
        "numeric_statistics": numeric_statistics,
        "duplicate_rows": int(frame.duplicated().sum()),
        "outlier_summary": outlier_summary,
        "categorical_summary": categorical_summary,
        "grouped_summary": grouped_summary,
        "time_trends": time_trends,
        "correlation": correlation,
        "sample": json.loads(frame.head(10).to_json(orient="records", date_format="iso")),
    }

def build_chart(records: list[dict[str, Any]], x: str, y: str, kind: str = "bar") -> dict[str, Any]:
    if not records or len(records) > MAX_ROWS:
        raise ValueError(f"records must contain 1 to {MAX_ROWS} rows")
    if kind not in {"bar", "line", "scatter", "histogram", "box", "pie"}:
        raise ValueError("unsupported chart type")
    if kind != "histogram" and not y:
        raise ValueError("y is required for this chart type")
    import pandas as pd
    import plotly.express as px

    frame = pd.DataFrame.from_records(records)
    if x not in frame.columns or (kind != "histogram" and y not in frame.columns):
        raise ValueError("requested chart columns do not exist")
    if kind == "pie":
        figure = px.pie(frame, names=x, values=y)
    else:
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
