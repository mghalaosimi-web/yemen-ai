import base64
import json
from fastapi.testclient import TestClient

from app.main import app
from app.services.auth_service import create_token


client = TestClient(app)


def _auth_cookies(username: str = 'admin', role: str = 'admin', extra: dict | None = None):
    token = create_token(username, role, **(extra or {}))
    return {'yemen_ai_token': token}


def test_cybersecurity_gate_blocks_non_subscribers():
    r_unauth = client.get('/cybersecurity', follow_redirects=False)
    assert r_unauth.status_code in (302, 303, 307)
    assert '/login' in r_unauth.headers.get('location', '')

    r_api_unauth = client.get('/api/cyber/overview')
    assert r_api_unauth.status_code == 401

    user_cookies = _auth_cookies('unsubscribed_user', 'user')
    r_user_page = client.get('/cybersecurity', cookies=user_cookies, follow_redirects=False)
    assert r_user_page.status_code in (302, 303, 307)
    assert 'cyber_sub=required' in r_user_page.headers.get('location', '')

    r_user_api = client.get('/api/cyber/overview', cookies=user_cookies)
    assert r_user_api.status_code == 403

    r_status = client.get('/api/cyber/access-status', cookies=user_cookies)
    assert r_status.status_code == 200
    st = r_status.json()
    assert st['has_access'] is False
    assert st['price_usd'] == 9.65

    r_asst = client.get('/assistant')
    assert r_asst.status_code == 200
    assert 'data-nav="cyber"' in r_asst.text


def test_cybersecurity_subscription_lifecycle_and_isolation():
    owner_cookies = _auth_cookies('owner_admin', 'admin')
    student_cookies = _auth_cookies('cyber_student', 'user')

    # Grant subscription by owner
    r_grant = client.post(
        '/api/cyber/subscriptions',
        cookies=owner_cookies,
        json={'username': 'cyber_student', 'plan': 'pro', 'notes': 'Cohort 1'},
    )
    assert r_grant.status_code == 200
    assert r_grant.json()['subscription']['status'] == 'active'

    # Subscriber cannot grant subscriptions to others
    assert client.post(
        '/api/cyber/subscriptions',
        cookies=student_cookies,
        json={'username': 'other', 'plan': 'pro'},
    ).status_code == 403

    # Subscriber can now open /cybersecurity and /api/cyber/overview
    r_page = client.get('/cybersecurity', cookies=student_cookies)
    assert r_page.status_code == 200
    assert 'cyber-platform-runtime.js' in r_page.text

    r_ov = client.get('/api/cyber/overview', cookies=student_cookies)
    assert r_ov.status_code == 200
    ov = r_ov.json()
    assert ov['is_owner'] is False
    assert ov['subscription']['plan'] == 'pro'
    assert len(ov['modules']) >= 6
    assert len(ov['labs']) >= 6

    # Subscriber updates their own module progress
    mod_id = ov['modules'][0]['id']
    assert client.patch(
        f'/api/cyber/modules/{mod_id}',
        cookies=student_cookies,
        json={'status': 'completed', 'progress': 100},
    ).status_code == 200

    # Revoke subscription and verify immediate block
    assert client.delete('/api/cyber/subscriptions/cyber_student', cookies=owner_cookies).status_code == 200
    assert client.get('/api/cyber/overview', cookies=student_cookies).status_code == 403


def test_cybersecurity_real_workbench_tools_and_mentor():
    owner_cookies = _auth_cookies('owner_admin', 'admin')

    # 1. HTTP Headers Auditor (raw mode)
    r_hdr = client.post(
        '/api/cyber/tools/headers',
        cookies=owner_cookies,
        json={'raw_headers': 'Server: nginx/1.18\nStrict-Transport-Security: max-age=31536000\nSet-Cookie: sid=123'},
    )
    assert r_hdr.status_code == 200
    hdr_data = r_hdr.json()
    assert hdr_data['score'] == 18
    assert len(hdr_data['missing']) == 5
    assert any('HttpOnly' in w for w in hdr_data['warnings'])

    # 2. Security Log Analyzer
    sample_log = (
        '203.0.113.45 - - "GET /items?id=1 UNION SELECT password FROM users HTTP/1.1" 500\n'
        '203.0.113.45 - - "GET /search?q=<script>alert(1)</script> HTTP/1.1" 200\n'
        '198.51.100.9 - - "GET /../../etc/passwd HTTP/1.1" 403'
    )
    r_log = client.post('/api/cyber/tools/logs', cookies=owner_cookies, json={'log_text': sample_log})
    assert r_log.status_code == 200
    log_data = r_log.json()
    assert log_data['total_alerts'] >= 3
    assert 'SQL Injection (SQLi)' in log_data['attack_summary']
    assert any('T1190' in t for t in log_data['mitre_techniques'])
    assert any('203.0.113.45' in rule for rule in log_data['suggested_firewall_rules'])

    # 3. JWT Inspector (detects alg=none & missing exp)
    h = base64.urlsafe_b64encode(json.dumps({'alg': 'none', 'typ': 'JWT'}).encode()).decode().rstrip('=')
    p = base64.urlsafe_b64encode(json.dumps({'sub': 'alice', 'password': '123'}).encode()).decode().rstrip('=')
    r_jwt = client.post('/api/cyber/tools/jwt', cookies=owner_cookies, json={'token': f'{h}.{p}.sig'})
    assert r_jwt.status_code == 200
    issues_txt = ' '.join(i['issue'] for i in r_jwt.json()['issues'])
    assert 'alg=none' in issues_txt
    assert 'exp' in issues_txt

    # 4. Password Evaluator
    r_pwd = client.post('/api/cyber/tools/password', cookies=owner_cookies, json={'password': 'admin1234'})
    assert r_pwd.status_code == 200
    assert r_pwd.json()['entropy_bits'] > 0
    assert r_pwd.json()['warnings']

    # 5. Cyber AI Mentor with MITRE/OWASP grounding
    r_chat = client.post(
        '/api/cyber/chat',
        cookies=owner_cookies,
        json={'message': 'اشرح لي ثغرة SQL Injection وكيفية إصلاحها', 'ai_mode': 'fast', 'use_live_sources': True},
    )
    assert r_chat.status_code == 200
    chat_data = r_chat.json()
    assert chat_data['reply']
    assert any('SQL Injection' in s['title'] for s in chat_data['sources'])


def test_cybersecurity_production_owner_email_enforced(monkeypatch):
    import app.api.cybersecurity as cyber_mod

    monkeypatch.setattr(cyber_mod, 'ENVIRONMENT', 'production')
    monkeypatch.setattr(cyber_mod, 'OWNER_ADMIN_EMAIL', 'm.gh.alaosimi@gmail.com')

    other_admin = _auth_cookies('other_admin', 'admin', {'auth_provider': 'google', 'email': 'someone@example.com'})
    assert client.get('/api/cyber/overview', cookies=other_admin).status_code == 403

    real_owner = _auth_cookies('owner', 'admin', {'auth_provider': 'google', 'email': 'm.gh.alaosimi@gmail.com'})
    assert client.get('/api/cyber/overview', cookies=real_owner).status_code == 200


def test_owner_email_has_unlimited_access():
    owner_cookies = _auth_cookies('m.gh.alaosimi@gmail.com', 'admin', {'auth_provider': 'google', 'email': 'm.gh.alaosimi@gmail.com'})
    r = client.post('/api/chat', cookies=owner_cookies, json={'message': 'مرحباً', 'session_id': 'owner-unlimited'})
    assert r.status_code == 200
    usage = r.json().get('usage', {})
    assert usage.get('tier') == 'owner_unlimited'
    assert usage.get('unlimited') is True
    assert usage.get('daily_limit') is None
