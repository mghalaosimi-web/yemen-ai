"""Unified Capabilities API: Live Deep Research, Unified Memory Snapshot, Checkpointed Missions, and Sigma/YARA Lab."""

from __future__ import annotations

import datetime as dt
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.routes import get_optional_claims
from app.services.code_sandbox import run_safe_python
from app.services.cyber_autonomous_core import list_missions, record_memory
from app.services.data_explorer import analyze_dataset
from app.services.deep_research import run_deep_research
from app.services.detection_lab import validate_and_test_detection_rule
from app.services.live_tools_runner import execute_live_tool, get_live_tools_catalog
from app.services.mini_app_builder import build_mini_web_app
from app.services.projects_plugins import (
    connect_external_plugin,
    create_project,
    delete_project,
    delete_project_chat,
    disconnect_external_plugin,
    get_plugins_hub,
    list_project_chats,
    list_projects,
    save_project_chat,
)
from app.services.smart_watchers import (
    add_user_watcher,
    list_user_watchers,
    run_watchers_check,
)
from app.services.unified_memory import build_memory_snapshot, save_memory_snapshot

router = APIRouter(prefix="/api/capabilities", tags=["capabilities"])
_OPTIONAL_CLAIMS = Depends(get_optional_claims)


def _actor(claims: dict[str, Any] | None) -> str:
    if claims and claims.get("sub"):
        return str(claims["sub"])
    return "guest"


class DeepResearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=400)
    include_security: bool = True


class MemorySnapshotRequest(BaseModel):
    preferences: dict[str, Any] | None = None
    notes: list[str] | None = None


class DetectionRuleRequest(BaseModel):
    rule_type: str = Field(default="sigma", max_length=16)
    rule_text: str = Field(min_length=5, max_length=10000)
    sample_text: str = Field(default="", max_length=20000)


class MissionAdvanceRequest(BaseModel):
    mission_id: str = Field(min_length=3, max_length=80)
    checkpoint_note: str = Field(default="", max_length=400)


@router.post("/deep-research")
async def capabilities_deep_research(req: DeepResearchRequest):
    try:
        return await run_deep_research(req.query, include_security=req.include_security)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/memory-snapshot")
def capabilities_get_memory(claims: dict[str, Any] | None = _OPTIONAL_CLAIMS):
    return build_memory_snapshot(_actor(claims))


@router.post("/memory-snapshot")
def capabilities_save_memory(req: MemorySnapshotRequest, claims: dict[str, Any] | None = _OPTIONAL_CLAIMS):
    return save_memory_snapshot(_actor(claims), preferences=req.preferences, notes=req.notes)


@router.post("/detection-rule")
def capabilities_detection_rule(req: DetectionRuleRequest):
    try:
        return validate_and_test_detection_rule(
            rule_type=req.rule_type,
            rule_text=req.rule_text,
            sample_text=req.sample_text,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/mission-advance")
def capabilities_advance_mission(req: MissionAdvanceRequest, claims: dict[str, Any] | None = _OPTIONAL_CLAIMS):
    actor = _actor(claims)
    missions = list_missions(actor, limit=50)
    mission = next((m for m in missions if m.get("mission_id") == req.mission_id), None)
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found.")
    note = req.checkpoint_note.strip() or f"Checkpoint recorded at {dt.datetime.now(dt.UTC).isoformat()}"
    mem = record_memory(
        actor_id=actor,
        layer="execution",
        title=f"Mission Checkpoint: {req.mission_id}",
        content=note,
        source="mission_control",
        verification_status="verified",
        related_skill=str(mission.get("mode") or "autonomous"),
    )
    return {"status": "ok", "mission_id": req.mission_id, "checkpoint": mem}


class VisualAssetRequest(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    kind: str = Field(default="diagram", max_length=24)
    nodes: list[str] = Field(default_factory=list, max_length=8)


@router.post("/visual-asset")
def capabilities_visual_asset(req: VisualAssetRequest):
    import html as _html

    nodes = [str(n)[:32] for n in (req.nodes or ["المدخلات", "الذكاء المركزي", "الأدوات والبحث", "النتيجة"])[:6]]
    title_esc = _html.escape(req.title[:60])
    step_w = 175
    width = max(760, 80 + len(nodes) * step_w)
    boxes = []
    for idx, label in enumerate(nodes):
        x = 50 + idx * step_w
        boxes.append(
            f'<rect x="{x}" y="130" width="140" height="70" rx="12" fill="#132038" stroke="#22d3ee" stroke-width="2"/>'
            f'<text x="{x + 70}" y="170" text-anchor="middle" fill="#e6eefb" font-size="14" font-weight="700" font-family="sans-serif">{_html.escape(label)}</text>'
        )
        if idx < len(nodes) - 1:
            ax1 = x + 140
            ax2 = x + step_w
            boxes.append(f'<line x1="{ax1}" y1="165" x2="{ax2}" y2="165" stroke="#38bdf8" stroke-width="2.5" stroke-dasharray="5,4"/>')
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 280" width="{width}" height="280" style="max-width:100%;height:auto;border-radius:12px;background:#070d1a;">'
        f'<text x="{width // 2}" y="58" text-anchor="middle" fill="#22d3ee" font-size="20" font-weight="800" font-family="sans-serif">{title_esc}</text>'
        + "".join(boxes)
        + "</svg>"
    )
    return {"status": "ok", "kind": req.kind, "svg_markup": svg}


@router.get("/catalog")
def capabilities_catalog():
    return {
        "capabilities": [
            {"id": "deep_research", "command": "/research", "endpoint": "/api/capabilities/deep-research", "title_ar": "البحث العميق الحي", "title_en": "Live Deep Research"},
            {"id": "visual_asset", "command": "/diagram", "endpoint": "/api/capabilities/visual-asset", "title_ar": "توليد المخططات والصور المتجهة", "title_en": "Visual Diagrams & Posters"},
            {"id": "animation_studio", "command": "/animate", "endpoint": "/api/animation/generate", "title_ar": "استوديو الرسوم المتحركة (16 مهارة + 12 مصدر)", "title_en": "Animation Studio"},
            {"id": "storyboard", "command": "/storyboard", "endpoint": "/api/animation/storyboard", "title_ar": "القصص المصورة وتصدير Lottie", "title_en": "Storyboard & Lottie Export"},
            {"id": "github_engineer", "command": "/repo-plan", "endpoint": "/api/github/repos/{owner}/{repo}/ai-plan", "title_ar": "تطوير مستودعات GitHub والرفع والدمج", "title_en": "GitHub Repo Engineer"},
            {"id": "detection_lab", "command": "/cyber", "endpoint": "/api/capabilities/detection-rule", "title_ar": "مختبر قواعد Sigma وYARA والأمن السيبراني", "title_en": "Sigma & YARA Detection Lab"},
            {"id": "unified_memory", "command": "/memory", "endpoint": "/api/capabilities/memory-snapshot", "title_ar": "الذاكرة الموحدة ومزامنة Google Drive", "title_en": "Unified Memory & Drive Sync"},
            {"id": "code_sandbox", "command": "/run", "endpoint": "/api/capabilities/run-code", "title_ar": "بيئة تشغيل الأكواد الآمنة", "title_en": "Safe Code Sandbox"},
            {"id": "data_explorer", "command": "/data", "endpoint": "/api/capabilities/analyze-data", "title_ar": "محلل البيانات والرسوم البيانية", "title_en": "CSV/JSON Data Explorer"},
            {"id": "mini_app_builder", "command": "/build", "endpoint": "/api/capabilities/build-app", "title_ar": "مولّد صفحات الويب والتطبيقات", "title_en": "Instant Web App Builder"},
            {"id": "smart_watchers", "command": "/watch", "endpoint": "/api/capabilities/watchers", "title_ar": "مراقب إشعارات GitHub وCVE", "title_en": "Smart Watchers"},
            {"id": "doc_extractor", "command": "/extract", "endpoint": "/api/capabilities/extract-doc", "title_ar": "مستخرج النصوص والروابط من المستندات", "title_en": "Smart Document Extractor"},
        ]
    }


class RunCodeRequest(BaseModel):
    code: str = Field(min_length=1, max_length=8000)
    timeout_sec: float = Field(default=4.0, ge=1.0, le=8.0)


class AnalyzeDataRequest(BaseModel):
    raw_text: str = Field(min_length=2, max_length=50000)
    title: str = Field(default="تحليل البيانات", max_length=120)


class BuildAppRequest(BaseModel):
    prompt: str = Field(min_length=2, max_length=1000)
    template: str = Field(default="landing", max_length=24)


class WatcherRequest(BaseModel):
    kind: str = Field(default="cve_alert", max_length=24)
    target: str = Field(min_length=2, max_length=200)


class ExtractDocRequest(BaseModel):
    content: str = Field(min_length=1, max_length=60000)


@router.post("/run-code")
def capabilities_run_code(req: RunCodeRequest):
    try:
        return run_safe_python(req.code, timeout_sec=req.timeout_sec)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/analyze-data")
def capabilities_analyze_data(req: AnalyzeDataRequest):
    try:
        return analyze_dataset(req.raw_text, title=req.title)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/build-app")
def capabilities_build_app(req: BuildAppRequest):
    return build_mini_web_app(req.prompt, template=req.template)


@router.get("/watchers")
def capabilities_list_watchers(claims: dict[str, Any] | None = _OPTIONAL_CLAIMS):
    return {"watchers": list_user_watchers(_actor(claims))}


@router.post("/watchers")
def capabilities_add_watcher(req: WatcherRequest, claims: dict[str, Any] | None = _OPTIONAL_CLAIMS):
    try:
        return {"status": "ok", "watcher": add_user_watcher(_actor(claims), kind=req.kind, target=req.target)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/watchers/check")
async def capabilities_check_watchers(claims: dict[str, Any] | None = _OPTIONAL_CLAIMS):
    return {"watchers": await run_watchers_check(_actor(claims))}


@router.post("/extract-doc")
def capabilities_extract_doc(req: ExtractDocRequest):
    import re

    clean = re.sub(r"<[^>]+>", " ", req.content)
    clean = re.sub(r"\s+", " ", clean).strip()
    urls = list(dict.fromkeys(re.findall(r"https?://[^\s<>'\"]+", req.content)))[:20]
    emails = list(dict.fromkeys(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", req.content)))[:20]
    words = clean.split()
    return {
        "char_count": len(clean),
        "word_count": len(words),
        "urls": urls,
        "emails": emails,
        "preview": clean[:800],
    }


class PluginConnectRequest(BaseModel):
    plugin_id: str = Field(min_length=2, max_length=40)
    project_name: str = Field(default="", max_length=120)
    endpoint: str = Field(default="", max_length=300)
    token: str = Field(default="", max_length=300)


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    system_prompt: str = Field(default="", max_length=2000)
    icon: str = Field(default="folder", max_length=32)
    color: str = Field(default="#1E3A8A", max_length=24)
    linked_repo: str = Field(default="", max_length=200)


class ProjectChatSaveRequest(BaseModel):
    chat_id: str | None = Field(default=None, max_length=80)
    title: str = Field(default="محادثة مشروع", max_length=160)
    messages: list[dict[str, Any]] = Field(default_factory=list)


@router.get("/plugins")
def capabilities_list_plugins(request: Request, claims: dict[str, Any] | None = _OPTIONAL_CLAIMS):
    from app.services.github_workspace import get_github_status

    actor = _actor(claims)
    gdrive_connected = bool(request.cookies.get("yemen_ai_gdrive_token", "").strip())
    gh_status = get_github_status(actor)
    gh_connected = bool(gh_status.get("connected")) or bool(request.cookies.get("yemen_ai_gh_token", "").strip())
    plugins = get_plugins_hub(
        actor,
        gdrive_connected=gdrive_connected,
        github_connected=gh_connected,
    )
    return {"plugins": plugins}


@router.post("/plugins/connect")
def capabilities_connect_plugin(req: PluginConnectRequest, claims: dict[str, Any] | None = _OPTIONAL_CLAIMS):
    try:
        plugin = connect_external_plugin(
            _actor(claims),
            req.plugin_id,
            project_name=req.project_name,
            endpoint=req.endpoint,
            token=req.token,
        )
        return {"status": "ok", "plugin": plugin}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/plugins/disconnect")
def capabilities_disconnect_plugin(req: PluginConnectRequest, claims: dict[str, Any] | None = _OPTIONAL_CLAIMS):
    removed = disconnect_external_plugin(_actor(claims), req.plugin_id)
    return {"status": "ok", "removed": removed}


@router.get("/projects")
def capabilities_list_projects(claims: dict[str, Any] | None = _OPTIONAL_CLAIMS):
    return {"projects": list_projects(_actor(claims))}


@router.post("/projects")
def capabilities_create_project(req: ProjectCreateRequest, claims: dict[str, Any] | None = _OPTIONAL_CLAIMS):
    try:
        project = create_project(
            _actor(claims),
            name=req.name,
            description=req.description,
            system_prompt=req.system_prompt,
            icon=req.icon,
            color=req.color,
            linked_repo=req.linked_repo,
        )
        return {"status": "ok", "project": project}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/projects/{project_id}")
def capabilities_delete_project(project_id: str, claims: dict[str, Any] | None = _OPTIONAL_CLAIMS):
    deleted = delete_project(_actor(claims), project_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Project not found.")
    return {"status": "ok", "deleted": True}


@router.get("/projects/{project_id}/chats")
def capabilities_list_project_chats(project_id: str, claims: dict[str, Any] | None = _OPTIONAL_CLAIMS):
    return {"chats": list_project_chats(_actor(claims), project_id)}


@router.post("/projects/{project_id}/chats")
def capabilities_save_project_chat(
    project_id: str,
    req: ProjectChatSaveRequest,
    claims: dict[str, Any] | None = _OPTIONAL_CLAIMS,
):
    try:
        chat = save_project_chat(
            _actor(claims),
            project_id,
            title=req.title,
            messages=req.messages,
            chat_id=req.chat_id,
        )
        return {"status": "ok", "chat": chat}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/projects/{project_id}/chats/{chat_id}")
def capabilities_delete_project_chat(
    project_id: str,
    chat_id: str,
    claims: dict[str, Any] | None = _OPTIONAL_CLAIMS,
):
    deleted = delete_project_chat(_actor(claims), project_id, chat_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Project chat not found.")
    return {"status": "ok", "deleted": True}


class LiveToolRunRequest(BaseModel):
    tool_id: str = Field(min_length=2, max_length=64)
    target: str = Field(default="", max_length=500)
    content: str = Field(default="", max_length=40000)
    authorized: bool = False


@router.get("/tools/catalog")
def capabilities_live_tools_catalog():
    return {"tools": get_live_tools_catalog()}


@router.post("/tools/run")
async def capabilities_run_live_tool(req: LiveToolRunRequest):
    try:
        return await execute_live_tool(
            req.tool_id,
            target=req.target,
            content=req.content,
            authorized=req.authorized,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Tool execution failed: {exc}") from exc


def get_truthful_capability_registry() -> list[dict[str, Any]]:
    """Return only truthful capability statuses: no unwired library may report available=True."""
    from backend.services.provider_manager import is_ollama_available

    ollama_on = is_ollama_available()
    return [
        {
            "id": "provider_manager",
            "name_ar": "إدارة المزودين والتوجيه الذكي",
            "available": True,
            "has_api_route": True,
            "runtime_tested": True,
            "route": "/api/providers/capabilities",
        },
        {
            "id": "working_memory_checkpoints",
            "name_ar": "نقاط الحفظ واستئناف المهام",
            "available": True,
            "has_api_route": True,
            "runtime_tested": True,
            "route": "/api/agent/checkpoints",
        },
        {
            "id": "human_approval_gate",
            "name_ar": "بوابة الموافقة البشرية",
            "available": True,
            "has_api_route": True,
            "runtime_tested": True,
            "route": "/api/agent/approvals",
        },
        {
            "id": "data_explorer",
            "name_ar": "تحليل البيانات والجداول (pandas/Plotly)",
            "available": True,
            "has_api_route": True,
            "runtime_tested": True,
            "route": "/api/capabilities/tools/catalog",
        },
        {
            "id": "ollama_local_llm",
            "name_ar": "نموذج Ollama المحلي",
            "available": ollama_on,
            "has_api_route": ollama_on,
            "runtime_tested": ollama_on,
            "reason": "" if ollama_on else "القدرة غير متاحة حالياً: OLLAMA_BASE_URL غير مضبوط في بيئة التشغيل.",
        },
        {
            "id": "matplotlib_direct",
            "name_ar": "Matplotlib المباشر",
            "available": False,
            "has_api_route": False,
            "runtime_tested": False,
            "reason": "القدرة غير متاحة حالياً: مكتبة داخلية بدون مسار تشغيل عام مربوط بالواجهة.",
        },
        {
            "id": "duckdb_direct",
            "name_ar": "DuckDB SQL المباشر",
            "available": False,
            "has_api_route": False,
            "runtime_tested": False,
            "reason": "القدرة غير متاحة حالياً: مكتبة داخلية بدون مسار تشغيل عام مربوط بالواجهة.",
        },
        {
            "id": "polars_direct",
            "name_ar": "Polars المباشر",
            "available": False,
            "has_api_route": False,
            "runtime_tested": False,
            "reason": "القدرة غير متاحة حالياً: مكتبة داخلية بدون مسار تشغيل عام مربوط بالواجهة.",
        },
        {
            "id": "sklearn_direct",
            "name_ar": "scikit-learn تدريب النماذج",
            "available": False,
            "has_api_route": False,
            "runtime_tested": False,
            "reason": "القدرة غير متاحة حالياً: مكتبة داخلية بدون مسار تشغيل عام مربوط بالواجهة.",
        },
        {
            "id": "geopandas_direct",
            "name_ar": "GeoPandas GIS",
            "available": False,
            "has_api_route": False,
            "runtime_tested": False,
            "reason": "القدرة غير متاحة حالياً: مكتبة داخلية بدون مسار تشغيل عام مربوط بالواجهة.",
        },
    ]


@router.get("/registry")
def capabilities_truthful_registry():
    items = get_truthful_capability_registry()
    return {
        "capabilities": items,
        "available_count": sum(1 for x in items if x["available"]),
        "unavailable_count": sum(1 for x in items if not x["available"]),
    }



