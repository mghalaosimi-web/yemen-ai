from __future__ import annotations

import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.api.routes import get_claims, get_optional_claims
from app.core.config import ENVIRONMENT
from app.data.database import (
    add_activity,
    create_cyber_incident,
    get_cyber_execution_report,
    has_successful_cyber_scenario,
    list_cyber_execution_reports,
    list_cyber_incidents,
    add_cyber_knowledge,
    add_cyber_lab,
    add_cyber_module,
    add_cyber_note,
    conversation_history,
    delete_cyber_knowledge,
    delete_cyber_note,
    get_cyber_subscription,
    grant_cyber_subscription,
    list_cyber_knowledge,
    list_cyber_academy_attempts,
    list_cyber_labs_for_user,
    list_cyber_modules_for_user,
    list_cyber_notes,
    list_cyber_subscriptions,
    revoke_cyber_subscription,
    save_message,
    save_cyber_academy_attempt,
    save_cyber_execution_report,
    search_cyber_private_context,
    set_cyber_user_lab_progress,
    set_cyber_user_module_progress,
    update_cyber_incident,
)
from app.services.ai_service import ai_service
from app.services.cyber_agents import list_cyber_agents, route_cyber_agent
from app.services.cyber_autonomous_core import (
    cancel_mission,
    classify_and_route_task,
    create_mission,
    get_operational_metrics,
    list_memory,
    list_missions,
    list_skills,
    record_memory,
    record_skill_evaluation,
)
from app.services.cyber_forensics import analyze_forensic_artifact
from app.services.cyber_threat_intel import search_threat_intel
from app.services.cyber_tools import (
    analyze_python_sast_snippet,
    analyze_security_logs,
    audit_http_headers,
    audit_iac_manifest,
    audit_requirements_manifest,
    evaluate_password_security,
    fetch_live_cve_and_attack_context,
    inspect_jwt_token,
)
from backend.ai.factory import get_mode_provider
from app.services.cyber_execution_policy import AuthorizationGrant, ExecutionRequest, evaluate_execution_policy
from app.services.cyber_executor_client import CyberExecutorUnavailable, get_worker_status, run_isolated_lab_scenario, run_offline_scenario
from app.services.cyber_scenarios import get_scenario, list_scenarios
from app.services.cyber_academy import grade_assessment, list_path_catalog
from cyber_executor.evidence import verify_evidence_bundle

router = APIRouter(prefix='/api/cyber', tags=['cybersecurity'])

OWNER_ADMIN_EMAIL = (os.getenv('YEMEN_AI_ADMIN_EMAIL') or 'm.gh.alaosimi@gmail.com').strip().lower()


def _is_owner_claims(claims: dict) -> bool:
    if claims.get('role') != 'admin':
        return False
    if ENVIRONMENT == 'production':
        return (
            claims.get('auth_provider') == 'google'
            and str(claims.get('email') or '').strip().lower() == OWNER_ADMIN_EMAIL
        )
    return True


def require_owner(claims=Depends(get_claims)):
    if not _is_owner_claims(claims):
        raise HTTPException(403, 'هذه الصلاحية مخصصة لمالك المنصة فقط.')
    return claims


def require_cyber_access(claims=Depends(get_claims)):
    if _is_owner_claims(claims):
        return claims
    sub = get_cyber_subscription(str(claims.get('sub') or ''))
    if not sub:
        raise HTTPException(403, 'تخصص الأمن السيبراني يتطلب اشتراكاً خاصاً مفعّلاً. تواصل مع الإدارة لتفعيل اشتراكك.')
    return claims


class CyberModuleCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    category: str = Field(default='Foundations', min_length=2, max_length=80)
    description: str = Field(default='', max_length=1000)
    content: str = Field(default='', max_length=30000)


class CyberModuleUpdate(BaseModel):
    status: str | None = Field(default=None, pattern='^(pending|in_progress|completed)$')
    progress: int | None = Field(default=None, ge=0, le=100)


class CyberLabCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    category: str = Field(default='Web', min_length=2, max_length=60)
    difficulty: str = Field(default='beginner', pattern='^(beginner|intermediate|advanced)$')
    objective: str = Field(min_length=4, max_length=2000)
    target_hint: str = Field(default='', max_length=1000)


class CyberLabUpdate(BaseModel):
    status: str | None = Field(default=None, pattern='^(todo|in_progress|solved)$')
    writeup: str | None = Field(default=None, max_length=30000)


class CyberNoteCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    tag: str = Field(default='General', min_length=2, max_length=60)
    content: str = Field(min_length=2, max_length=30000)


class CyberKnowledgeCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    content: str = Field(min_length=5, max_length=50000)
    source_type: str = Field(default='note', pattern='^(note|file|course)$')


class CyberChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    session_id: str = Field(default='cyber-mentor', min_length=1, max_length=100)
    ai_mode: str = Field(default='fast', pattern='^(fast|deep|agent|legacy)$')
    agent_role: str = Field(
        default='auto',
        pattern='^(auto|soc_analyst|appsec_sast|forensics_ir|threat_intel|lab_mentor|network_security|cloud_security|incident_response)$',
    )
    use_live_sources: bool = True


class AutonomousRouteRequest(BaseModel):
    query: str = Field(min_length=2, max_length=4000)


class SkillEvalRequest(BaseModel):
    passed: bool
    evidence_ref: str = Field(default='', max_length=200)


class MemoryCreateRequest(BaseModel):
    layer: str = Field(pattern='^(knowledge|skills|experience|execution|failure|strategy)$')
    title: str = Field(min_length=2, max_length=200)
    content: str = Field(min_length=2, max_length=8000)
    skill_id: str = Field(default='', max_length=80)
    source: str = Field(default='analyst', max_length=200)


class MissionCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    objective: str = Field(min_length=5, max_length=4000)
    mode: str = Field(default='autonomous_mission', pattern='^(independent_intelligence|autonomous_learning|autonomous_mission)$')


class CyberSubscriptionGrant(BaseModel):
    username: str = Field(min_length=2, max_length=120)
    plan: str = Field(default='pro', pattern='^(pro|academy|enterprise)$')
    expires_at: str = Field(default='', max_length=64)
    notes: str = Field(default='', max_length=500)


class HeadersAuditRequest(BaseModel):
    url: str = Field(default='', max_length=500)
    raw_headers: str = Field(default='', max_length=12000)


class LogsAnalyzeRequest(BaseModel):
    log_text: str = Field(min_length=5, max_length=80000)


class JwtInspectRequest(BaseModel):
    token: str = Field(min_length=10, max_length=8000)


class PasswordCheckRequest(BaseModel):
    password: str = Field(min_length=1, max_length=500)


class SastScanRequest(BaseModel):
    source: str = Field(min_length=1, max_length=60000)
    filename: str = Field(default='snippet.py', min_length=1, max_length=120)


class DependencyAuditRequest(BaseModel):
    requirements_text: str = Field(min_length=1, max_length=40000)


class ForensicsAnalyzeRequest(BaseModel):
    content: str = Field(min_length=1, max_length=100000)
    filename: str = Field(default='artifact.log', min_length=1, max_length=120)
    case_label: str = Field(default='IR-TRIAGE', min_length=1, max_length=80)


class IacAuditRequest(BaseModel):
    content: str = Field(min_length=1, max_length=60000)
    filename: str = Field(default='Dockerfile', min_length=1, max_length=120)


class CyberIncidentCreate(BaseModel):
    incident_id: str = Field(default='', max_length=64)
    title: str = Field(min_length=3, max_length=200)
    severity: str = Field(default='medium', pattern='^(low|medium|high|critical)$')
    source_ip: str = Field(default='', max_length=64)
    mitre_techniques: list[str] = Field(default_factory=list, max_length=20)
    evidence: dict = Field(default_factory=dict)
    analyst_notes: str = Field(default='', max_length=4000)


class CyberIncidentUpdate(BaseModel):
    status: str | None = Field(default=None, pattern='^(open_for_review|investigating|contained|false_positive|resolved)$')
    analyst_notes: str | None = Field(default=None, max_length=4000)


@router.get('/access-status')
def cyber_access_status(claims=Depends(get_optional_claims)):
    is_owner = bool(claims and _is_owner_claims(claims))
    sub = None
    if claims and not is_owner:
        sub = get_cyber_subscription(str(claims.get('sub') or ''))
    has_access = is_owner or bool(sub)
    return {
        'has_access': has_access,
        'plan': 'owner' if is_owner else (sub.get('plan') if sub else 'locked'),
        'plan_name_ar': 'خطة المختبر — الأمن السيبراني',
        'price_usd': 9.65,
        'portal_url': '/cybersecurity',
        'contact_email': OWNER_ADMIN_EMAIL,
    }


@router.get('/overview')
def cyber_overview(claims=Depends(require_cyber_access)):
    username = str(claims.get('sub') or '')
    is_owner = _is_owner_claims(claims)
    sub = None if is_owner else get_cyber_subscription(username)

    modules = list_cyber_modules_for_user(username)
    labs = list_cyber_labs_for_user(username)
    notes = list_cyber_notes(owner_username='' if is_owner else username)
    knowledge = list_cyber_knowledge(owner_username='' if is_owner else username)

    mod_total = len(modules)
    mod_completed = sum(1 for m in modules if m['status'] == 'completed')
    avg_progress = round(sum(int(m.get('progress') or 0) for m in modules) / mod_total) if mod_total else 0
    lab_total = len(labs)
    lab_solved = sum(1 for l in labs if l['status'] == 'solved')

    return {
        'owner': claims.get('email') or username,
        'is_owner': is_owner,
        'subscription': {'plan': 'owner', 'status': 'active'} if is_owner else sub,
        'stats': {
            'modules_total': mod_total,
            'modules_completed': mod_completed,
            'overall_progress': avg_progress,
            'labs_total': lab_total,
            'labs_solved': lab_solved,
            'notes_count': len(notes),
            'knowledge_count': len(knowledge),
        },
        'modules': modules,
        'labs': labs,
        'notes': notes,
        'knowledge': knowledge,
    }


@router.get('/subscriptions')
def get_subscriptions(claims=Depends(require_owner)):
    return {'subscriptions': list_cyber_subscriptions()}


@router.post('/subscriptions')
def create_or_update_subscription(payload: CyberSubscriptionGrant, claims=Depends(require_owner)):
    sub = grant_cyber_subscription(
        username=payload.username.strip(),
        plan=payload.plan,
        granted_by=str(claims.get('email') or claims.get('sub') or 'owner'),
        expires_at=payload.expires_at.strip(),
        notes=payload.notes.strip(),
    )
    add_activity(claims['role'], 'cyber_subscription_granted', f"{payload.username.strip()}:{payload.plan}")
    return {'status': 'active', 'subscription': sub}


@router.delete('/subscriptions/{username}')
def suspend_subscription(username: str, claims=Depends(require_owner)):
    if not revoke_cyber_subscription(username):
        raise HTTPException(404, 'الاشتراك غير موجود.')
    add_activity(claims['role'], 'cyber_subscription_revoked', username)
    return {'status': 'suspended', 'username': username}


@router.post('/modules')
def create_cyber_module(payload: CyberModuleCreate, claims=Depends(require_owner)):
    slug_base = re.sub(r'[^a-z0-9]+', '-', payload.title.lower()).strip('-') or 'module'
    slug = f'{slug_base}-{os.urandom(3).hex()}'
    mid = add_cyber_module(
        slug=slug,
        title=payload.title.strip(),
        category=payload.category.strip(),
        description=payload.description.strip(),
        content=payload.content.strip(),
    )
    add_activity(claims['role'], 'cyber_module_created', payload.title.strip())
    return {'id': mid, 'slug': slug, 'status': 'created'}


@router.patch('/modules/{module_id}')
def patch_cyber_module(module_id: int, payload: CyberModuleUpdate, claims=Depends(require_cyber_access)):
    username = str(claims.get('sub') or '')
    ok = set_cyber_user_module_progress(username, module_id, status=payload.status, progress=payload.progress)
    if not ok:
        raise HTTPException(404, 'الوحدة التعليمية غير موجودة.')
    add_activity(claims['role'], 'cyber_module_updated', f'{username}:id={module_id}')
    return {'id': module_id, 'status': 'updated'}


@router.post('/labs')
def create_cyber_lab(payload: CyberLabCreate, claims=Depends(require_owner)):
    lid = add_cyber_lab(
        title=payload.title.strip(),
        category=payload.category.strip(),
        difficulty=payload.difficulty,
        objective=payload.objective.strip(),
        target_hint=payload.target_hint.strip(),
    )
    add_activity(claims['role'], 'cyber_lab_created', payload.title.strip())
    return {'id': lid, 'status': 'created'}


@router.patch('/labs/{lab_id}')
def patch_cyber_lab(lab_id: int, payload: CyberLabUpdate, claims=Depends(require_cyber_access)):
    username = str(claims.get('sub') or '')
    ok = set_cyber_user_lab_progress(username, lab_id, status=payload.status, writeup=payload.writeup)
    if not ok:
        raise HTTPException(404, 'المختبر غير موجود.')
    add_activity(claims['role'], 'cyber_lab_updated', f'{username}:id={lab_id}')
    return {'id': lab_id, 'status': 'updated'}


@router.post('/notes')
def create_cyber_note(payload: CyberNoteCreate, claims=Depends(require_cyber_access)):
    username = str(claims.get('sub') or '')
    nid = add_cyber_note(payload.title.strip(), payload.tag.strip(), payload.content.strip(), owner_username=username)
    add_activity(claims['role'], 'cyber_note_created', payload.title.strip())
    return {'id': nid, 'status': 'created'}


@router.delete('/notes/{note_id}')
def remove_cyber_note(note_id: int, claims=Depends(require_cyber_access)):
    username = '' if _is_owner_claims(claims) else str(claims.get('sub') or '')
    if not delete_cyber_note(note_id, owner_username=username):
        raise HTTPException(404, 'الملاحظة غير موجودة.')
    return {'id': note_id, 'status': 'deleted'}


@router.post('/knowledge')
def create_cyber_knowledge(payload: CyberKnowledgeCreate, claims=Depends(require_cyber_access)):
    username = str(claims.get('sub') or '')
    kid = add_cyber_knowledge(payload.title.strip(), payload.content.strip(), source_type=payload.source_type, owner_username=username)
    add_activity(claims['role'], 'cyber_knowledge_added', payload.title.strip())
    return {'id': kid, 'status': 'indexed'}


@router.post('/knowledge/upload')
async def upload_cyber_knowledge(
    file: UploadFile = File(...),
    title: str = Form(default=''),
    claims=Depends(require_cyber_access),
):
    raw = await file.read()
    if not raw:
        raise HTTPException(400, 'الملف فارغ.')
    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(400, 'حجم الملف يتجاوز الحد المسموح (5 ميجابايت).')
    filename = (file.filename or 'cyber-file.txt').strip()
    ext = os.path.splitext(filename)[1].lower()
    text = ''
    if ext == '.pdf':
        try:
            import io
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(raw))
            text = '\n'.join((page.extract_text() or '') for page in reader.pages).strip()
        except Exception:
            text = ''
    else:
        text = raw.decode('utf-8', errors='replace').strip()

    if len(text) < 5:
        raise HTTPException(400, 'تعذر استخراج نص صالح من الملف المرفوع.')
    doc_title = title.strip() or filename
    username = str(claims.get('sub') or '')
    kid = add_cyber_knowledge(doc_title, text[:50000], source_type='file', filename=filename, owner_username=username)
    add_activity(claims['role'], 'cyber_knowledge_uploaded', filename)
    return {'id': kid, 'title': doc_title, 'filename': filename, 'chars': len(text), 'status': 'indexed'}


@router.delete('/knowledge/{item_id}')
def remove_cyber_knowledge(item_id: int, claims=Depends(require_cyber_access)):
    username = '' if _is_owner_claims(claims) else str(claims.get('sub') or '')
    if not delete_cyber_knowledge(item_id, owner_username=username):
        raise HTTPException(404, 'العنصر المعرفي غير موجود.')
    return {'id': item_id, 'status': 'deleted'}


# ---------------------------------------------------------------------------
# Real Defensive & Analysis Operations Workbench
# ---------------------------------------------------------------------------

@router.post('/tools/headers')
def run_headers_audit(payload: HeadersAuditRequest, claims=Depends(require_cyber_access)):
    try:
        res = audit_http_headers(url=payload.url, raw_headers=payload.raw_headers)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(502, f'تعذر فحص الرابط: {exc}')
    add_activity(claims['role'], 'cyber_tool_headers', res.get('target', ''))
    return res


@router.post('/tools/logs')
def run_logs_analysis(payload: LogsAnalyzeRequest, claims=Depends(require_cyber_access)):
    try:
        res = analyze_security_logs(payload.log_text)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    add_activity(claims['role'], 'cyber_tool_logs', f"alerts={res.get('total_alerts', 0)}")
    return res


@router.post('/tools/jwt')
def run_jwt_inspection(payload: JwtInspectRequest, claims=Depends(require_cyber_access)):
    try:
        res = inspect_jwt_token(payload.token)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    add_activity(claims['role'], 'cyber_tool_jwt', 'inspected')
    return res


@router.post('/tools/password')
def run_password_evaluation(payload: PasswordCheckRequest, claims=Depends(require_cyber_access)):
    try:
        res = evaluate_password_security(payload.password)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return res


@router.post('/tools/sast')
def run_sast_snippet(payload: SastScanRequest, claims=Depends(require_cyber_access)):
    try:
        res = analyze_python_sast_snippet(payload.source, filename=payload.filename)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    add_activity(claims['role'], 'cyber_tool_sast', f"findings={res.get('findings_count', 0)}")
    return res


@router.post('/tools/dependencies')
def run_dependency_audit(payload: DependencyAuditRequest, claims=Depends(require_cyber_access)):
    try:
        res = audit_requirements_manifest(payload.requirements_text)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    add_activity(claims['role'], 'cyber_tool_dependencies', f"packages={res.get('total_packages', 0)}")
    return res


@router.post('/tools/forensics')
def run_forensics_analysis(payload: ForensicsAnalyzeRequest, claims=Depends(require_cyber_access)):
    actor_id = str(claims.get('sub') or 'analyst')
    try:
        res = analyze_forensic_artifact(
            payload.content,
            filename=payload.filename,
            case_label=payload.case_label,
            actor_id=actor_id,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    add_activity(claims['role'], 'cyber_tool_forensics', f"iocs={res.get('ioc_total', 0)}")
    return res


@router.post('/tools/iac')
def run_iac_audit(payload: IacAuditRequest, claims=Depends(require_cyber_access)):
    try:
        res = audit_iac_manifest(payload.content, filename=payload.filename)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    add_activity(claims['role'], 'cyber_tool_iac', f"findings={res.get('findings_count', 0)}")
    return res


@router.get('/execution/worker-status')
def cyber_execution_worker_status(claims=Depends(require_cyber_access)):
    return get_worker_status()


@router.get('/threat-intel/lookup')
def cyber_threat_intel_lookup(q: str = '', claims=Depends(require_cyber_access)):
    try:
        res = search_threat_intel(q)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    add_activity(claims['role'], 'cyber_threat_intel', q[:80])
    return res


@router.get('/incidents')
def get_cyber_incidents(claims=Depends(require_cyber_access)):
    actor_id = str(claims.get('sub') or '')
    return {'incidents': list_cyber_incidents(actor_id)}


@router.post('/incidents')
def create_or_log_cyber_incident(payload: CyberIncidentCreate, claims=Depends(require_cyber_access)):
    actor_id = str(claims.get('sub') or '')
    now_iso = datetime.now(timezone.utc).isoformat()
    incident_id = payload.incident_id.strip() or f'INC-{uuid.uuid4().hex[:12].upper()}'
    try:
        incident = create_cyber_incident(
            incident_id=incident_id,
            actor_id=actor_id,
            title=payload.title.strip(),
            severity=payload.severity,
            source_ip=payload.source_ip.strip(),
            mitre_techniques=payload.mitre_techniques,
            evidence=payload.evidence,
            analyst_notes=payload.analyst_notes.strip(),
            now_iso=now_iso,
        )
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    add_activity(claims['role'], 'cyber_incident_created', incident_id)
    return {'incident': incident}


@router.patch('/incidents/{incident_id}')
def patch_cyber_incident(incident_id: str, payload: CyberIncidentUpdate, claims=Depends(require_cyber_access)):
    actor_id = str(claims.get('sub') or '')
    now_iso = datetime.now(timezone.utc).isoformat()
    updated = update_cyber_incident(
        actor_id=actor_id,
        incident_id=incident_id.strip(),
        status=payload.status,
        analyst_notes=payload.analyst_notes.strip() if payload.analyst_notes is not None else None,
        now_iso=now_iso,
    )
    if not updated:
        raise HTTPException(404, 'الحادثة الأمنية غير موجودة.')
    add_activity(claims['role'], 'cyber_incident_updated', incident_id)
    return {'incident': updated}


@router.get('/agents')
def get_cyber_agents(claims=Depends(require_cyber_access)):
    return {'agents': list_cyber_agents()}


@router.get('/autonomous/skills')
def get_autonomous_skills(claims=Depends(require_cyber_access)):
    return {'skills': list_skills()}


@router.post('/autonomous/route')
def route_autonomous_task(payload: AutonomousRouteRequest, claims=Depends(require_cyber_access)):
    actor_id = str(claims.get('sub') or '')
    try:
        return classify_and_route_task(payload.query, actor_id=actor_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post('/autonomous/skills/{skill_id}/evaluate')
def evaluate_autonomous_skill(skill_id: str, payload: SkillEvalRequest, claims=Depends(require_cyber_access)):
    actor_id = str(claims.get('sub') or '')
    try:
        updated = record_skill_evaluation(
            skill_id.strip(),
            passed=payload.passed,
            evidence_ref=payload.evidence_ref.strip(),
            actor_id=actor_id,
        )
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {'skill': updated}


@router.get('/autonomous/memory')
def get_autonomous_memory(layer: str = '', claims=Depends(require_cyber_access)):
    actor_id = str(claims.get('sub') or '')
    return {'memory': list_memory(actor_id, layer=layer.strip())}


@router.post('/autonomous/memory')
def add_autonomous_memory(payload: MemoryCreateRequest, claims=Depends(require_cyber_access)):
    actor_id = str(claims.get('sub') or '')
    item = record_memory(
        actor_id=actor_id,
        layer=payload.layer,
        skill_id=payload.skill_id.strip(),
        title=payload.title.strip(),
        content=payload.content.strip(),
        source=payload.source.strip(),
        verification_status='verified',
    )
    return {'memory': item}


@router.get('/missions')
def get_cyber_missions(claims=Depends(require_cyber_access)):
    actor_id = str(claims.get('sub') or '')
    return {'missions': list_missions(actor_id)}


@router.post('/missions')
def create_cyber_mission(payload: MissionCreateRequest, claims=Depends(require_cyber_access)):
    actor_id = str(claims.get('sub') or '')
    mission = create_mission(
        actor_id=actor_id,
        title=payload.title.strip(),
        objective=payload.objective.strip(),
        mode=payload.mode,
    )
    add_activity(claims['role'], 'cyber_mission_created', mission['mission_id'])
    return {'mission': mission}


@router.post('/missions/{mission_id}/cancel')
def cancel_cyber_mission(mission_id: str, claims=Depends(require_cyber_access)):
    actor_id = str(claims.get('sub') or '')
    mission = cancel_mission(actor_id, mission_id.strip())
    if not mission:
        raise HTTPException(404, 'المهمة غير موجودة.')
    add_activity(claims['role'], 'cyber_mission_cancelled', mission_id)
    return {'mission': mission}


@router.get('/metrics')
def cyber_operational_metrics(claims=Depends(require_cyber_access)):
    actor_id = str(claims.get('sub') or '')
    return get_operational_metrics(actor_id)


# ---------------------------------------------------------------------------
# Cyber AI Mentor (Private RAG + Real NVD CVE / MITRE ATT&CK / OWASP Sources)
# ---------------------------------------------------------------------------

@router.get('/chat/history')
def cyber_chat_history(session_id: str = 'cyber-mentor', claims=Depends(require_cyber_access)):
    scoped_sid = f"cyber:{claims['sub']}:{session_id}"
    return {'session_id': session_id, 'messages': conversation_history(scoped_sid, limit=30)}


@router.post('/chat')
def cyber_mentor_chat(payload: CyberChatRequest, claims=Depends(require_cyber_access)):
    user_msg = payload.message.strip()
    username = str(claims.get('sub') or '')
    scoped_sid = f"cyber:{username}:{payload.session_id}"

    private_hits = search_cyber_private_context(
        user_msg,
        limit=4,
        owner_username='' if _is_owner_claims(claims) else username,
    )
    live_hits = fetch_live_cve_and_attack_context(user_msg) if payload.use_live_sources else []

    context_parts = [f"### {item['title']}\n{item['text'][:1100]}" for item in private_hits]
    for item in live_hits:
        context_parts.append(f"### [Official Source] {item['title']}\n{item['text'][:1100]}\nRef: {item.get('url', '')}")
    context_block = '\n\n'.join(context_parts)

    history = conversation_history(scoped_sid, limit=8)
    history_lines = '\n'.join(
        f"{'User' if m['role'] == 'user' else 'Mentor'}: {m['content'][:500]}"
        for m in history
    )

    active_agent = route_cyber_agent(user_msg, payload.agent_role)

    system_prompt = (
        f'You are {active_agent.name} ({active_agent.name_ar}) in Yemen AI Academy, '
        'training future cybersecurity specialists through real-world defensive and authorized ethical concepts. '
        f'Specialist directive: {active_agent.system_directive} '
        'Structure your teaching clearly when explaining attacks or vulnerabilities: '
        '1) آلية الهجوم الحقيقية (How the attack works conceptually), '
        '2) مؤشرات الكشف والتحليل (Blue Team / SIEM / Log indicators & MITRE ATT&CK), '
        '3) التطبيق العملي والإصلاح البرمجي (Hands-on lab command or secure code fix). '
        'Never assist with unauthorized attacks on real external targets; keep everything educational, defensive, and lab-scoped. '
        'Respond in clear Arabic with accurate English technical terms and cite any supplied NVD/CISA KEV/OWASP/MITRE or private sources.'
    )

    prompt = (
        f"Recent Cyber Mentor conversation:\n{history_lines or 'New private session.'}\n\n"
        f"Grounded Cybersecurity Sources (Private Library + NVD/CISA KEV/MITRE/OWASP):\n{context_block or 'No matching excerpts.'}\n\n"
        f"Trainee question:\n{user_msg}"
    )

    provider_client = (
        get_mode_provider(payload.ai_mode)
        if payload.ai_mode in {'fast', 'deep', 'agent'}
        else ai_service.intelligence.provider
    )

    answer = ''
    provider_used = 'Yemen AI Cyber Mentor'
    try:
        answer = provider_client.generate(prompt, system=system_prompt) or ''
    except Exception:
        answer = ''

    all_sources = private_hits + live_hits
    if not answer.strip():
        if all_sources:
            summary_lines = '\n\n'.join(f"**{h['title']}**\n{h['text'][:350]}" for h in all_sources[:3])
            answer = (
                f'[{active_agent.name_ar}] إليك الشرح المستند إلى المصادر الأمنية المعتمدة ومكتبتك الخاصة:\n\n'
                + summary_lines
            )
            provider_used = 'Cyber Knowledge & Framework Grounding'
        else:
            answer = (
                f'[{active_agent.name_ar}] مرشد الأمن السيبراني جاهز، لكن مزود الذكاء الاصطناعي السحابي غير مهيأ حالياً. '
                'يمكنك استخدام أدوات الفحص الحقيقية (SAST، تحليل السجلات، التحليل الجنائي، فحص الترويسات، تحليل JWT) أو البحث برقم CVE مثل CVE-2024-3094.'
            )
            provider_used = 'Local Fallback'

    save_message(scoped_sid, 'user', user_msg)
    save_message(scoped_sid, 'assistant', answer)
    add_activity(claims['role'], 'cyber_mentor_chat', f'agent={active_agent.agent_id};mode={payload.ai_mode};chars={len(user_msg)}')

    return {
        'reply': answer,
        'provider': provider_used,
        'ai_mode': payload.ai_mode,
        'agent': {
            'agent_id': active_agent.agent_id,
            'name': active_agent.name,
            'name_ar': active_agent.name_ar,
            'recommended_tools': list(active_agent.recommended_tools),
        },
        'session_id': payload.session_id,
        'sources': [{'title': h['title'], 'kind': h['kind'], 'url': h.get('url', '')} for h in all_sources],
    }


# ---------------------------------------------------------------------------
# Scenario-based offline and isolated-lab execution
# ---------------------------------------------------------------------------

class CyberExecutionRun(BaseModel):
    scenario_id: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9_]+$")
    confirm: bool = False


class CyberAssessmentSubmission(BaseModel):
    path_id: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9_]+$")
    module_id: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9_]+$")
    answers: dict[str, int] = Field(min_length=1, max_length=20)


@router.get('/academy/paths')
def cyber_academy_paths(claims=Depends(require_cyber_access)):
    """Return reviewed learning paths without exposing assessment answer keys."""
    return {'paths': list_path_catalog()}


@router.get('/academy/progress')
def cyber_academy_progress(claims=Depends(require_cyber_access)):
    actor_id = str(claims.get('sub') or '')
    attempts = list_cyber_academy_attempts(actor_id)
    passed = sum(1 for attempt in attempts if attempt['passed'])
    average = round(sum(attempt['score_percent'] for attempt in attempts) / len(attempts)) if attempts else 0
    completed_modules = sorted({
        f"{attempt['path_id']}:{attempt['module_id']}"
        for attempt in attempts
        if attempt['passed']
    })
    return {
        'attempts': attempts,
        'total_attempts': len(attempts),
        'passed_attempts': passed,
        'average_score_percent': average,
        'completed_modules': completed_modules,
    }


@router.post('/academy/assessments/grade')
def cyber_academy_grade(payload: CyberAssessmentSubmission, claims=Depends(require_cyber_access)):
    try:
        result = grade_assessment(payload.path_id, payload.module_id, payload.answers)
    except KeyError as exc:
        raise HTTPException(404, 'المسار أو الوحدة التعليمية غير موجودة.') from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    actor_id = str(claims.get('sub') or '')
    quiz_passed = bool(result['passed'])
    missing_practical = [
        scenario_id
        for scenario_id in result['practical_scenarios']
        if not has_successful_cyber_scenario(actor_id, scenario_id)
    ]
    result['quiz_passed'] = quiz_passed
    result['practical_completed'] = not missing_practical
    result['practical_missing'] = missing_practical
    result['passed'] = quiz_passed and not missing_practical
    result['module_completion_note'] = (
        'Quiz and all required practical scenarios passed.'
        if result['passed']
        else 'Quiz score is recorded; run every required practical scenario before the module is marked complete.'
    )
    save_cyber_academy_attempt(
        attempt_id=result['attempt_id'],
        actor_id=actor_id,
        path_id=payload.path_id,
        module_id=payload.module_id,
        score_percent=result['score_percent'],
        passed=result['passed'],
        answers={'responses': payload.answers, 'practical_missing': missing_practical},
        feedback=result['feedback'],
        created_at=result['graded_at'],
    )
    add_activity(
        'cyber-academy',
        'assessment_completed',
        f"actor={actor_id[:120]};attempt={result['attempt_id']};path={payload.path_id};module={payload.module_id};score={result['score_percent']};passed={result['passed']}",
    )
    return result


@router.get('/execution/scenarios')
def cyber_execution_scenarios(claims=Depends(require_cyber_access)):
    """List reviewed case definitions; this endpoint does not execute commands."""
    return {'scenarios': list_scenarios()}


@router.get('/execution/reports')
def cyber_execution_report_list(claims=Depends(require_cyber_access)):
    actor_id = str(claims.get('sub') or '')
    return {'reports': list_cyber_execution_reports(actor_id)}


@router.get('/execution/reports/{job_id}')
def cyber_execution_report_detail(job_id: str, claims=Depends(require_cyber_access)):
    if not re.fullmatch(r'[a-f0-9]{32}', job_id):
        raise HTTPException(404, 'تقرير التنفيذ غير موجود.')
    actor_id = str(claims.get('sub') or '')
    report = get_cyber_execution_report(actor_id, job_id)
    if report is None:
        raise HTTPException(404, 'تقرير التنفيذ غير موجود.')
    report['integrity_verified'] = verify_evidence_bundle(
        report.get('evidence_report') or {},
        report.get('commands') or [],
    )
    return report


@router.post('/execution/run')
def run_cyber_execution_scenario(payload: CyberExecutionRun, claims=Depends(require_cyber_access)):
    if not payload.confirm:
        raise HTTPException(400, 'أكد تشغيل السيناريو بعد مراجعة الأوامر ونطاق التنفيذ.')

    scenario = get_scenario(payload.scenario_id)
    if scenario is None:
        raise HTTPException(404, 'السيناريو غير متاح للتنفيذ.')

    actor_id = str(claims.get('sub') or '')
    job_id = uuid.uuid4().hex
    now = datetime.now(timezone.utc)

    if scenario.execution_mode == 'offline_worker':
        decision = evaluate_execution_policy(
            ExecutionRequest(
                actor_id=actor_id,
                job_id=job_id,
                operation='offline_lab_scenario',
                environment='offline_worker',
                scenario_id=scenario.scenario_id,
                explicit_approval=True,
            ),
            now=now,
        )
        if not decision.allowed:
            raise HTTPException(403, decision.message)
        try:
            result = run_offline_scenario(scenario_id=scenario.scenario_id, actor_id=actor_id)
        except TimeoutError as exc:
            raise HTTPException(504, str(exc))
        except CyberExecutorUnavailable as exc:
            raise HTTPException(503, str(exc))

    elif scenario.execution_mode == 'isolated_lab':
        # This product-owned target is fixed in both policy and worker code.
        # No request field can supply a URL, host, port, payload or target.
        target_by_scenario = {
            'juice_shop_guided_sqli': 'lab:juice-shop-01',
            'juice_shop_rest_security_audit': 'lab:juice-shop-01',
            'juice_shop_guided_xss': 'lab:juice-shop-01',
            'webgoat_lab_readiness': 'lab:webgoat-01',
            'webgoat_lesson_catalog_probe': 'lab:webgoat-01',
            'webgoat_auth_lesson_probe': 'lab:webgoat-01',
        }
        target_id = target_by_scenario.get(scenario.scenario_id)
        if target_id is None:
            raise HTTPException(404, 'لا يوجد هدف مختبر معتمد لهذا السيناريو.')
        grant = AuthorizationGrant(
            target_id=target_id,
            allowed_operations=frozenset({'active_lab_scenario'}),
            starts_at=now - timedelta(seconds=1),
            expires_at=now + timedelta(minutes=3),
            grant_id=uuid.uuid4().hex,
        )
        decision = evaluate_execution_policy(
            ExecutionRequest(
                actor_id=actor_id,
                job_id=job_id,
                operation='active_lab_scenario',
                environment='isolated_lab',
                target_id=target_id,
                scenario_id=scenario.scenario_id,
                explicit_approval=True,
            ),
            now=now,
            grant=grant,
        )
        if not decision.allowed:
            raise HTTPException(403, decision.message)
        try:
            result = run_isolated_lab_scenario(
                scenario_id=scenario.scenario_id,
                actor_id=actor_id,
            )
        except TimeoutError as exc:
            raise HTTPException(504, str(exc))
        except CyberExecutorUnavailable as exc:
            raise HTTPException(503, str(exc))
    else:
        raise HTTPException(404, 'نمط تنفيذ السيناريو غير مدعوم.')

    evidence_report = result.get('evidence_report') or {}
    if (
        evidence_report.get('job_id') != result.get('job_id')
        or evidence_report.get('scenario_id') != scenario.scenario_id
        or evidence_report.get('actor_id') != actor_id
        or evidence_report.get('target_id') != result.get('target_id')
        or evidence_report.get('status') != result.get('status')
        or result.get('evidence_sha256') != evidence_report.get('evidence_sha256')
        or not verify_evidence_bundle(evidence_report, result.get('commands') or [])
    ):
        raise HTTPException(502, 'فشل التحقق من هوية تقرير الأدلة أو بصمات المخرجات.')

    result['integrity_verified'] = True
    try:
        save_cyber_execution_report(actor_id=actor_id, result=result)
    except (ValueError, KeyError) as exc:
        raise HTTPException(502, 'عامل التنفيذ لم يُرجع تقرير أدلة صالحاً؛ لم تُسجل العملية كمكتملة.') from exc

    add_activity(
        claims.get('role', 'user'),
        'cyber_execution_run',
        f"{scenario.scenario_id};job={result.get('job_id', '')};target={result.get('target_id', 'offline')}",
    )
    return {
        'scenario': scenario.public_dict(),
        'policy': {
            'allowed': decision.allowed,
            'reason_code': decision.reason_code,
            'max_wall_seconds': decision.max_wall_seconds,
            'max_memory_mb': decision.max_memory_mb,
            'max_cpu_millicores': decision.max_cpu_millicores,
            'max_storage_mb': decision.max_storage_mb,
            'grant_id': decision.grant_id,
        },
        'result': result,
    }
