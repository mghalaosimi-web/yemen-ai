from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from app.api.routes import get_claims
from backend.services import tool_runtime

router = APIRouter(prefix="/api/tools", tags=["python-tools"])


class RecordsInput(BaseModel):
    records: list[dict] = Field(min_length=1, max_length=10000)


class ChartInput(RecordsInput):
    x: str = Field(min_length=1, max_length=200)
    y: str = Field(default="", max_length=200)
    kind: str = Field(default="bar", pattern="^(bar|line|scatter|histogram|box)$")


@router.get("/catalog")
def tools_catalog(claims=Depends(get_claims)):
    return tool_runtime.catalog()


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
