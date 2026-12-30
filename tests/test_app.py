from fastapi.testclient import TestClient
from app.main import app
client=TestClient(app)
def login(role='admin'):
    r=client.post('/api/auth/login',json={'username':role,'password':'YemenAI2026!'});assert r.status_code==200;return r

def test_health():assert client.get('/api/health').status_code==200
def test_chat_is_available_to_guests(monkeypatch):
    from app.api import routes
    monkeypatch.setattr(routes.ai_service,'respond',lambda *a,**k:{'reply':'مرحباً من Yemen AI'})
    guest=TestClient(__import__('app.main',fromlist=['app']).app)
    r=guest.post('/api/chat',json={'message':'مرحبا','session_id':'guest-test'})
    assert r.status_code==200 and r.json()['reply']=='مرحباً من Yemen AI'
    assert r.json()['usage']['tier']=='free'
def test_chat_authenticated():login('user');r=client.post('/api/chat',json={'message':'مرحبا','session_id':'test'});assert r.status_code==200 and 'reply' in r.json()
def test_knowledge_requires_role():
    client.post('/api/auth/logout');assert client.post('/api/knowledge',json={'title':'اليمن','content':'بلد عربي'}).status_code==401
def test_knowledge_authenticated():login('developer');assert client.post('/api/knowledge',json={'title':'اليمن','content':'بلد عربي','source':'test'}).status_code==200
def test_dashboard_role_gate():
    client.post('/api/auth/logout');login('user');assert client.get('/api/dashboard').status_code==403
    client.post('/api/auth/logout');login('admin');assert client.get('/api/dashboard').status_code==200
def test_export_role_gate():
    client.post('/api/auth/logout');login('user');assert client.get('/api/export/activities.csv').status_code==403
    client.post('/api/auth/logout');login('admin');assert client.get('/api/export/activities.csv').status_code==200


def test_static_portals_require_role():
    client.post('/api/auth/logout')
    assert client.get('/static/05-administration.html', follow_redirects=False).status_code == 303
    login('user')
    assert client.get('/static/05-administration.html', follow_redirects=False).status_code == 303
    client.post('/api/auth/logout')
    login('admin')
    assert client.get('/static/05-administration.html').status_code == 200


def test_admin_portal_uses_dedicated_login_gate():
    client.post('/api/auth/logout')
    gate = client.get('/admin-login')
    assert gate.status_code == 200
    assert 'adminGoogleLoginBtn' in gate.text
    assert 'type="password"' not in gate.text

    unauth_resp = client.get('/administration', follow_redirects=False)
    assert unauth_resp.status_code == 303
    assert unauth_resp.headers['location'].startswith('/admin-login?')

    login('user')
    non_admin_resp = client.get('/administration', follow_redirects=False)
    assert non_admin_resp.status_code == 303
    assert non_admin_resp.headers['location'].startswith('/?denied=1')

    client.post('/api/auth/logout')
    login('admin')
    already_admin = client.get('/admin-login', follow_redirects=False)
    assert already_admin.status_code == 303
    assert already_admin.headers['location'] == '/administration'


def test_owner_google_email_receives_admin_role():
    from app.data.database import get_or_create_google_user
    owner = get_or_create_google_user('sub-owner-1', 'm.gh.alaosimi@gmail.com', 'Owner')
    other = get_or_create_google_user('sub-other-1', 'someone@example.com', 'Visitor')
    assert owner['role'] == 'admin'
    assert other['role'] == 'user'


def test_admin_overview_and_announcement_endpoints():
    client.post('/api/auth/logout')
    login('user')
    assert client.get('/api/admin/overview').status_code == 403
    assert client.post('/api/admin/announcement', json={'value': 'test'}).status_code == 403

    client.post('/api/auth/logout')
    login('admin')
    ann = client.post('/api/admin/announcement', json={'value': 'مرحباً بكم في التحديث الجديد'})
    assert ann.status_code == 200
    assert ann.json()['announcement'] == 'مرحباً بكم في التحديث الجديد'

    ov = client.get('/api/admin/overview')
    assert ov.status_code == 200
    body = ov.json()
    assert 'counts' in body and len(body['activity_7d']) == 7
    assert body['announcement'] == 'مرحباً بكم في التحديث الجديد'

