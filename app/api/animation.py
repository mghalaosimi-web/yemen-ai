"""FastAPI routes for Yemen AI Animation Studio, Skills, and Open Knowledge Sources."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.animation_sources import (
    list_animation_sources,
    sync_all_animation_sources,
    sync_animation_source,
)
from app.services.animation_studio import (
    export_scene_to_lottie,
    generate_animation_scene,
    generate_storyboard,
    get_studio_overview,
    list_animation_skills,
    list_projects,
    render_scene_to_svg,
    save_project,
    train_all_animation_skills,
    train_animation_skill,
)

router = APIRouter(prefix="/api/animation", tags=["animation"])


class GenerateAnimationRequest(BaseModel):
    prompt: str = Field(default="", max_length=600)
    skill_id: str | None = Field(default=None, max_length=64)
    style: str = Field(default="vibrant", max_length=32)
    duration_sec: float = Field(default=4.0, ge=1.0, le=20.0)
    fps: int = Field(default=30, ge=12, le=60)
    width: int = Field(default=800, ge=320, le=1920)
    height: int = Field(default=450, ge=240, le=1080)


class TrainSkillRequest(BaseModel):
    skill_id: str = Field(min_length=1, max_length=64)
    source_id: str | None = Field(default=None, max_length=64)


class ExportSvgRequest(BaseModel):
    scene: dict[str, Any]


@router.get("/overview")
def animation_overview():
    return get_studio_overview()


@router.get("/skills")
def animation_skills():
    return {"skills": list_animation_skills()}


@router.get("/sources")
def animation_sources():
    return {"sources": list_animation_sources()}


@router.post("/sources/sync-all")
async def animation_sync_all_sources():
    summary = await sync_all_animation_sources()
    return {"status": "ok", **summary}


@router.post("/sources/{source_id}/sync")
async def animation_sync_source(source_id: str):
    try:
        record = await sync_animation_source(source_id)
        return {"status": "ok", "source": record}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/train-all")
async def animation_train_all():
    summary = await train_all_animation_skills()
    return {"status": "ok", **summary}


@router.post("/train")
async def animation_train(req: TrainSkillRequest):
    try:
        result = await train_animation_skill(req.skill_id, req.source_id)
        return {"status": "ok", "training": result}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/generate")
def animation_generate(req: GenerateAnimationRequest):
    scene = generate_animation_scene(
        prompt=req.prompt,
        skill_id=req.skill_id,
        style=req.style,
        duration_sec=req.duration_sec,
        fps=req.fps,
        width=req.width,
        height=req.height,
    )
    return {"status": "ok", "scene": scene}


@router.post("/export/svg")
def animation_export_svg(req: ExportSvgRequest):
    svg = render_scene_to_svg(req.scene)
    return {"status": "ok", "svg": svg}


@router.get("/projects")
def animation_projects():
    return {"projects": list_projects()}


@router.post("/projects")
def animation_save_project(req: ExportSvgRequest):
    saved = save_project(req.scene)
    return {"status": "ok", "project": saved}


class StoryboardRequest(BaseModel):
    prompt: str = Field(min_length=2, max_length=600)
    scenes_count: int = Field(default=3, ge=2, le=6)
    style: str = Field(default="vibrant", max_length=32)


@router.post("/storyboard")
def animation_storyboard(req: StoryboardRequest):
    return {"status": "ok", "storyboard": generate_storyboard(req.prompt, scenes_count=req.scenes_count, style=req.style)}


@router.post("/export/lottie")
def animation_export_lottie(req: ExportSvgRequest):
    return {"status": "ok", "lottie": export_scene_to_lottie(req.scene)}
