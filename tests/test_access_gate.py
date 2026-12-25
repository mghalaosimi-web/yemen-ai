from fastapi.testclient import TestClient
from app.main import app
c=TestClient(app)
def test_direct_portal_redirects_without_login():
    r=c.get('/training',follow_redirects=False); assert r.status_code in (302,303,307)
def test_login_sets_cookie_and_allows_user_portal():
    r=c.post('/api/auth/login',json={'username':'user','password':'YemenAI2026!'}); assert r.status_code==200
    r=c.get('/user'); assert r.status_code==200
def test_user_denied_developer_portal():
    c.post('/api/auth/login',json={'username':'user','password':'YemenAI2026!'})
    r=c.get('/developer',follow_redirects=False); assert r.status_code in (302,303,307)
def test_logout_removes_access():
    c.post('/api/auth/login',json={'username':'trainer','password':'YemenAI2026!'})
    c.post('/api/auth/logout'); r=c.get('/training',follow_redirects=False); assert r.status_code in (302,303,307)

def test_unauthenticated_portal_redirects_to_login_with_return_path():
    from urllib.parse import parse_qs, urlparse

    r = c.get('/training', follow_redirects=False)
    location = urlparse(r.headers['location'])
    assert location.path == '/login'
    assert parse_qs(location.query).get('next') == ['/training']


def test_security_headers_are_present_on_portal_responses():
    r = c.get('/training', follow_redirects=False)
    assert r.headers['x-content-type-options'] == 'nosniff'
    assert r.headers['x-frame-options'] == 'DENY'
    assert r.headers['referrer-policy'] == 'strict-origin-when-cross-origin'
    assert 'microphone=(self)' in r.headers['permissions-policy']
