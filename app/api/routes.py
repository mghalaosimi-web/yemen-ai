from fastapi import APIRouter,HTTPException,UploadFile,File,Form,Header,Response,Cookie,Request,Depends
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel,Field
from pathlib import Path, PurePosixPath
from datetime import datetime,timezone
import uuid,csv,io,sqlite3,time,threading,re,zipfile,asyncio
from app.core.config import UPLOAD_DIR,MAX_UPLOAD_MB,APP_VERSION,MAX_MESSAGE_CHARS,ALLOWED_UPLOAD_EXTENSIONS,TOKEN_TTL_MINUTES,COOKIE_SECURE
from app.data.database import *
from app.services.ai_service import ai_service
from backend.ai.factory import get_mode_provider
from app.services.auth_service import (
    verify_password,
    create_token,
    decode_token,
    hash_password,
    revoke_token,
    session_ttl_minutes,
    set_session_cookie,
    resolve_live_user_claims,
    refresh_persistent_session_if_needed,
)
from app.services.seed_importer import import_seed_knowledge, seed_status
from app.services.rate_limiter import limiter as _login_limiter
from backend.services.document_workspace import DocumentWorkspace
from backend.services.document_research import DocumentResearch
from backend.api.knowledge_v101 import router as v101_router

router=APIRouter(prefix='/api',tags=['Yemen AI'])
router.include_router(v101_router)
# Temporary in-process free-preview quotas; no paid infrastructure is required.
_public_usage_lock=threading.Lock()
_public_usage={}
_registration_usage={}
# Keep CPU-heavy document parsing/OCR bounded on the single Render Free instance.
_document_ingest_semaphore = asyncio.Semaphore(2)
def _request_ip(request:Request)->str:
    # Do not trust client-supplied X-Forwarded-For. ASGI servers configured with
    # an explicit trusted-proxy allowlist may already normalize request.client.
    return request.client.host if request.client else 'unknown'
def _check_public_chat_limit(key:str,daily_limit:int):
    now=time.monotonic()
    day=datetime.now(timezone.utc).date().isoformat()
    with _public_usage_lock:
        # Daily quotas expire at the UTC day boundary; discard stale guest/IP keys.
        for stale_key, stale_state in list(_public_usage.items()):
            if stale_state.get('day') != day:
                _public_usage.pop(stale_key, None)
        state=_public_usage.setdefault(key,{'day':day,'count':0,'recent':[]})
        if state['day']!=day: state.update({'day':day,'count':0,'recent':[]})
        state['recent']=[stamp for stamp in state['recent'] if now-stamp<60]
        if len(state['recent'])>=10: raise HTTPException(429,'تم بلوغ حد الرسائل المؤقت. حاول بعد دقيقة.')
        if state['count']>=daily_limit: raise HTTPException(429,f'انتهت حصتك المجانية لهذا اليوم ({daily_limit} رسالة). عد غداً.')
        state['recent'].append(now)
        state['count']+=1
def _prune_registration_usage(now:float):
    """Remove expired per-IP registration buckets to bound process memory."""
    expired=[]
    for client_ip, timestamps in _registration_usage.items():
        active=[stamp for stamp in timestamps if now-stamp<3600]
        if active:
            _registration_usage[client_ip]=active
        else:
            expired.append(client_ip)
    for client_ip in expired:
        _registration_usage.pop(client_ip, None)

def _check_registration_limit(ip:str):
    now=time.monotonic()
    with _public_usage_lock:
        _prune_registration_usage(now)
        attempts=_registration_usage.get(ip,[])
        if len(attempts)>=5: raise HTTPException(429,'محاولات إنشاء الحساب كثيرة. حاول بعد ساعة.')
        attempts.append(now)
        _registration_usage[ip]=attempts
class Login(BaseModel): username:str=Field(min_length=1,max_length=64); password:str=Field(min_length=1,max_length=256)
class Register(BaseModel): username:str=Field(min_length=3,max_length=64,pattern=r'^[A-Za-z0-9_.-]+$'); password:str=Field(min_length=8,max_length=256)
class Chat(BaseModel):
    message:str=Field(min_length=1,max_length=MAX_MESSAGE_CHARS)
    session_id:str=Field(default='default',max_length=128)
    document_id:str|None=Field(default=None,max_length=128)
    retrieval_mode:str=Field(default='automatic',max_length=40)
    ai_mode: str = Field(default="fast", pattern="^(fast|deep|agent)$")
    preferences:str|None=Field(default=None,max_length=500)
class ChatFeedback(BaseModel):
    message:str=Field(min_length=1,max_length=MAX_MESSAGE_CHARS)
    answer:str=Field(min_length=1,max_length=20000)
    rating:int=Field(ge=1,le=5)
    notes:str=Field(default='',max_length=5000)
    session_id:str=Field(default='default',max_length=128)
class Knowledge(BaseModel): title:str=Field(min_length=2,max_length=200); content:str=Field(min_length=2,max_length=200000); source:str=Field(default='manual',max_length=500)
class UserCreate(BaseModel): username:str=Field(min_length=3,max_length=64,pattern=r'^[A-Za-z0-9_.-]+$'); password:str=Field(min_length=8,max_length=256); role:str=Field(default='user')
class RoleUpdate(BaseModel): role:str
class SettingUpdate(BaseModel): value:object
VALID_ROLES={'admin','developer','trainer','user'}
def _validate_live_claims(claims:dict):
    username = claims.get('sub')
    role = claims.get('role')
    if not isinstance(username, str) or not username or not isinstance(role, str):
        raise HTTPException(401, 'Invalid or expired token')
    # Roles and account existence are authoritative in SQLite, not in long-lived JWT claims.
    # This immediately invalidates access after role changes or explicit account deletion,
    # while safely restoring non-privileged Google users after ephemeral SQLite resets.
    try:
        live_claims = resolve_live_user_claims(claims)
    except Exception as exc:
        raise HTTPException(503, 'Authentication verification temporarily unavailable') from exc
    if not live_claims:
        raise HTTPException(401, 'Invalid or expired token')
    return live_claims

def get_claims(authorization:str|None=Header(default=None),yemen_ai_token:str|None=Cookie(default=None)):
    token=None
    if authorization:
        if not authorization.startswith('Bearer '): raise HTTPException(401,'Invalid authorization header')
        token=authorization[7:]
    else: token=yemen_ai_token
    if not token: raise HTTPException(401,'Authentication required')
    return _validate_live_claims(decode_token(token))
def require(*roles):
    def checker(claims=Depends(get_claims)):
        if claims.get('role') not in roles: raise HTTPException(403,'Insufficient permission')
        return claims
    return checker
from app.core.version import get_runtime_identity, PIPELINE_VERSION, BUILD_ID
@router.get('/health')
def health():
    import os
    identity = get_runtime_identity()
    from backend.services import tool_runtime
    cat = tool_runtime.catalog()
    return {
        'status': 'ok',
        'project': 'Yemen AI',
        'version': APP_VERSION,
        'pipeline_version': PIPELINE_VERSION,
        'build_id': BUILD_ID,
        'started_at': identity['started_at'],
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'capabilities': {
            'automatic_tools': cat.get('automatic_chat_routing', {}).get('tools', []),
            'ocr_ready': bool(cat.get('image_audio', {}).get('pytesseract', {}).get('available')),
            'charts_ready': bool(cat.get('visualization', {}).get('plotly', {}).get('available')),
            'providers_configured': {
                'mode': os.getenv('AI_PROVIDER', 'echo'),
                'gemini': bool(os.getenv('GEMINI_API_KEY', '').strip()),
                'openrouter': bool(os.getenv('OPENROUTER_API_KEY', '').strip()),
                'custom_api': bool(os.getenv('AI_API_KEY', '').strip()),
                'image_generation': bool(os.getenv('CLOUDFLARE_ACCOUNT_ID', '').strip() and os.getenv('CLOUDFLARE_API_TOKEN', '').strip()),
                'youtube': bool(os.getenv('GOOGLE_SERVICES_API_KEY', '').strip() or os.getenv('YOUTUBE_API_KEY', '').strip()),
                'turso': bool(os.getenv('TURSO_DATABASE_URL', '').strip() and os.getenv('TURSO_AUTH_TOKEN', '').strip()),
                'neon': bool((os.getenv('NEON_DATABASE_URL', '').strip()).startswith(('postgres://', 'postgresql://'))),
            },
        },
    }

@router.get('/admin/runtime')
def admin_runtime(claims=Depends(require('admin', 'developer'))):
    return get_runtime_identity()
@router.post('/auth/login')
def login(payload:Login,response:Response,request:Request):
    ip=_request_ip(request)
    # Rate-limit check BEFORE any credential verification to prevent username enumeration via timing.
    status=_login_limiter.check(ip)
    if not status['allowed']:
        add_system_event('warning','login_rate_limited',f'ip={ip} retry_after={status["retry_after"]}s')
        raise HTTPException(429,detail=f'Too many login attempts. Please wait {status["retry_after"]} seconds before trying again.')
    u=get_user(payload.username)
    if not u or not verify_password(payload.password,u['password_hash']):
        safe_user = str(payload.username or '').strip()[:40]
        add_activity('security','login_failed',f'{safe_user} (ip={ip})')
        newly_locked=_login_limiter.record_failure(ip)
        if newly_locked:
            add_system_event('warning','login_lockout_triggered',f'ip={ip}')
            add_activity('security','login_lockout',f'ip={ip}')
        raise HTTPException(401,'Invalid credentials')
    _login_limiter.record_success(ip)
    from app.services.auth_service import password_hash_needs_upgrade
    if password_hash_needs_upgrade(u['password_hash']):
        update_user_password_hash(
            u['username'],
            hash_password(payload.password),
            expected_hash=u['password_hash'],
        )
    add_activity(u['role'],'login',u['username'])
    ttl = session_ttl_minutes(u['role'], 'password')
    token = create_token(u['username'], u['role'], ttl_minutes=ttl, auth_provider='password')
    set_session_cookie(response, token, ttl)
    return {'access_token':token,'token_type':'bearer','user':{'username':u['username'],'role':u['role']}}
def _migrate_guest_sessions(guest_id: str, username: str) -> None:
    if len(guest_id) == 32 and all(ch in '0123456789abcdef' for ch in guest_id):
        old_prefix = f"guest_{guest_id}:"
        with connect() as c:
            session_table_queries = (
                (
                    "SELECT DISTINCT session_id FROM conversations WHERE session_id LIKE ?",
                    "UPDATE conversations SET session_id=? WHERE session_id=?",
                ),
                (
                    "SELECT DISTINCT session_id FROM memories WHERE session_id LIKE ?",
                    "UPDATE memories SET session_id=? WHERE session_id=?",
                ),
                (
                    "SELECT DISTINCT session_id FROM answer_feedback WHERE session_id LIKE ?",
                    "UPDATE answer_feedback SET session_id=? WHERE session_id=?",
                ),
            )
            for select_sql, update_sql in session_table_queries:
                rows = c.execute(select_sql, (old_prefix + '%',)).fetchall()
                for row in rows:
                    suffix = row['session_id'][len(old_prefix):]
                    c.execute(update_sql, (f"{username}:{suffix}", row['session_id']))

@router.post('/auth/register')
def register(payload:Register,response:Response,request:Request):
    ip=_request_ip(request)
    _check_registration_limit(ip)
    username=payload.username.strip().lower()
    user_id=create_user_safe(username,hash_password(payload.password),'user')
    if user_id is None:
        raise HTTPException(409,'اسم المستخدم مستخدم بالفعل. جرّب اسماً آخر أو سجّل الدخول.')
    _migrate_guest_sessions(request.cookies.get('yemen_ai_guest',''), username)
    add_activity('user','self_registration',username)
    ttl = session_ttl_minutes('user', 'password')
    token = create_token(username, 'user', ttl_minutes=ttl, auth_provider='password')
    set_session_cookie(response, token, ttl)
    response.delete_cookie('yemen_ai_guest',path='/',httponly=True,samesite='lax',secure=COOKIE_SECURE)
    return {'access_token':token,'token_type':'bearer','user':{'id':user_id,'username':username,'role':'user'}}

def _safe_next_path(next_url: str | None) -> str:
    if not next_url or not isinstance(next_url, str):
        return '/assistant'
    cleaned = next_url.strip()
    if not cleaned.startswith('/') or cleaned.startswith('//'):
        return '/assistant'
    return cleaned

def _google_redirect_uri(request: Request) -> str:
    import os
    configured = os.getenv('GOOGLE_REDIRECT_URI', '').strip()
    if configured:
        return configured
    proto = request.headers.get('x-forwarded-proto', '').split(',')[0].strip() or request.url.scheme
    host = request.headers.get('x-forwarded-host', '').split(',')[0].strip() or request.headers.get('host') or request.url.netloc
    return f"{proto}://{host}/api/auth/google/callback"

@router.get('/auth/google/status')
def google_auth_status():
    import os
    from backend.services.google_drive_store import is_drive_sync_enabled
    enabled = bool(os.getenv('GOOGLE_CLIENT_ID', '').strip() and os.getenv('GOOGLE_CLIENT_SECRET', '').strip())
    return {'enabled': enabled, 'drive_sync_enabled': enabled and is_drive_sync_enabled()}

@router.get('/auth/google/login')
def google_auth_login(request: Request, next: str = '/assistant'):
    import os, secrets, json
    from urllib.parse import urlencode
    from fastapi.responses import RedirectResponse
    from backend.services.google_drive_store import DRIVE_APPDATA_SCOPE, is_drive_sync_enabled
    client_id = os.getenv('GOOGLE_CLIENT_ID', '').strip()
    client_secret = os.getenv('GOOGLE_CLIENT_SECRET', '').strip()
    safe_next = _safe_next_path(next)
    if not client_id or not client_secret:
        return RedirectResponse('/login?' + urlencode({'google_error': 'not_configured', 'next': safe_next}), status_code=303)
    state = secrets.token_urlsafe(24)
    redirect_uri = _google_redirect_uri(request)
    scope = 'openid email profile'
    if is_drive_sync_enabled():
        scope = f'{scope} {DRIVE_APPDATA_SCOPE}'
    auth_url = 'https://accounts.google.com/o/oauth2/v2/auth?' + urlencode({
        'client_id': client_id,
        'redirect_uri': redirect_uri,
        'response_type': 'code',
        'scope': scope,
        'state': state,
        'prompt': 'select_account',
    })
    resp = RedirectResponse(auth_url, status_code=302)
    resp.set_cookie(
        'yemen_ai_oauth_state',
        json.dumps({'state': state, 'next': safe_next}),
        httponly=True,
        samesite='lax',
        secure=COOKIE_SECURE,
        max_age=600,
    )
    return resp

@router.get('/auth/google/callback')
def google_auth_callback(request: Request, code: str = '', state: str = '', error: str = ''):
    import os, json, secrets, httpx
    from urllib.parse import urlencode
    from fastapi.responses import RedirectResponse
    if error or not code or not state:
        return RedirectResponse('/login?' + urlencode({'google_error': error or 'cancelled'}), status_code=303)
    raw_cookie = request.cookies.get('yemen_ai_oauth_state', '')
    try:
        cookie_data = json.loads(raw_cookie) if raw_cookie else {}
    except Exception:
        cookie_data = {}
    if not cookie_data or not secrets.compare_digest(str(cookie_data.get('state', '')), str(state)):
        return RedirectResponse('/login?' + urlencode({'google_error': 'invalid_state'}), status_code=303)
    safe_next = _safe_next_path(cookie_data.get('next'))
    client_id = os.getenv('GOOGLE_CLIENT_ID', '').strip()
    client_secret = os.getenv('GOOGLE_CLIENT_SECRET', '').strip()
    if not client_id or not client_secret:
        return RedirectResponse('/login?' + urlencode({'google_error': 'not_configured'}), status_code=303)
    redirect_uri = _google_redirect_uri(request)
    try:
        tok_resp = httpx.post(
            'https://oauth2.googleapis.com/token',
            data={
                'code': code,
                'client_id': client_id,
                'client_secret': client_secret,
                'redirect_uri': redirect_uri,
                'grant_type': 'authorization_code',
            },
            timeout=12.0,
        )
        tok_resp.raise_for_status()
        access_token = tok_resp.json().get('access_token', '')
        info_resp = httpx.get(
            'https://openidconnect.googleapis.com/v1/userinfo',
            headers={'Authorization': f'Bearer {access_token}'},
            timeout=10.0,
        )
        info_resp.raise_for_status()
        profile = info_resp.json()
    except Exception:
        return RedirectResponse('/login?' + urlencode({'google_error': 'exchange_failed'}), status_code=303)

    google_sub = str(profile.get('sub') or '').strip()
    email = str(profile.get('email') or '').strip().lower()
    name = str(profile.get('name') or '').strip()
    if not google_sub or not email or not profile.get('email_verified', False):
        return RedirectResponse('/login?' + urlencode({'google_error': 'unverified_email'}), status_code=303)

    owner_email = (os.getenv('YEMEN_AI_ADMIN_EMAIL') or 'm.gh.alaosimi@gmail.com').strip().lower()
    is_admin_target = safe_next in ('/administration', '/static/05-administration.html')
    if is_admin_target and email != owner_email:
        return RedirectResponse('/admin-login?' + urlencode({'error': 'forbidden'}), status_code=303)

    clear_deleted_account(email, google_sub)
    user = get_or_create_google_user(
        google_sub=google_sub,
        email=email,
        name=name,
        password_hash_fn=lambda: hash_password(secrets.token_urlsafe(32)),
    )
    _migrate_guest_sessions(request.cookies.get('yemen_ai_guest', ''), user['username'])
    add_activity(user['role'], 'google_login', user['username'])
    ttl = session_ttl_minutes(user['role'], 'google')
    token = create_token(
        user['username'],
        user['role'],
        ttl_minutes=ttl,
        auth_provider='google',
        google_sub=google_sub,
        email=email,
        display_name=name,
    )
    resp = RedirectResponse(safe_next, status_code=303)
    set_session_cookie(resp, token, ttl)
    from backend.services.google_drive_store import is_drive_sync_enabled
    if is_drive_sync_enabled() and access_token:
        resp.set_cookie(
            'yemen_ai_gdrive_token',
            access_token,
            path='/',
            httponly=True,
            samesite='lax',
            secure=COOKIE_SECURE,
            max_age=3500,
        )
    resp.delete_cookie('yemen_ai_oauth_state', path='/', httponly=True, samesite='lax', secure=COOKIE_SECURE)
    resp.delete_cookie('yemen_ai_guest', path='/', httponly=True, samesite='lax', secure=COOKIE_SECURE)
    return resp


class DriveWorkspacePayload(BaseModel):
    conversations: list[dict] = Field(default_factory=list, max_length=500)
    preferences: dict = Field(default_factory=dict)
    prune_server_sessions: bool = True


@router.get('/drive/status')
def drive_status(request: Request, claims=Depends(get_claims)):
    from backend.services.google_drive_store import WORKSPACE_FILENAME, is_drive_sync_enabled
    enabled = is_drive_sync_enabled()
    connected = bool(enabled and request.cookies.get('yemen_ai_gdrive_token', '').strip())
    return {
        'enabled': enabled,
        'connected': connected,
        'folder': 'appDataFolder',
        'filename': WORKSPACE_FILENAME,
    }


@router.get('/drive/workspace')
def drive_load_workspace(request: Request, claims=Depends(get_claims)):
    from backend.services.google_drive_store import is_drive_sync_enabled, load_workspace
    if not is_drive_sync_enabled():
        raise HTTPException(503, 'مزامنة Google Drive غير مفعّلة على الخادم حالياً.')
    gdrive_token = request.cookies.get('yemen_ai_gdrive_token', '').strip()
    if not gdrive_token:
        raise HTTPException(409, 'سجّل الدخول بحساب Google أولاً لربط مساحة Google Drive الخاصة بك.')
    try:
        return load_workspace(gdrive_token)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, 'تعذر قراءة بياناتك من Google Drive. أعد تسجيل الدخول بحساب Google.') from exc


@router.post('/drive/workspace')
def drive_save_workspace(payload: DriveWorkspacePayload, request: Request, claims=Depends(get_claims)):
    from backend.services.google_drive_store import is_drive_sync_enabled, save_workspace
    if not is_drive_sync_enabled():
        raise HTTPException(503, 'مزامنة Google Drive غير مفعّلة على الخادم حالياً.')
    gdrive_token = request.cookies.get('yemen_ai_gdrive_token', '').strip()
    if not gdrive_token:
        raise HTTPException(409, 'سجّل الدخول بحساب Google أولاً لحفظ محادثاتك في Google Drive.')
    owner = str(claims['sub'])
    workspace = {
        'owner': owner,
        'conversations': payload.conversations,
        'preferences': payload.preferences,
    }
    try:
        saved = save_workspace(gdrive_token, workspace)
    except ValueError as exc:
        raise HTTPException(413 if 'limit' in str(exc) else 422, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, 'تعذر حفظ بياناتك في Google Drive. أعد تسجيل الدخول بحساب Google.') from exc

    pruned_rows = 0
    if payload.prune_server_sessions:
        prefix = f"{owner}:%"
        with connect() as c:
            cur_conv = c.execute("DELETE FROM conversations WHERE session_id LIKE ?", (prefix,))
            cur_mem = c.execute("DELETE FROM memories WHERE session_id LIKE ?", (prefix,))
            pruned_rows = int((cur_conv.rowcount or 0) + (cur_mem.rowcount or 0))
    return {**saved, 'pruned_server_rows': pruned_rows}


_ACCESS_ACTIONS = (
    'login', 'google_login', 'logout', 'self_registration',
    'login_failed', 'login_lockout', 'user_created', 'user_role_updated', 'user_deleted',
)
_ACCESS_ACTION_LABELS = {
    'login': 'تسجيل دخول',
    'google_login': 'دخول Google',
    'logout': 'تسجيل خروج',
    'self_registration': 'إنشاء حساب جديد',
    'login_failed': 'محاولة دخول فاشلة',
    'login_lockout': 'قفل مؤقت للحماية',
    'user_created': 'إضافة مستخدم',
    'user_role_updated': 'تعديل صلاحية',
    'user_deleted': 'حذف مستخدم',
}


def _csv_safe(value: object) -> str:
    text = str(value if value is not None else '')
    return "'" + text if text and text[0] in ('=', '+', '-', '@', '\t', '\r') else text


def _query_access_logs(event: str = 'all', limit: int = 120) -> dict:
    from datetime import datetime, timezone
    today = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    bounded = max(1, min(500, int(limit)))
    filter_map = {
        'login': ('login',),
        'google_login': ('google_login',),
        'logout': ('logout',),
        'self_registration': ('self_registration',),
        'failed': ('login_failed', 'login_lockout'),
        'accounts': ('user_created', 'user_role_updated', 'user_deleted'),
    }
    selected = filter_map.get(event, _ACCESS_ACTIONS)
    placeholders = ','.join('?' for _ in selected)
    all_placeholders = ','.join('?' for _ in _ACCESS_ACTIONS)
    with connect() as c:
        rows = [
            dict(r) for r in c.execute(
                f"SELECT id, portal, action, details, created_at FROM activities "  # noqa: S608
                f"WHERE action IN ({placeholders}) ORDER BY id DESC LIMIT ?",
                (*selected, bounded),
            ).fetchall()
        ]
        summary_rows = c.execute(
            f"SELECT action, COUNT(*) AS cnt FROM activities "  # noqa: S608
            f"WHERE action IN ({all_placeholders}) AND substr(created_at, 1, 10) = ? GROUP BY action",
            (*_ACCESS_ACTIONS, today),
        ).fetchall()
        counts = {str(r['action']): int(r['cnt']) for r in summary_rows}
        total_users = int(c.execute("SELECT COUNT(*) FROM users").fetchone()[0])
    for row in rows:
        row['label_ar'] = _ACCESS_ACTION_LABELS.get(row.get('action', ''), row.get('action', ''))
    return {
        'summary': {
            'total_users': total_users,
            'logins_today': counts.get('login', 0) + counts.get('google_login', 0),
            'logouts_today': counts.get('logout', 0),
            'registrations_today': counts.get('self_registration', 0),
            'failed_today': counts.get('login_failed', 0) + counts.get('login_lockout', 0),
            'today_utc': today,
        },
        'logs': rows,
    }


@router.get('/admin/access-logs')
def admin_access_logs(event: str = 'all', limit: int = 120, claims=Depends(require('admin'))):
    return _query_access_logs(event=event, limit=limit)


@router.get('/admin/access-logs.csv')
def admin_access_logs_csv(event: str = 'all', claims=Depends(require('admin'))):
    data = _query_access_logs(event=event, limit=500)
    out = io.StringIO()
    out.write('\ufeff')
    writer = csv.writer(out)
    writer.writerow(['id', 'event', 'event_ar', 'role', 'user_or_details', 'created_at_utc'])
    for row in data['logs']:
        writer.writerow([
            row.get('id', ''),
            _csv_safe(row.get('action', '')),
            _csv_safe(row.get('label_ar', '')),
            _csv_safe(row.get('portal', '')),
            _csv_safe(row.get('details', '')),
            _csv_safe(row.get('created_at', '')),
        ])
    return StreamingResponse(
        iter([out.getvalue()]),
        media_type='text/csv; charset=utf-8',
        headers={'Content-Disposition': 'attachment; filename=access-logs.csv'},
    )


@router.get('/admin/overview')
def admin_overview(claims=Depends(require('admin'))):
    from datetime import datetime, timedelta, timezone
    from app.data.database import connect, get_setting
    counts = {
        'users': 0,
        'google_users': 0,
        'conversations': 0,
        'messages': 0,
        'knowledge': 0,
        'datasets': 0,
        'memories': 0,
        'graph_nodes': 0,
        'graph_edges': 0,
        'feedback_total': 0,
        'feedback_avg_rating': 0.0,
    }
    activity_7d = []
    recent_feedback = []
    today = datetime.now(timezone.utc).date()
    day_keys = [(today - timedelta(days=offset)).isoformat() for offset in range(6, -1, -1)]
    day_map = {d: {'day': d, 'logins': 0, 'chats': 0, 'images': 0} for d in day_keys}

    with connect() as c:
        def _count(sql: str) -> int:
            try:
                row = c.execute(sql).fetchone()
                return int(row[0] if row else 0)
            except Exception:
                return 0

        counts['users'] = _count('SELECT COUNT(*) FROM users')
        counts['google_users'] = _count('SELECT COUNT(*) FROM google_accounts')
        counts['messages'] = _count('SELECT COUNT(*) FROM conversations')
        counts['conversations'] = _count('SELECT COUNT(DISTINCT session_id) FROM conversations')
        counts['knowledge'] = _count('SELECT COUNT(*) FROM knowledge')
        counts['datasets'] = _count('SELECT COUNT(*) FROM datasets')
        counts['memories'] = _count('SELECT COUNT(*) FROM memories')
        counts['graph_nodes'] = _count('SELECT COUNT(*) FROM graph_nodes')
        counts['graph_edges'] = _count('SELECT COUNT(*) FROM graph_edges')
        counts['feedback_total'] = _count('SELECT COUNT(*) FROM answer_feedback')
        try:
            avg_row = c.execute('SELECT COALESCE(AVG(rating), 0) FROM answer_feedback').fetchone()
            counts['feedback_avg_rating'] = round(float(avg_row[0] or 0.0), 2) if avg_row else 0.0
        except Exception:
            counts['feedback_avg_rating'] = 0.0

        try:
            rows = c.execute(
                "SELECT substr(created_at, 1, 10) AS d, action, COUNT(*) AS n "
                "FROM activities WHERE substr(created_at, 1, 10) >= ? "
                "GROUP BY d, action",
                (day_keys[0],),
            ).fetchall()
            for r in rows:
                d = str(r['d'] or '')
                if d not in day_map:
                    continue
                act = str(r['action'] or '').lower()
                n = int(r['n'] or 0)
                if act in ('login', 'google_login', 'register'):
                    day_map[d]['logins'] += n
                elif 'image' in act:
                    day_map[d]['images'] += n
                elif 'chat' in act or 'ai' in act or 'message' in act:
                    day_map[d]['chats'] += n
        except Exception:
            pass

        try:
            conv_rows = c.execute(
                "SELECT substr(created_at, 1, 10) AS d, COUNT(*) AS n "
                "FROM conversations WHERE role='user' AND substr(created_at, 1, 10) >= ? "
                "GROUP BY d",
                (day_keys[0],),
            ).fetchall()
            for r in conv_rows:
                d = str(r['d'] or '')
                if d in day_map:
                    day_map[d]['chats'] += int(r['n'] or 0)
        except Exception:
            pass

        try:
            fb_rows = c.execute(
                "SELECT id, session_id, message, rating, notes, created_at "
                "FROM answer_feedback ORDER BY id DESC LIMIT 8"
            ).fetchall()
            recent_feedback = [dict(r) for r in fb_rows]
        except Exception:
            recent_feedback = []

    activity_7d = [day_map[d] for d in day_keys]
    announcement = get_setting('platform_announcement', '')
    return {
        'counts': counts,
        'activity_7d': activity_7d,
        'recent_feedback': recent_feedback,
        'announcement': announcement if isinstance(announcement, str) else '',
    }


@router.post('/admin/announcement')
def admin_set_announcement(payload: SettingUpdate, claims=Depends(require('admin'))):
    text = str(payload.value or '').strip()[:400]
    set_setting('platform_announcement', text)
    add_activity('admin', 'announcement_updated', text[:80] or 'cleared')
    return {'status': 'ok', 'announcement': text}


@router.post('/auth/logout')
def logout(response:Response,authorization:str|None=Header(default=None),yemen_ai_token:str|None=Cookie(default=None)):
    raw_token = authorization[7:] if (authorization and authorization.startswith('Bearer ')) else yemen_ai_token
    if raw_token:
        try:
            claims = decode_token(raw_token)
            add_activity(str(claims.get('role') or 'user'), 'logout', str(claims.get('sub') or 'unknown'))
        except Exception:
            pass
    if authorization and authorization.startswith('Bearer '):
        revoke_token(authorization[7:])
    if yemen_ai_token:
        revoke_token(yemen_ai_token)
    response.delete_cookie('yemen_ai_token', path='/', httponly=True, samesite='lax', secure=COOKIE_SECURE)
    response.delete_cookie('yemen_ai_gdrive_token', path='/', httponly=True, samesite='lax', secure=COOKIE_SECURE)
    return {'message':'Logged out'}
@router.get('/auth/me')
def me(response:Response,claims=Depends(get_claims)):
    refresh_persistent_session_if_needed(response, claims)
    return {'username':claims['sub'],'role':claims['role']}
@router.get('/dashboard')
def dashboard(claims=Depends(require('admin','developer'))):return {'stats':stats(),'recent':list_activities(10),'version':APP_VERSION}
@router.get('/datasets')
def datasets(claims=Depends(require('admin','developer','trainer'))):return list_datasets()
@router.delete('/datasets/{dataset_id}')
def remove_dataset(dataset_id:int,claims=Depends(require('admin','developer','trainer'))):
    if not delete_dataset(dataset_id): raise HTTPException(404,'Dataset not found')
    add_activity(claims['role'],'dataset_deleted',str(dataset_id)); return {'message':'Dataset deleted'}
@router.post('/datasets')
def add_dataset(name:str,description:str='',claims=Depends(require('admin','developer','trainer'))):
    if not name.strip():raise HTTPException(400,'name is required')
    i=create_dataset(name.strip(),description);add_activity(claims['role'],'dataset_created',name);return {'id':i,'message':'Dataset created successfully'}
@router.post('/datasets/upload')
async def upload_dataset(name:str=Form(...),description:str=Form(''),file:UploadFile=File(...),claims=Depends(require('admin','developer','trainer'))):
    safe=Path((file.filename or '').replace('\\','/')).name; ext=Path(safe).suffix.lower()
    if not safe or ext not in ALLOWED_UPLOAD_EXTENSIONS:raise HTTPException(400,'Unsupported file type')
    target=UPLOAD_DIR/f'{uuid.uuid4().hex}_{safe}'; size=0
    try:
      with target.open('xb') as f:
       while chunk:=await file.read(1024*1024):
        size+=len(chunk)
        if size>MAX_UPLOAD_MB*1024*1024:raise HTTPException(413,'file too large')
        f.write(chunk)
    except Exception:
      target.unlink(missing_ok=True);raise
    i=create_dataset(name.strip(),description,target.name);add_activity(claims['role'],'dataset_uploaded',safe)
    return {'id':i,'filename':target.name,'message':'File uploaded successfully','ingestion_supported':ext in {'.txt','.md','.csv','.json'}}

@router.post('/datasets/{dataset_id}/ingest')
def ingest_dataset(dataset_id:int,claims=Depends(require('admin','developer','trainer'))):
    with connect() as c:
        row=c.execute('SELECT * FROM datasets WHERE id=?',(dataset_id,)).fetchone()
    if not row: raise HTTPException(404,'Dataset not found')
    filename=row['filename']
    if not filename: raise HTTPException(400,'Dataset has no uploaded file')
    path=(UPLOAD_DIR/Path(filename).name).resolve()
    if not path.exists() or UPLOAD_DIR.resolve() not in path.parents: raise HTTPException(404,'Uploaded file not found')
    job=create_ingestion_job(dataset_id,path.name)
    try:
        result=ai_service.intelligence.ingest(str(path), metadata_base={'dataset_id':dataset_id,'source':path.name,'training_artifact':'dataset_chunk'})
        complete_ingestion_job(job,result['chunks']);add_activity(claims['role'],'dataset_ingested',path.name)
        return {'dataset_id':dataset_id,'job_id':job,'status':'completed',**result}
    except ValueError as e:
        fail_ingestion_job(job,str(e));raise HTTPException(400,str(e))
    except Exception as e:
        fail_ingestion_job(job,str(e));raise HTTPException(500,'Ingestion failed')
@router.get('/ingestion/jobs')
def ingestion_jobs(claims=Depends(require('admin','developer','trainer'))):return list_ingestion_jobs()

@router.get('/activities')
def activities(claims=Depends(require('admin','developer'))):return list_activities()
@router.get('/knowledge')
def knowledge(claims=Depends(require('admin','developer','trainer'))):return list_knowledge()
@router.delete('/knowledge/{knowledge_id}')
def knowledge_delete(knowledge_id:int,claims=Depends(require('admin','developer','trainer'))):
    if not delete_knowledge(knowledge_id): raise HTTPException(404,'Knowledge item not found')
    store=ai_service.intelligence.rag.store
    # Remove original chunks (indexed directly by knowledge_id).
    removed_primary=store.remove_where(lambda x: x.get('metadata',{}).get('knowledge_id')==knowledge_id)
    # Remove derived artifacts (QA cards, concept_index) stamped with source_knowledge_id.
    removed_derived=store.remove_where(lambda x: x.get('metadata',{}).get('source_knowledge_id')==knowledge_id)
    add_activity(claims['role'],'knowledge_deleted',f'id={knowledge_id} primary={removed_primary} derived={removed_derived}')
    return {'message':'Knowledge deleted','removed_primary':removed_primary,'removed_derived':removed_derived}
@router.post('/knowledge')
def knowledge_add(payload:Knowledge,claims=Depends(require('admin','developer','trainer'))):
    i=add_knowledge(payload.title,payload.content,payload.source)
    # Manual knowledge must be immediately searchable; previously it was stored only in SQLite.
    ai_service.intelligence.rag.store.add(payload.content,{'source':payload.source,'knowledge_id':i,'title':payload.title,'training_artifact':'manual_knowledge'})
    add_activity(claims['role'],'knowledge_added',payload.title)
    return {'id':i,'message':'Knowledge added and indexed','indexed':True}
def _validate_chat_document_upload(path: Path, ext: str, content_type: str | None = None) -> None:
    """Validate declared MIME, document signatures and bounded OOXML archives."""
    expected_mimes = {
        ".pdf": {"application/pdf"},
        ".docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
        ".pptx": {"application/vnd.openxmlformats-officedocument.presentationml.presentation"},
        ".xlsx": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
        ".csv": {"text/csv", "application/csv", "application/vnd.ms-excel"},
        ".txt": {"text/plain"},
        ".md": {"text/markdown", "text/x-markdown", "text/plain"},
        ".png": {"image/png"},
        ".jpg": {"image/jpeg"},
        ".jpeg": {"image/jpeg"},
        ".webp": {"image/webp"},
        ".tif": {"image/tiff"},
        ".tiff": {"image/tiff"},
    }
    declared_mime = (content_type or "").split(";", 1)[0].strip().lower()
    if declared_mime and declared_mime not in expected_mimes.get(ext, set()):
        raise ValueError("Declared MIME type does not match the file extension")
    ext = (ext or "").lower()
    if ext == ".pdf":
        with path.open("rb") as handle:
            header = handle.read(1024)
        if b"%PDF-" not in header:
            raise ValueError("The uploaded file does not have a valid PDF signature")
        return

    image_signatures = {
        ".png": b"\x89PNG\r\n\x1a\n",
        ".jpg": b"\xff\xd8\xff",
        ".jpeg": b"\xff\xd8\xff",
        ".tif": (b"II*\x00", b"MM\x00*"),
        ".tiff": (b"II*\x00", b"MM\x00*"),
    }
    if ext in image_signatures or ext == ".webp":
        with path.open("rb") as handle:
            header = handle.read(12)
        signature = image_signatures.get(ext)
        if ext == ".webp":
            valid_signature = len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP"
        elif isinstance(signature, tuple):
            valid_signature = any(header.startswith(item) for item in signature)
        else:
            valid_signature = bool(signature and header.startswith(signature))
        if not valid_signature:
            raise ValueError("Image file signature does not match its extension")
        try:
            from PIL import Image
            with Image.open(path) as image:
                image.verify()
            with Image.open(path) as image:
                if image.width * image.height > 20_000_000:
                    raise ValueError("Image exceeds the 20 megapixel OCR limit")
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError(f"Invalid image upload: {exc}") from exc
        return

    office_parts = {
        ".docx": "word/document.xml",
        ".pptx": "ppt/presentation.xml",
        ".xlsx": "xl/workbook.xml",
    }
    if ext in office_parts:
        try:
            with zipfile.ZipFile(path) as archive:
                entries = archive.infolist()
                if len(entries) > 2000:
                    raise ValueError("Office document contains too many archive entries")
                total_size = sum(entry.file_size for entry in entries)
                if total_size > 64 * 1024 * 1024:
                    raise ValueError("Office document expands beyond the 64 MB safety limit")
                for entry in entries:
                    name = entry.filename.replace("\\", "/")
                    parsed = PurePosixPath(name)
                    if parsed.is_absolute() or ".." in parsed.parts:
                        raise ValueError("Office document contains an unsafe archive path")
                names = {entry.filename for entry in entries}
                if "[Content_Types].xml" not in names or office_parts[ext] not in names:
                    raise ValueError("The uploaded file is not a valid Office document")
        except zipfile.BadZipFile as exc:
            raise ValueError("The uploaded Office document is not a valid ZIP package") from exc
        return

    if ext in {".txt", ".md", ".csv"}:
        raw = path.read_bytes()
        if b"\x00" in raw:
            raise ValueError("Text documents must not contain binary null bytes")
        try:
            raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Text documents must use UTF-8 encoding") from exc
        return

    raise ValueError("Unsupported chat document format")


@router.post('/chat/documents')
async def upload_chat_document(file:UploadFile=File(...),claims=Depends(get_claims)):
    safe=Path(file.filename or '').name; ext=Path(safe).suffix.lower()
    if ext not in {'.pdf','.docx','.pptx','.xlsx','.csv','.txt','.md','.png','.jpg','.jpeg','.webp','.tif','.tiff'}: raise HTTPException(400,'يدعم المساعد المستندات والجداول والصور PNG وJPG وWEBP وTIFF')
    doc_id=uuid.uuid4().hex
    target=UPLOAD_DIR/f'chat_{claims["sub"]}_{doc_id}_{safe}'; size=0
    try:
        with target.open('xb') as f:
            while chunk:=await file.read(1024*1024):
                size+=len(chunk)
                if size>MAX_UPLOAD_MB*1024*1024: raise HTTPException(413,'الملف كبير جدًا')
                f.write(chunk)
        try:
            await run_in_threadpool(_validate_chat_document_upload, target, ext, file.content_type)
        except ValueError as exc:
            raise HTTPException(415, str(exc)) from exc
        is_image_upload = ext in {'.png', '.jpg', '.jpeg', '.webp'}
        async with _document_ingest_semaphore:
            try:
                result = await run_in_threadpool(
                    ai_service.intelligence.ingest,
                    str(target),
                    metadata_base={
                        'source': safe,
                        'document_id': doc_id,
                        'owner': claims['sub'],
                        'source_mode': 'strict',
                    },
                )
            except Exception:
                if not is_image_upload:
                    raise
                result = {'chunks': 0, 'items': []}
        if not result['chunks']:
            if is_image_upload:
                ai_service.intelligence.rag.store.add(
                    text=f'[صورة مرفقة قابلة للتعديل أو التحليل: {safe}]',
                    metadata={
                        'source': safe,
                        'document_id': doc_id,
                        'owner': claims['sub'],
                        'source_mode': 'strict',
                        'is_image': True,
                    },
                )
                result = {'chunks': 1, 'items': []}
            else:
                raise HTTPException(400,'لم يتم استخراج محتوى قابل للاستخدام من الملف')
        add_activity(claims['role'],'chat_document_uploaded',safe)
        msg = (
            'تم رفع الصورة بنجاح؛ يمكنك الآن طلب تعديلها (مثلاً: عدّل الخلفية إلى...) أو طرح سؤال عنها.'
            if is_image_upload
            else 'تمت قراءة المستند وبناء فهرس صفحات. الإجابات التالية ستلتزم بهذا المستند كمصدر.'
        )
        return {'document_id':doc_id,'filename':safe,'is_image':is_image_upload,'chunks':result['chunks'],'strict_source':True,'pages':len(sorted({x.get('metadata',{}).get('page') for x in result.get('items',[]) if x.get('metadata',{}).get('page')})),'ocr_pages':len({x.get('metadata',{}).get('page') for x in result.get('items',[]) if x.get('metadata',{}).get('ocr')}),'message':msg}
    except HTTPException:
        ai_service.intelligence.rag.store.remove_where(lambda x:x.get('metadata',{}).get('document_id')==doc_id); target.unlink(missing_ok=True); raise
    except Exception as e:
        ai_service.intelligence.rag.store.remove_where(lambda x:x.get('metadata',{}).get('document_id')==doc_id); target.unlink(missing_ok=True); raise HTTPException(400,str(e))

@router.get('/chat/documents/search')
def document_search(q:str,document_ids:str,limit:int=12,claims=Depends(get_claims)):
    ids=[x.strip() for x in document_ids.split(',') if x.strip()][:10]
    if not ids: raise HTTPException(400,'يجب تحديد مستند واحد على الأقل')
    result=DocumentResearch(ai_service.intelligence.rag.store).search(ids,claims['sub'],q,max(1,min(limit,50)))
    if result is None: raise HTTPException(404,'أحد المستندات غير موجود أو لا تملك صلاحية الوصول إليه')
    return result

@router.get('/chat/documents/{document_id}')
def chat_document_info(document_id:str,claims=Depends(get_claims)):
    items=[x for x in ai_service.intelligence.rag.store.items if x.get('metadata',{}).get('document_id')==document_id and x.get('metadata',{}).get('owner')==claims['sub']]
    if not items: raise HTTPException(404,'المستند غير موجود أو لا تملك صلاحية الوصول إليه')
    meta=items[0].get('metadata',{})
    pages=sorted({x.get('metadata',{}).get('page') for x in items if x.get('metadata',{}).get('page')})
    ocr_pages=sorted({x.get('metadata',{}).get('page') for x in items if x.get('metadata',{}).get('ocr')})
    return {'document_id':document_id,'filename':meta.get('source'),'chunks':len(items),'pages':len(pages),'page_numbers':pages,'ocr_pages':ocr_pages,'strict_source':True}

def _remove_owned_chat_document(store, owner:str, document_id:str, upload_dir:Path=UPLOAD_DIR)->dict:
    """Remove only the selected owner's indexed chunks and matching uploaded file."""
    if not re.fullmatch(r'[0-9a-f]{32}', document_id or ''):
        raise HTTPException(404,'المستند غير موجود أو لا تملك صلاحية الوصول إليه')
    owned=any(
        item.get('metadata',{}).get('document_id')==document_id
        and item.get('metadata',{}).get('owner')==owner
        for item in store.items
    )
    if not owned:
        raise HTTPException(404,'المستند غير موجود أو لا تملك صلاحية الوصول إليه')
    prefix=f'chat_{owner}_{document_id}_'
    files=[p for p in upload_dir.iterdir() if p.is_file() and p.name.startswith(prefix)] if upload_dir.exists() else []
    try:
        for file_path in files:
            file_path.unlink(missing_ok=True)
    except OSError as exc:
        raise HTTPException(500,'تعذر حذف ملف المستند من التخزين. لم يتم حذف فهرسه.') from exc
    removed=store.remove_where(
        lambda item: item.get('metadata',{}).get('document_id')==document_id
        and item.get('metadata',{}).get('owner')==owner
    )
    return {'removed':removed,'files_removed':len(files)}


@router.delete('/chat/documents/{document_id}')
def remove_chat_document(document_id:str,claims=Depends(get_claims)):
    return _remove_owned_chat_document(ai_service.intelligence.rag.store,str(claims['sub']),document_id)

@router.get('/chat/documents')
def list_chat_documents(claims=Depends(get_claims)):
    workspace=DocumentWorkspace(ai_service.intelligence.rag.store)
    return {'documents':workspace.list_documents(claims['sub'])}

@router.get('/chat/documents/{document_id}/outline')
def chat_document_outline(document_id:str,claims=Depends(get_claims)):
    workspace=DocumentWorkspace(ai_service.intelligence.rag.store)
    result=workspace.outline(document_id,claims['sub'])
    if not result: raise HTTPException(404,'المستند غير موجود أو لا تملك صلاحية الوصول إليه')
    return result

class DocumentCompare(BaseModel):
    document_ids:list[str]=Field(min_length=2,max_length=5)
    question:str=Field(min_length=2,max_length=12000)

@router.post('/chat/documents/compare')
def compare_chat_documents(payload:DocumentCompare,claims=Depends(get_claims)):
    workspace=DocumentWorkspace(ai_service.intelligence.rag.store)
    result=workspace.compare(payload.document_ids,claims['sub'],payload.question)
    if not result: raise HTTPException(404,'أحد المستندات غير موجود أو لا تملك صلاحية الوصول إليه')
    return result


class DocumentStudyPlan(BaseModel):
    days:int=Field(default=7,ge=1,le=60)

@router.get('/chat/documents/{document_id}/summary')
def document_summary(document_id:str,claims=Depends(get_claims)):
    result=DocumentResearch(ai_service.intelligence.rag.store).summary(document_id,claims['sub'])
    if not result: raise HTTPException(404,'المستند غير موجود أو لا تملك صلاحية الوصول إليه')
    return result

@router.get('/chat/documents/{document_id}/key-points')
def document_key_points(document_id:str,limit:int=12,claims=Depends(get_claims)):
    result=DocumentResearch(ai_service.intelligence.rag.store).key_points(document_id,claims['sub'],max(1,min(limit,30)))
    if not result: raise HTTPException(404,'المستند غير موجود أو لا تملك صلاحية الوصول إليه')
    return result

@router.post('/chat/documents/{document_id}/study-plan')
def document_study_plan(document_id:str,payload:DocumentStudyPlan,claims=Depends(get_claims)):
    result=DocumentResearch(ai_service.intelligence.rag.store).study_plan(document_id,claims['sub'],payload.days)
    if not result: raise HTTPException(404,'المستند غير موجود أو لا تملك صلاحية الوصول إليه')
    return result

@router.get('/chat/documents/{document_id}/quiz')
def document_quiz(document_id:str,limit:int=8,claims=Depends(get_claims)):
    result=DocumentResearch(ai_service.intelligence.rag.store).quiz(document_id,claims['sub'],max(1,min(limit,20)))
    if not result: raise HTTPException(404,'المستند غير موجود أو لا تملك صلاحية الوصول إليه')
    return result


def get_optional_claims(authorization:str|None=Header(default=None),yemen_ai_token:str|None=Cookie(default=None)):
    token=authorization[7:] if authorization and authorization.startswith('Bearer ') else yemen_ai_token
    if authorization and not authorization.startswith('Bearer '): raise HTTPException(401,'Invalid authorization header')
    if not token: return None
    try:
        claims = decode_token(token)
    except Exception:
        raise HTTPException(401,'جلسة الدخول غير صالحة. سجل الدخول مجدداً.')
    return _validate_live_claims(claims)

@router.get('/ai/modes')
def ai_mode_availability():
    modes = {}
    for mode in ('fast', 'deep', 'agent'):
        state = get_mode_provider(mode).status()
        modes[mode] = {
            'enabled': bool(state.get('enabled', True)),
            'configured': bool(state.get('configured', False)),
        }
    return {'modes': modes}


@router.post('/chat')
def chat(payload:Chat,request:Request,response:Response,claims=Depends(get_optional_claims)):
    ip=_request_ip(request)
    owner_email = (os.getenv('YEMEN_AI_ADMIN_EMAIL') or 'm.gh.alaosimi@gmail.com').strip().lower()
    is_unlimited_owner = False
    if claims:
        owner=str(claims['sub']); role=str(claims['role']); daily_limit=30
        quota_key=f'user:{owner}:ip:{ip}'
        is_unlimited_owner = (
            role == 'admin'
            or str(claims.get('email') or '').strip().lower() == owner_email
            or owner.strip().lower() == owner_email
        )
    else:
        guest_id=request.cookies.get('yemen_ai_guest','')
        if len(guest_id)!=32 or not all(ch in '0123456789abcdef' for ch in guest_id):
            guest_id=uuid.uuid4().hex
            response.set_cookie('yemen_ai_guest',guest_id,httponly=True,samesite='lax',secure=COOKIE_SECURE,max_age=60*60*24*30)
        owner='guest_'+guest_id; role='user'; daily_limit=8; quota_key=f'guest:{guest_id}:ip:{ip}'
        if payload.document_id: raise HTTPException(401,'أنشئ حساباً مجانياً أولاً لاستخدام المستندات.')
    if not is_unlimited_owner:
        _check_public_chat_limit(quota_key,daily_limit)
    session_id=f"{owner}:{payload.session_id}"
    if payload.document_id:
        owned=any(x.get('metadata',{}).get('document_id')==payload.document_id and x.get('metadata',{}).get('owner')==owner for x in ai_service.intelligence.rag.store.items)
        if not owned: raise HTTPException(404,'المستند غير موجود أو لا تملك صلاحية الوصول إليه')
    chat_message = payload.message
    if claims:
        _msg_low = payload.message.lower()
        _wants_gh = any(k in _msg_low for k in (
            'github', 'جيت هاب', 'جيتهاب', 'جت هاب', 'مستودع', 'المستودعات',
            'repo', 'commit', 'branch', 'pull request', 'pr ', 'مشروع', 'مشاريع', 'project',
        ))
        _wants_proj = any(k in _msg_low for k in (
            'مشروع', 'مشاريع', 'مشاريعي', 'project', 'projects', 'مربوط', 'متصل',
            'مكون', 'مكونات', 'أداة', 'أدوات', 'إضافة', 'إضافات', 'plugin', 'connector',
            'vercel', 'render', 'cloudflare', 'supabase', 'neon', 'turso', 'firebase',
            'netlify', 'railway', 'slack', 'discord', 'notion', 'gitlab', 'drive', 'درايف',
        ))
        _ctx_blocks: list[str] = []

        if _wants_proj:
            try:
                from app.services.github_workspace import get_github_status as _gh_stat
                from app.services.projects_plugins import get_plugins_hub, list_projects

                _proj_list = list_projects(owner)
                if _proj_list:
                    _p_lines = [
                        f"- {p.get('name')} | المستودع: {p.get('linked_repo') or 'غير مرتبط'} | محادثات: {p.get('chat_count', 0)} | {p.get('description') or ''}"
                        for p in _proj_list[:20]
                    ]
                    _ctx_blocks.append(
                        f"[مشاريع المستخدم الفعلية المحفوظة ({len(_proj_list)})]\n" + "\n".join(_p_lines)
                    )
                else:
                    _ctx_blocks.append("[مشاريع المستخدم الفعلية المحفوظة]\nلا توجد مشاريع محفوظة في الحساب بعد.")

                _gh_on = bool(_gh_stat(owner).get('connected'))
                _gd_on = bool(request.cookies.get('yemen_ai_gdrive_token', '').strip())
                _hub = get_plugins_hub(owner, gdrive_connected=_gd_on, github_connected=_gh_on)
                _conn_ext = [
                    x for x in _hub
                    if x.get('category') != 'builtin' and x.get('connected')
                ]
                if _conn_ext:
                    _e_lines = [
                        f"- {x.get('name_ar') or x.get('id')} ({x.get('id')})"
                        + (f" | {x.get('endpoint')}" if x.get('endpoint') else "")
                        + " — متصل ومفوّض"
                        for x in _conn_ext
                    ]
                    _ctx_blocks.append(
                        f"[المكونات الإضافية الخارجية المتصلة فعلياً لحساب المستخدم ({len(_conn_ext)})]\n" + "\n".join(_e_lines)
                    )
                else:
                    _ctx_blocks.append(
                        "[المكونات الإضافية الخارجية المتصلة فعلياً]\nلا توجد موصّلات خارجية مربوطة حالياً (يمكن للمستخدم ربطها بالتوكن الرسمي من صفحة المكونات الإضافية أو بذكر اسم الموصّل في المحادثة)."
                    )
            except Exception:
                pass

        if _wants_gh:
            try:
                from app.services.github_workspace import _get_headers, get_github_status
                import httpx as _httpx

                gh_st = get_github_status(owner)
                if gh_st.get('connected'):
                    gh_headers = _get_headers(owner, require_auth=True)
                    gh_resp = _httpx.get('https://api.github.com/user/repos?sort=updated&per_page=15', headers=gh_headers, timeout=8.0)
                    if gh_resp.status_code == 200:
                        repos = gh_resp.json() or []
                        lines = [
                            f"- {r.get('full_name')} | {'خاص' if r.get('private') else 'عام'} | فرع: {r.get('default_branch')} | لغة: {r.get('language') or '—'} | آخر تحديث: {(r.get('updated_at') or '')[:10]} | {r.get('description') or ''}"
                            for r in repos[:15]
                        ]
                        _ctx_blocks.append(
                            "[سياق GitHub المباشر للحساب المصرّح به — استخدم هذه البيانات الحقيقية في ردك]\n"
                            f"الحساب المتصل: {gh_st.get('login') or gh_st.get('username') or 'connected'} | صلاحية الكتابة: {'مفعّلة' if gh_st.get('write_enabled') else 'قراءة فقط'}\n"
                            f"المستودعات الفعلية ({len(repos)}):\n" + ("\n".join(lines) if lines else "لا توجد مستودعات ظاهرة لهذا التوكن.")
                        )
            except Exception:
                pass

        if _ctx_blocks:
            chat_message = "\n\n".join(_ctx_blocks) + "\n\n[سؤال المستخدم]\n" + payload.message
    result=ai_service.respond(chat_message,session_id,document_id=payload.document_id,document_owner=owner,user_role='admin' if is_unlimited_owner else role,retrieval_mode=payload.retrieval_mode,ai_mode=payload.ai_mode)
    if result.get('status') == 'error':
        raise HTTPException(503, result.get('error_message') or 'تعذر تشغيل وضع الذكاء الاصطناعي المحدد حالياً.')
    add_activity('guest' if not claims else role,'chat',f'message_chars={len(payload.message)}')
    if is_unlimited_owner:
        usage = {'tier': 'owner_unlimited', 'daily_limit': None, 'unlimited': True, 'message': 'حساب المالك: وصول مفتوح وغير محدود.'}
    else:
        usage = {'tier': 'free', 'daily_limit': daily_limit, 'message': 'حد مجاني تجريبي؛ يعاد ضبطه يومياً.'}
    return {**result,'usage':usage}
@router.post('/chat/feedback')
def chat_feedback(payload:ChatFeedback,claims=Depends(get_claims)):
    sid=f"{claims['sub']}:{payload.session_id}"
    fid=add_answer_feedback(sid,payload.message,payload.answer,payload.rating,payload.notes.strip())
    # Keep corrections inside this authenticated user's conversation. Global RAG/knowledge
    # writes would allow one account's private feedback to influence every other account.
    learned=False
    if payload.rating<=2 and len(payload.notes.strip())>=12:
        save_memory(sid, "user_correction", payload.notes.strip(), 0.75)
        learned=True
    add_activity(claims['role'],'chat_feedback',f'rating={payload.rating}')
    return {'id':fid,'saved':True,'learned_correction':learned}

def _conversation_owner(request:Request,claims):
    if claims:
        return str(claims['sub']),str(claims['role'])
    guest_id=request.cookies.get('yemen_ai_guest','')
    if len(guest_id)!=32 or not all(ch in '0123456789abcdef' for ch in guest_id):
        raise HTTPException(401,'لا توجد جلسة زائر صالحة.')
    return 'guest_'+guest_id,'guest'

@router.get('/conversations')
def list_conversations(request:Request,claims=Depends(get_optional_claims)):
    if not claims and not request.cookies.get('yemen_ai_guest'):
        return {'conversations':[]}
    owner,role=_conversation_owner(request,claims)
    prefix=f"{owner}:"
    with connect() as c:
        rows=c.execute("""
            SELECT session_id,MAX(id) AS latest_id,MAX(created_at) AS updated_at,COUNT(*) AS message_count,
            (SELECT content FROM conversations first_message
             WHERE first_message.session_id=conversations.session_id AND first_message.role='user'
             ORDER BY id ASC LIMIT 1) AS title
            FROM conversations
            WHERE substr(session_id,1,?) = ?
            GROUP BY session_id
            ORDER BY latest_id DESC
            LIMIT 60
        """,(len(prefix),prefix)).fetchall()
    items=[]
    for row in rows:
        full_id=row['session_id']
        if not full_id.startswith(prefix):
            continue
        title=(row['title'] or 'محادثة جديدة').strip()
        title=title.split('\n\n',1)[-1] if title.startswith('[تفضيلات المستخدم:') else title
        items.append({'id':full_id[len(prefix):],'title':title[:76] or 'محادثة جديدة','updated_at':row['updated_at'],'message_count':row['message_count']})
    return {'conversations':items}

@router.get('/conversations/{session_id}')
def history(session_id:str,request:Request,claims=Depends(get_optional_claims)):
    if not session_id or len(session_id)>128 or ':' in session_id:
        raise HTTPException(400,'معرّف المحادثة غير صالح.')
    owner,role=_conversation_owner(request,claims)
    return conversation_history(f"{owner}:{session_id}"[:160])

@router.delete('/conversations/{session_id}')
def clear_history(session_id:str,request:Request,claims=Depends(get_optional_claims)):
    if not session_id or len(session_id)>128 or ':' in session_id:
        raise HTTPException(400,'معرّف المحادثة غير صالح.')
    owner,role=_conversation_owner(request,claims)
    sid=f"{owner}:{session_id}"[:160]
    deleted=clear_conversation(sid)
    clear_memories(sid)
    clear_answer_feedback(sid)
    add_activity(role,'conversation_cleared',sid[:120])
    return {'message':'Conversation cleared','deleted':deleted}
@router.get('/seed/status')
def seed_status_api(claims=Depends(require('admin','developer','trainer'))):
    return seed_status()

@router.post('/seed/import')
def seed_import_api(force:bool=False,claims=Depends(require('admin','developer','trainer'))):
    result=import_seed_knowledge(force=force)
    add_activity(claims['role'],'seed_import_requested',str(result))
    return result

@router.get('/export/activities.csv')
def export_activities(claims=Depends(require('admin','developer'))):
    rows=list_activities(10000);out=io.StringIO();w=csv.DictWriter(out,fieldnames=['id','portal','action','details','created_at']);w.writeheader();w.writerows(rows)
    return StreamingResponse(iter([out.getvalue()]),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=activities.csv'})


class ExportContentPayload(BaseModel):
    format: str = 'docx'
    title: str = 'Yemen AI Export'
    content: str = ''


@router.post('/export/content')
def export_content(payload: ExportContentPayload, claims=Depends(get_claims)):
    if len((payload.content or '').encode('utf-8')) > 200 * 1024:
        raise HTTPException(413, 'Export content exceeds 200KB limit')
    from backend.services.export_service import generate_export_bytes
    try:
        data, media_type, filename = generate_export_bytes(payload.format, payload.title, payload.content)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    add_activity(claims['role'], 'export_content', f'format={payload.format}')
    return StreamingResponse(
        io.BytesIO(data),
        media_type=media_type,
        headers={'Content-Disposition': f'attachment; filename={filename}'},
    )


@router.get('/users')
def users(claims=Depends(require('admin'))):
    return list_users()

@router.post('/users')
def user_create(payload:UserCreate,claims=Depends(require('admin'))):
    if payload.role not in VALID_ROLES: raise HTTPException(400,'Invalid role')
    user_id=create_user_safe(payload.username,hash_password(payload.password),payload.role)
    if user_id is None: raise HTTPException(409,'Username already exists')
    add_activity('admin','user_created',payload.username); add_system_event('info','user_created',payload.username)
    return {'id':user_id,'message':'User created successfully'}

@router.patch('/users/{user_id}/role')
def user_role(user_id:int,payload:RoleUpdate,claims=Depends(require('admin'))):
    if payload.role not in VALID_ROLES: raise HTTPException(400,'Invalid role')
    target=get_user_by_id(user_id)
    if not target: raise HTTPException(404,'User not found')
    if target['username']==claims['sub'] and payload.role!='admin': raise HTTPException(400,'Cannot remove your own admin role')
    if not update_user_role(user_id,payload.role): raise HTTPException(404,'User not found')
    add_activity('admin','user_role_updated',target['username']+' -> '+payload.role)
    return {'message':'Role updated'}

@router.delete('/users/{user_id}')
def user_delete(user_id:int,claims=Depends(require('admin'))):
    target=get_user_by_id(user_id)
    if not target: raise HTTPException(404,'User not found')
    if target['username']==claims['sub']: raise HTTPException(400,'Cannot delete your own account')
    if not delete_user(user_id): raise HTTPException(404,'User not found')
    add_activity('admin','user_deleted',target['username']); add_system_event('warning','user_deleted',target['username'])
    return {'message':'User deleted'}

@router.get('/settings')
def settings(claims=Depends(require('admin','developer'))):
    return {'items':list_settings(),'defaults':{'app_name':'Yemen AI','maintenance_mode':False}}

@router.put('/settings/{key}')
def setting_update(key:str,payload:SettingUpdate,claims=Depends(require('admin'))):
    if not key.replace('_','').replace('-','').isalnum() or len(key)>64: raise HTTPException(400,'Invalid setting key')
    set_setting(key,payload.value); add_activity('admin','setting_updated',key)
    return {'message':'Setting saved','key':key,'value':payload.value}

@router.get('/system/events')
def system_events(claims=Depends(require('admin','developer'))):
    return list_system_events()


class StudyCourseCreate(BaseModel):
    subject: str = Field(min_length=2, max_length=120)
    title: str = Field(min_length=2, max_length=200)
    content: str = Field(min_length=5, max_length=50000)


@router.get('/study/courses')
def get_study_courses(subject: str | None = None, claims=Depends(get_claims)):
    return {'courses': list_study_courses(subject)}


@router.post('/study/courses')
def create_study_course(payload: StudyCourseCreate, claims=Depends(require('admin', 'developer', 'trainer'))):
    cid = add_study_course(payload.subject.strip(), payload.title.strip(), payload.content.strip(), claims['sub'])
    ai_service.intelligence.rag.store.add(
        f"[{payload.subject}] {payload.title}: {payload.content}",
        {'source': f'course:{payload.subject}', 'course_id': cid, 'title': payload.title, 'owner_scope': 'public'},
    )
    ai_service.intelligence.graph.ingest_text(payload.content, source_ref=f'course:{cid}')
    add_activity(claims['role'], 'study_course_added', f'{payload.subject}:{payload.title}')
    return {'id': cid, 'status': 'indexed', 'subject': payload.subject, 'title': payload.title}
