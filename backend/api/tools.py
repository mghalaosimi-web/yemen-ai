from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, Response
from pydantic import BaseModel, Field
import io
from pathlib import Path
from app.api.routes import get_claims
from backend.services import tool_runtime

router = APIRouter(prefix="/api/tools", tags=["python-tools"])


class RecordsInput(BaseModel):
    records: list[dict] = Field(min_length=1, max_length=10000)


class ChartInput(RecordsInput):
    x: str = Field(min_length=1, max_length=200)
    y: str = Field(default="", max_length=200)
    kind: str = Field(default="bar", pattern="^(bar|line|scatter|histogram|box|pie)$")


@router.get("/catalog")
def tools_catalog(claims=Depends(get_claims)):
    return tool_runtime.catalog()

@router.get("/registry")
def tools_registry(claims=Depends(get_claims)):
    return tool_runtime.registry()


@router.get("/plotly.js")
def plotly_bundle(claims=Depends(get_claims)):
    """Serve the chart renderer from the installed package, without a third-party CDN."""
    try:
        from plotly.offline import get_plotlyjs
        bundle = get_plotlyjs()
    except ImportError as exc:
        raise HTTPException(status_code=503, detail="Interactive chart renderer is not installed") from exc
    return Response(
        content=bundle,
        media_type="application/javascript",
        headers={"Cache-Control": "private, max-age=86400"},
    )


@router.post("/analyze")
def analyze(body: RecordsInput, claims=Depends(get_claims)):
    try:
        return tool_runtime.analyze_records(body.records)
    except (ValueError, ImportError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/chart")
def chart(body: ChartInput, claims=Depends(get_claims)):
    try:
        return {"chart": tool_runtime.build_chart(body.records, body.x, body.y, body.kind)}
    except (ValueError, ImportError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/ocr")
async def ocr(file: UploadFile = File(...), language: str = "ara+eng", claims=Depends(get_claims)):
    if file.content_type not in {"image/png", "image/jpeg", "image/webp", "image/tiff"}:
        raise HTTPException(status_code=415, detail="Supported image formats: PNG, JPEG, WEBP, TIFF")
    content = await file.read(tool_runtime.MAX_IMAGE_BYTES + 1)
    try:
        return tool_runtime.recognize_image(content, language)
    except (ValueError, ImportError, OSError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


async def _read_table_upload(file: UploadFile):
    name = Path(file.filename or "").name.lower()
    if not name.endswith((".csv", ".xlsx")):
        raise HTTPException(status_code=415, detail="Upload a CSV or XLSX file")
    raw = await file.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds 8 MB")
    try:
        import pandas as pd
        if name.endswith(".csv"):
            frame = pd.read_csv(io.BytesIO(raw), nrows=tool_runtime.MAX_ROWS + 1)
        else:
            frame = pd.read_excel(io.BytesIO(raw), nrows=tool_runtime.MAX_ROWS + 1)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not read tabular file: {str(exc)[:180]}") from exc
    if frame.empty:
        raise HTTPException(status_code=422, detail="The uploaded table is empty")
    if len(frame.columns) > tool_runtime.MAX_COLUMNS:
        raise HTTPException(status_code=422, detail=f"Maximum columns is {tool_runtime.MAX_COLUMNS}")
    frame.attrs["truncated_to_max_rows"] = len(frame) > tool_runtime.MAX_ROWS
    if frame.attrs["truncated_to_max_rows"]:
        frame = frame.iloc[:tool_runtime.MAX_ROWS].copy()
        frame.attrs["truncated_to_max_rows"] = True
    return frame


@router.post("/analyze-file")
async def analyze_file(file: UploadFile = File(...), claims=Depends(get_claims)):
    frame = await _read_table_upload(file)
    records = frame.astype(object).where(frame.notna(), None).to_dict(orient="records")
    try:
        result = tool_runtime.analyze_records(records)
        result["source_filename"] = Path(file.filename or "dataset").name
        result["truncated_to_10000_rows"] = bool(frame.attrs.get("truncated_to_max_rows", False))
        return result
    except (ValueError, ImportError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/chart-file")
async def chart_file(
    file: UploadFile = File(...),
    x: str = Form(..., min_length=1, max_length=200),
    y: str = Form(default="", max_length=200),
    kind: str = Form(default="bar", pattern="^(bar|line|scatter|histogram|box|pie)$"),
    claims=Depends(get_claims),
):
    frame = await _read_table_upload(file)
    records = frame.astype(object).where(frame.notna(), None).to_dict(orient="records")
    try:
        return {"chart": tool_runtime.build_chart(records, x, y, kind), "rows": len(frame), "truncated_to_10000_rows": bool(frame.attrs.get("truncated_to_max_rows", False))}
    except (ValueError, ImportError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class MathInput(BaseModel):
    expression: str = Field(min_length=1, max_length=512)


class UnitConvertInput(BaseModel):
    value: float
    from_unit: str = Field(min_length=1, max_length=40)
    to_unit: str = Field(min_length=1, max_length=40)


class JsonInput(BaseModel):
    raw_json: str = Field(min_length=1, max_length=200000)


class TextInput(BaseModel):
    text: str = Field(min_length=1, max_length=200000)
    strip_diacritics: bool = False


@router.post("/calculate")
def calculate(body: MathInput, claims=Depends(get_claims)):
    try:
        return tool_runtime.evaluate_math(body.expression)
    except (ValueError, SyntaxError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/convert")
def convert(body: UnitConvertInput, claims=Depends(get_claims)):
    try:
        return tool_runtime.convert_units(body.value, body.from_unit, body.to_unit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/json")
def inspect_json(body: JsonInput, claims=Depends(get_claims)):
    try:
        return tool_runtime.analyze_json(body.raw_json)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/text")
def inspect_text(body: TextInput, claims=Depends(get_claims)):
    try:
        return tool_runtime.analyze_text(body.text, strip_diacritics=body.strip_diacritics)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class DateTimeInput(BaseModel):
    date_a: str | None = Field(default=None, max_length=20)
    date_b: str | None = Field(default=None, max_length=20)


class EncodeInput(BaseModel):
    text: str = Field(min_length=1, max_length=200000)
    operation: str = Field(default="sha256", pattern="^(sha256|md5|base64_encode|base64_decode)$")


@router.post("/datetime")
def datetime_tool(body: DateTimeInput, claims=Depends(get_claims)):
    try:
        return tool_runtime.datetime_info(body.date_a, body.date_b)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/encode")
def encode_tool(body: EncodeInput, claims=Depends(get_claims)):
    try:
        return tool_runtime.hash_or_encode(body.text, body.operation)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/map")
def map_lookup(q: str, claims=Depends(get_claims)):
    from backend.services.media_and_maps import lookup_location
    try:
        return lookup_location(q)
    except ValueError as exc:
        raise HTTPException(status_code=404 if "not found" in str(exc).lower() else 422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Map lookup service temporarily unavailable") from exc


@router.get("/images")
def image_search(q: str, limit: int = 3, claims=Depends(get_claims)):
    from backend.services.media_and_maps import search_images
    try:
        return search_images(q, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Image search service temporarily unavailable") from exc


@router.get("/youtube")
def youtube_search(q: str, limit: int = 3, claims=Depends(get_claims)):
    from backend.services.media_and_maps import search_youtube
    try:
        return search_youtube(q, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="YouTube search service temporarily unavailable") from exc


@router.get("/image-gen/status")
def image_gen_status(claims=Depends(get_claims)):
    from backend.services.image_generation import get_quota_status
    return get_quota_status(str(claims["sub"]))


@router.get("/generated/{image_id}")
def serve_generated_image(image_id: str, claims=Depends(get_claims)):
    from fastapi.responses import Response
    from backend.services.image_generation import load_generated_image
    found = load_generated_image(image_id)
    if not found:
        raise HTTPException(status_code=404, detail="Generated image not found")
    data, mime = found
    return Response(
        content=data,
        media_type=mime,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=86400",
        },
    )



