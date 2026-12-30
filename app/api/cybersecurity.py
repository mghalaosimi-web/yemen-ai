from __future__ import annotations

import os
import re
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.api.routes import get_claims
from app.core.config import ENVIRONMENT
from app.data.database import (
    add_activity,
    add_cyber_knowledge,
    add_cyber_lab,
    add_cyber_module,
    add_cyber_note,
    conversation_history,
    delete_cyber_knowledge,
    delete_cyber_note,
    list_cyber_knowledge,
    list_cyber_labs,
    list_cyber_modules,
    list_cyber_notes,
    save_message,
    search_cyber_private_context,
    update_cyber_lab,
    update_cyber_module,
)
from app.services.ai_service import ai_service
from backend.ai.factory import get_mode_provider

router = APIRouter(prefix='/api/cyber', tags=['cybersecurity'])

OWNER_ADMIN_EMAIL = (os.getenv('YEMEN_AI_ADMIN_EMAIL') or 'm.gh.alaosimi@gmail.com').strip().lower()


def require_owner(claims=Depends(get_claims)):
    if claims.get('role') != 'admin':
        raise HTTPException(403, 'هذا التخصص مخصص لمالك المنصة فقط.')
    if ENVIRONMENT == 'production':
        if (
            claims.get('auth_provider') != 'google'
            or str(claims.get('email') or '').strip().lower() != OWNER_ADMIN_EMAIL
        ):
            raise HTTPException(403, 'هذا التخصص مخصص لحساب المالك المصرح له فقط.')
    return claims


class CyberModuleCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    category: str = Field(default='Foundations', min_length=2, max_length=80)
    description: str = Field(default='', max_length=1000)
    content: str = Field(default='', max_length=30000)


class CyberModuleUpdate(BaseModel):
    status: str | None = Field(default=None, pattern='^(pending|in_progress|completed)$')
    progress: int | None = Field(default=None, ge=0, le=100)
    content: str | None = Field(default=None, max_length=30000)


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


@router.get('/overview')
def cyber_overview(claims=Depends(require_owner)):
    modules = list_cyber_modules()
    labs = list_cyber_labs()
    notes = list_cyber_notes()
    knowledge = list_cyber_knowledge()

    mod_total = len(modules)
    mod_completed = sum(1 for m in modules if m['status'] == 'completed')
    avg_progress = round(sum(int(m.get('progress') or 0) for m in modules) / mod_total) if mod_total else 0
    lab_total = len(labs)
    lab_solved = sum(1 for l in labs if l['status'] == 'solved')

    return {
        'owner': claims.get('email') or claims.get('sub'),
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
def patch_cyber_module(module_id: int, payload: CyberModuleUpdate, claims=Depends(require_owner)):
    ok = update_cyber_module(module_id, status=payload.status, progress=payload.progress, content=payload.content)
    if not ok:
        raise HTTPException(404, 'الوحدة التعليمية غير موجودة.')
    add_activity(claims['role'], 'cyber_module_updated', f'id={module_id}')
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
def patch_cyber_lab(lab_id: int, payload: CyberLabUpdate, claims=Depends(require_owner)):
    ok = update_cyber_lab(lab_id, status=payload.status, writeup=payload.writeup)
    if not ok:
        raise HTTPException(404, 'المختبر غير موجود.')
    add_activity(claims['role'], 'cyber_lab_updated', f'id={lab_id}')
    return {'id': lab_id, 'status': 'updated'}


@router.post('/notes')
def create_cyber_note(payload: CyberNoteCreate, claims=Depends(require_owner)):
    nid = add_cyber_note(payload.title.strip(), payload.tag.strip(), payload.content.strip())
    add_activity(claims['role'], 'cyber_note_created', payload.title.strip())
    return {'id': nid, 'status': 'created'}


@router.delete('/notes/{note_id}')
def remove_cyber_note(note_id: int, claims=Depends(require_owner)):
    if not delete_cyber_note(note_id):
        raise HTTPException(404, 'الملاحظة غير موجودة.')
    return {'id': note_id, 'status': 'deleted'}


@router.post('/knowledge')
def create_cyber_knowledge(payload: CyberKnowledgeCreate, claims=Depends(require_owner)):
    kid = add_cyber_knowledge(payload.title.strip(), payload.content.strip(), source_type=payload.source_type)
    add_activity(claims['role'], 'cyber_knowledge_added', payload.title.strip())
    return {'id': kid, 'status': 'indexed'}


@router.post('/knowledge/upload')
async def upload_cyber_knowledge(
    file: UploadFile = File(...),
    title: str = Form(default=''),
    claims=Depends(require_owner),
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
    kid = add_cyber_knowledge(doc_title, text[:50000], source_type='file', filename=filename)
    add_activity(claims['role'], 'cyber_knowledge_uploaded', filename)
    return {'id': kid, 'title': doc_title, 'filename': filename, 'chars': len(text), 'status': 'indexed'}


@router.delete('/knowledge/{item_id}')
def remove_cyber_knowledge(item_id: int, claims=Depends(require_owner)):
    if not delete_cyber_knowledge(item_id):
        raise HTTPException(404, 'العنصر المعرفي غير موجود.')
    return {'id': item_id, 'status': 'deleted'}


@router.get('/chat/history')
def cyber_chat_history(session_id: str = 'cyber-mentor', claims=Depends(require_owner)):
    scoped_sid = f"cyber:{claims['sub']}:{session_id}"
    return {'session_id': session_id, 'messages': conversation_history(scoped_sid, limit=30)}


@router.post('/chat')
def cyber_mentor_chat(payload: CyberChatRequest, claims=Depends(require_owner)):
    user_msg = payload.message.strip()
    scoped_sid = f"cyber:{claims['sub']}:{payload.session_id}"

    private_hits = search_cyber_private_context(user_msg, limit=5)
    context_block = '\n\n'.join(
        f"### {item['title']}\n{item['text'][:1200]}" for item in private_hits
    )

    history = conversation_history(scoped_sid, limit=8)
    history_lines = '\n'.join(
        f"{'User' if m['role'] == 'user' else 'Mentor'}: {m['content'][:500]}"
        for m in history
    )

    system_prompt = (
        'You are the owner\'s private Cybersecurity AI Mentor (مرشد الأمن السيبراني الخاص) inside Yemen AI. '
        'Focus on defensive security, ethical penetration testing concepts, secure architecture, OWASP, Linux hardening, '
        'network packet analysis, SOC/Incident Response, and CTF learning guidance. '
        'Never assist with unauthorized attacks on real-world targets; keep guidance strictly educational, defensive, and lab-scoped. '
        'Respond clearly in Arabic with accurate English technical terms where helpful. '
        'Ground your answer in the owner\'s private Cybersecurity Knowledge Base excerpts provided below when relevant.'
    )

    prompt = (
        f"Recent Cyber Mentor conversation:\n{history_lines or 'New private session.'}\n\n"
        f"Private Cybersecurity Knowledge Base excerpts:\n{context_block or 'No matching private excerpts.'}\n\n"
        f"Owner question:\n{user_msg}"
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

    if not answer.strip():
        if private_hits:
            summary_lines = '\n'.join(f"- **{h['title']}**: {h['text'][:220]}..." for h in private_hits[:3])
            answer = (
                'تعذر الوصول لمزود الذكاء الاصطناعي الخارجي حالياً، لكن إليك أقرب النتائج من مكتبتك الخاصة للأمن السيبراني:\n\n'
                + summary_lines
            )
            provider_used = 'Private Cyber RAG (Offline Fallback)'
        else:
            answer = (
                'مرشد الأمن السيبراني جاهز، لكن مزود الذكاء الاصطناعي السحابي غير مهيأ أو غير متاح حالياً. '
                'تأكد من إعداد مفتاح API في لوحة التحكم أو أضف ملفات/ملاحظات إلى مكتبتك الخاصة للبحث فيها محلياً.'
            )
            provider_used = 'Local Fallback'

    save_message(scoped_sid, 'user', user_msg)
    save_message(scoped_sid, 'assistant', answer)
    add_activity(claims['role'], 'cyber_mentor_chat', f'mode={payload.ai_mode};chars={len(user_msg)}')

    return {
        'reply': answer,
        'provider': provider_used,
        'ai_mode': payload.ai_mode,
        'session_id': payload.session_id,
        'sources': [{'title': h['title'], 'kind': h['kind']} for h in private_hits],
    }
