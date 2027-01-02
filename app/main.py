from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import base64
import gzip
import os
from urllib.parse import urlencode
import uuid
from app.data.database import initialize_database, ensure_demo_users, ensure_bootstrap_admin
from app.services.auth_service import hash_password, verify_password, decode_token
from app.api.routes import router
from app.api.notifications import router as notifications_router
from app.api.developer import router as developer_router
from app.api.cybersecurity import router as cybersecurity_router
from app.api.animation import router as animation_router
from app.api.github_repo import router as github_router
from app.api.capabilities import router as capabilities_router
from app.api.providers import providers_router
from app.api.agent import agent_router
from backend.api.intelligence import router as intelligence_router
from backend.api.training import router as training_router, ensure_auto_training_started
from backend.api.models import router as models_router
from backend.api.graph import router as graph_router
from backend.api.sources import router as sources_router
from backend.api.tools import router as tools_router
from backend.services.source_registry import ensure_schema as ensure_source_schema
from app.core.config import APP_VERSION, ENVIRONMENT, CORS_ORIGINS

BASE = Path(__file__).resolve().parent
STATIC = BASE / 'static'


def _assistant_template_response():
    # The owner-approved HTML is the canonical assistant UI. Keep the original
    # markup/styles/assets intact; apply only the runtime/API integration adapter.
    reference = BASE.parent / 'reference' / 'yemen-ai.html'
    if not reference.is_file():
        return FileResponse(STATIC / '03-ai-assistant.html')
    try:
        html = reference.read_text(encoding='utf-8')
        # The source template has a demo transcription fallback. Never fabricate
        # spoken words when browser speech recognition is unavailable.
        html = html.replace(
            "if (!SR) { startSimDictation(); return; }",
            "if (!SR) { showToast(state.lang === 'ar' ? 'التعرف الصوتي غير مدعوم في هذا المتصفح.' : 'Speech recognition is not supported in this browser.', 'error'); closeVoiceBar(false); return; }"
        )
        html = html.replace(
            "catch (e) {\n          startSimDictation();\n        }",
            "catch (e) {\n          showToast(state.lang === 'ar' ? 'تعذر بدء التعرف الصوتي.' : 'Could not start speech recognition.', 'error');\n          closeVoiceBar(false);\n        }"
        )
        template_dir = BASE / 'templates'
        auth_patch = template_dir / 'yemen-ai-production-auth.js'
        if auth_patch.is_file():
            auth_js = auth_patch.read_text(encoding='utf-8').strip()
            auth_start = html.find('function renderAuthView(view) {')
            auth_end = html.find('/* =====================================================================' + chr(10) + '         11. EVENT LISTENERS', auth_start)
            if auth_start >= 0 and auth_end > auth_start:
                html = html[:auth_start] + auth_js + chr(10) + '      ' + html[auth_end:]
        # Preserve the actual File object for authenticated document ingestion.
        html = html.replace(
            "state.attachedFile = { name: f.name, ext: getExt(f.name), size: f.size };",
            "state.attachedFile = { name: f.name, ext: getExt(f.name), size: f.size, rawFile: f };"
        )
        if 'window.__YAI_BRIDGE' in html:
            unified_tag = '<script src="/static/js/yemen-ai-unified-runtime.js" defer></script>'
            if '</body>' in html and 'yemen-ai-unified-runtime.js' not in html:
                html = html.replace('</body>', unified_tag + '\n</body>', 1)
        else:
            adapter = STATIC / 'js' / 'yemen-ai-production-integration.js'
            if adapter.is_file():
                integration = adapter.read_text(encoding='utf-8').strip()
                marker = '      function init() {'
                if marker in html:
                    html = html.replace(marker, integration + chr(10) + marker, 1)
        pwa_head = (
            '  <meta name="theme-color" content="#000000" />\n'
            '  <meta name="mobile-web-app-capable" content="yes" />\n'
            '  <meta name="apple-mobile-web-app-capable" content="yes" />\n'
            '  <meta name="apple-mobile-web-app-title" content="Yemen AI" />\n'
            '  <link rel="manifest" href="/manifest.webmanifest" />\n'
            '  <link rel="icon" type="image/png" sizes="192x192" href="/static/pwa/icons/yemen-ai-192.png" />\n'
            '  <link rel="apple-touch-icon" href="/static/pwa/icons/yemen-ai-192.png" />'
        )
        pwa_registration = (
            '<script>if ("serviceWorker" in navigator && window.isSecureContext) {'
            'window.addEventListener("load", function () {'
            'navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(function () {});'
            '});}</script>'
        )
        if "</head>" in html and 'rel="manifest"' not in html:
            html = html.replace("</head>", pwa_head + "\n</head>", 1)
        if "</body>" in html and 'serviceWorker.register("/sw.js"' not in html:
            html = html.replace("</body>", pwa_registration + "\n</body>", 1)
        return HTMLResponse(content=html, headers={'Cache-Control': 'no-store'})
    except (OSError, UnicodeDecodeError):
        return FileResponse(STATIC / '03-ai-assistant.html')

# ── Database & users ──────────────────────────────────────────────────────────
initialize_database()
ensure_source_schema()
if ENVIRONMENT != 'production':
    ensure_demo_users(
        hash_password('YemenAI2026!'),
        repair_existing=(ENVIRONMENT == 'development'),
        verify_fn=lambda h: verify_password('YemenAI2026!', h),
    )
else:
    _boot_user = os.getenv('YEMEN_AI_BOOTSTRAP_ADMIN_USER', '').strip()
    _boot_pass = os.getenv('YEMEN_AI_BOOTSTRAP_ADMIN_PASSWORD', '')
    if _boot_user and len(_boot_pass) >= 12:
        ensure_bootstrap_admin(_boot_user, hash_password(_boot_pass))

# ── Canonical IntelligenceService singleton ───────────────────────────────────
# Import the singleton here so it is created exactly once during startup.
# All routes will retrieve it via get_intelligence().
from app.services.intelligence_provider import get_intelligence  # noqa: E402
_intelligence = get_intelligence()  # warm up the singleton

# ── Seed knowledge ────────────────────────────────────────────────────────────
# Runs after the singleton exists so imported chunks are immediately live.
from app.services.seed_importer import import_seed_knowledge  # noqa: E402
import_seed_knowledge()
ensure_auto_training_started()

# ── FastAPI application ───────────────────────────────────────────────────────
_enable_docs = ENVIRONMENT != 'production' or os.getenv('YEMEN_AI_ENABLE_DOCS', '').lower() == 'true'
app = FastAPI(
    title='Yemen AI',
    version=APP_VERSION,
    description='Yemen AI intelligent platform',
    docs_url='/docs' if _enable_docs else None,
    redoc_url='/redoc' if _enable_docs else None,
    openapi_url='/openapi.json' if _enable_docs else None,
)
if CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
        allow_headers=['Authorization', 'Content-Type'],
    )
app.include_router(router)
app.include_router(notifications_router)
app.include_router(developer_router)
app.include_router(cybersecurity_router)
app.include_router(animation_router)
app.include_router(github_router)
app.include_router(capabilities_router)
app.include_router(intelligence_router)
app.include_router(training_router)
app.include_router(models_router)
app.include_router(graph_router)
app.include_router(sources_router)
app.include_router(tools_router)
app.include_router(providers_router)
app.include_router(agent_router)
app.mount('/static', StaticFiles(directory=STATIC), name='static')


import re as _re
import time as _time

_REQUEST_ID_RE = _re.compile(r'[A-Za-z0-9_-]{6,64}')


def _resolve_request_id(request: Request) -> str:
    existing = getattr(request.state, 'request_id', None)
    if existing:
        return existing
    incoming_id = request.headers.get('X-Request-ID', '').strip()
    req_id = incoming_id if _REQUEST_ID_RE.fullmatch(incoming_id) else uuid.uuid4().hex[:12]
    request.state.request_id = req_id
    return req_id


@app.middleware('http')
async def security_and_observability_middleware(request: Request, call_next):
    req_id = _resolve_request_id(request)
    start = _time.perf_counter()
    response = await call_next(request)
    elapsed_ms = round((_time.perf_counter() - start) * 1000.0, 2)
    response.headers.setdefault('X-Request-ID', req_id)
    response.headers.setdefault('X-Process-Time-Ms', str(elapsed_ms))
    return response


@app.exception_handler(HTTPException)
async def http_error_envelope(request: Request, exc: HTTPException):
    req_id = getattr(request.state, 'request_id', None) or uuid.uuid4().hex[:12]
    return JSONResponse(
        status_code=exc.status_code,
        content={
            'detail': exc.detail,
            'error': {'code': f'HTTP_{exc.status_code}', 'message': str(exc.detail), 'request_id': req_id},
        },
        headers=getattr(exc, 'headers', None) or {},
    )


@app.exception_handler(Exception)
async def unhandled_error_envelope(request: Request, exc: Exception):
    req_id = getattr(request.state, 'request_id', None) or uuid.uuid4().hex[:12]
    return JSONResponse(
        status_code=500,
        content={
            'detail': 'Internal server error',
            'error': {'code': 'INTERNAL_ERROR', 'message': 'Internal server error', 'request_id': req_id},
        },
    )


PORTALS = {
    '/training': {'admin', 'developer', 'trainer'},
    '/developer': {'admin', 'developer'},
    '/user': {'admin', 'developer', 'trainer', 'user'},
    '/dashboard': {'admin', 'developer'},
    '/student': {'admin', 'developer', 'trainer', 'user'},
    '/knowledge': {'admin', 'developer', 'trainer'},
    '/administration': {'admin'},
    '/cybersecurity': {'admin', 'developer', 'trainer', 'user'},
    '/operations': {'admin', 'developer'},
    # Protect direct requests to portal HTML files under the mounted static directory.
    '/static/02-student-portal.html': {'admin', 'developer', 'trainer', 'user'},
    '/static/04-training-knowledge.html': {'admin', 'developer', 'trainer'},
    '/static/05-administration.html': {'admin'},
    '/static/cybersecurity.html': {'admin', 'developer', 'trainer', 'user'},
    '/static/06-developer-operations.html': {'admin', 'developer'},
    '/static/user.html': {'admin', 'developer', 'trainer', 'user'},
    '/static/training.html': {'admin', 'developer', 'trainer'},
    '/static/developer.html': {'admin', 'developer'},
    '/static/dashboard.html': {'admin', 'developer'},
}


ADMIN_PORTAL_PATHS = {'/administration', '/static/05-administration.html'}
CYBER_PORTAL_PATHS = {'/cybersecurity', '/static/cybersecurity.html'}
OWNER_ADMIN_EMAIL = (os.getenv('YEMEN_AI_ADMIN_EMAIL') or 'm.gh.alaosimi@gmail.com').strip().lower()


def _is_authorized_admin_claims(claims: dict) -> bool:
    if claims.get('role') != 'admin':
        return False
    if ENVIRONMENT == 'production':
        return (
            claims.get('auth_provider') == 'google'
            and str(claims.get('email') or '').strip().lower() == OWNER_ADMIN_EMAIL
        )
    return True


@app.middleware('http')
async def portal_gate(request: Request, call_next):
    req_id = _resolve_request_id(request)
    path = request.url.path
    response = None
    if path in PORTALS:
        is_admin_portal = path in ADMIN_PORTAL_PATHS
        is_cyber_portal = path in CYBER_PORTAL_PATHS
        login_base = '/admin-login' if is_admin_portal else '/login'
        token = request.cookies.get('yemen_ai_token')
        if not token:
            response = RedirectResponse(login_base + '?' + urlencode({'next': path}), status_code=303)
        else:
            try:
                claims = decode_token(token)
            except Exception:
                response = RedirectResponse(login_base + '?' + urlencode({'next': path}), status_code=303)
            else:
                if is_admin_portal:
                    authorized = _is_authorized_admin_claims(claims)
                elif is_cyber_portal:
                    from app.data.database import get_cyber_subscription
                    authorized = _is_authorized_admin_claims(claims) or bool(
                        get_cyber_subscription(str(claims.get('sub') or ''))
                    )
                else:
                    authorized = claims.get('role') in PORTALS[path]
                if not authorized:
                    response = RedirectResponse('/?denied=1' + ('&cyber_sub=required' if is_cyber_portal else ''), status_code=303)
    if response is None:
        response = await call_next(request)
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'DENY')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    response.headers.setdefault('Permissions-Policy', 'camera=(self), microphone=(self), geolocation=()')
    response.headers.setdefault('X-Request-ID', req_id)
    return response


@app.middleware('http')
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'DENY')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    response.headers.setdefault('Permissions-Policy', 'camera=(self), microphone=(self), geolocation=()')
    forwarded_proto = request.headers.get('x-forwarded-proto', '').split(',')[0].strip().lower()
    if ENVIRONMENT == 'production' and (request.url.scheme == 'https' or forwarded_proto == 'https'):
        response.headers.setdefault('Strict-Transport-Security', 'max-age=31536000; includeSubDomains')
    return response


@app.get('/favicon.ico')
def favicon():
    return FileResponse(STATIC / 'favicon.svg', media_type='image/svg+xml')


@app.get('/manifest.webmanifest')
def pwa_manifest():
    return FileResponse(
        STATIC / 'pwa' / 'manifest.webmanifest',
        media_type='application/manifest+json',
        headers={'Cache-Control': 'public, max-age=3600'},
    )


@app.get('/sw.js')
def pwa_service_worker():
    return FileResponse(
        STATIC / 'pwa' / 'sw.js',
        media_type='application/javascript',
        headers={'Cache-Control': 'no-cache', 'Service-Worker-Allowed': '/'},
    )


def _auth_entry_response(request: Request):
    """Show the public sign-in portal to guests and route live authenticated users by role."""
    token = request.cookies.get('yemen_ai_token')
    stale_cookie = False
    if token:
        try:
            from app.services.auth_service import resolve_live_user_claims, refresh_persistent_session_if_needed
            claims = decode_token(token)
            live_claims = resolve_live_user_claims(claims)
            if live_claims:
                role_home = {
                    'admin': '/administration',
                    'developer': '/operations',
                    'trainer': '/knowledge',
                    'user': '/assistant',
                }
                destination = role_home.get(live_claims.get('role'))
                view_as = request.query_params.get('view_as')
                if live_claims.get('role') == 'admin' and view_as in {'user_free', 'user_sub'}:
                    destination = f'/assistant?view_as={view_as}'
                if destination:
                    redirect = RedirectResponse(destination, status_code=303)
                    refresh_persistent_session_if_needed(redirect, live_claims)
                    return redirect
            else:
                stale_cookie = True
        except Exception:
            # Invalid or expired cookies must never bypass the sign-in screen.
            stale_cookie = True
    response = FileResponse(
        STATIC / '01-public-auth.html',
        headers={'Cache-Control': 'no-store'},
    )
    if stale_cookie:
        from app.core.config import COOKIE_SECURE
        response.delete_cookie('yemen_ai_token', path='/', httponly=True, samesite='lax', secure=COOKIE_SECURE)
    return response


@app.get('/')
def home(request: Request):
    return _auth_entry_response(request)


@app.get('/login')
def login_page(request: Request):
    return _auth_entry_response(request)


@app.get('/admin-login')
def admin_login_page(request: Request):
    token = request.cookies.get('yemen_ai_token')
    if token:
        try:
            claims = decode_token(token)
            if _is_authorized_admin_claims(claims):
                return RedirectResponse('/administration', status_code=303)
        except Exception:
            pass
    return FileResponse(STATIC / 'admin-login.html', headers={'Cache-Control': 'no-store'})


@app.get('/training')
def training():
    return FileResponse(STATIC / 'training.html')


@app.get('/developer')
def developer():
    return FileResponse(STATIC / 'developer.html')


@app.get('/user')
def user():
    return FileResponse(STATIC / 'user.html')


@app.get('/dashboard')
def dashboard_page():
    return FileResponse(STATIC / 'dashboard.html')


@app.get('/student')
def student_portal():
    return FileResponse(STATIC / '02-student-portal.html')

@app.get('/assistant')
def assistant_portal():
    return _assistant_template_response()

@app.get('/knowledge')
def knowledge_portal():
    return FileResponse(STATIC / '04-training-knowledge.html')

@app.get('/administration')
def administration_portal():
    return FileResponse(STATIC / '05-administration.html')

@app.get('/cybersecurity')
def cybersecurity_portal():
    return FileResponse(STATIC / 'cybersecurity.html')

@app.get('/operations')
def operations_portal():
    return FileResponse(STATIC / '06-developer-operations.html')

@app.get('/animation')
def animation_studio_portal():
    return FileResponse(STATIC / 'animation.html')

@app.get('/github')
def github_workspace_portal():
    return FileResponse(STATIC / 'github-workspace.html')

@app.get('/privacy')
def privacy_page():
    return FileResponse(STATIC / 'privacy.html')

@app.get('/terms')
def terms_page():
    return FileResponse(STATIC / 'terms.html')
