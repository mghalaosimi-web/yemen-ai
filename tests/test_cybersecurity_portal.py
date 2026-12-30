from fastapi.testclient import TestClient

from app.main import app
from app.services.auth_service import create_token


client = TestClient(app)


def _auth_cookies(username: str = 'admin', role: str = 'admin', extra: dict | None = None):
    token = create_token(username, role, **(extra or {}))
    return {'yemen_ai_token': token}


def test_cybersecurity_gate_blocks_non_owners():
    # Unauthenticated page request redirects to /admin-login
    r_unauth = client.get('/cybersecurity', follow_redirects=False)
    assert r_unauth.status_code in (302, 303, 307)
    assert '/admin-login' in r_unauth.headers.get('location', '')

    # Unauthenticated API request returns 401
    r_api_unauth = client.get('/api/cyber/overview')
    assert r_api_unauth.status_code == 401

    # Regular user / student is forbidden
    user_cookies = _auth_cookies('student_demo', 'user')
    r_user_page = client.get('/cybersecurity', cookies=user_cookies, follow_redirects=False)
    assert r_user_page.status_code in (302, 303, 307)
    assert 'denied=1' in r_user_page.headers.get('location', '')

    r_user_api = client.get('/api/cyber/overview', cookies=user_cookies)
    assert r_user_api.status_code == 403


def test_cybersecurity_owner_workflow_and_mentor():
    admin_cookies = _auth_cookies('owner_admin', 'admin')

    # Page loads for owner
    r_page = client.get('/cybersecurity', cookies=admin_cookies)
    assert r_page.status_code == 200
    assert 'تخصص الأمن السيبراني' in r_page.text

    # Overview returns seeded modules and labs
    r_ov = client.get('/api/cyber/overview', cookies=admin_cookies)
    assert r_ov.status_code == 200
    data = r_ov.json()
    assert len(data['modules']) >= 6
    assert len(data['labs']) >= 6

    # Create a private note and private knowledge item
    r_note = client.post(
        '/api/cyber/notes',
        cookies=admin_cookies,
        json={'title': 'Nmap Quick Flags', 'tag': 'Commands', 'content': 'nmap -sV -sC -Pn target_lab'},
    )
    assert r_note.status_code == 200
    note_id = r_note.json()['id']

    r_know = client.post(
        '/api/cyber/knowledge',
        cookies=admin_cookies,
        json={
            'title': 'OWASP SQLi Prevention',
            'content': 'Always use parameterized queries in sqlite3 and psycopg2 to prevent SQL injection.',
            'source_type': 'note',
        },
    )
    assert r_know.status_code == 200
    know_id = r_know.json()['id']

    # Update first module progress
    mod_id = data['modules'][0]['id']
    r_mod = client.patch(
        f'/api/cyber/modules/{mod_id}',
        cookies=admin_cookies,
        json={'status': 'completed', 'progress': 100},
    )
    assert r_mod.status_code == 200

    # Update first lab writeup
    lab_id = data['labs'][0]['id']
    r_lab = client.patch(
        f'/api/cyber/labs/{lab_id}',
        cookies=admin_cookies,
        json={'status': 'solved', 'writeup': 'Scanned local lab ports 22, 80, 443 cleanly.'},
    )
    assert r_lab.status_code == 200

    # Cyber AI Mentor chat uses private context & persists history
    r_chat = client.post(
        '/api/cyber/chat',
        cookies=admin_cookies,
        json={'message': 'كيف أمنع SQL injection حسب ملاحظاتي؟', 'ai_mode': 'fast', 'session_id': 'test-cyber'},
    )
    assert r_chat.status_code == 200
    chat_data = r_chat.json()
    assert chat_data['reply']
    assert any('OWASP SQLi Prevention' in s['title'] for s in chat_data['sources'])

    r_hist = client.get('/api/cyber/chat/history?session_id=test-cyber', cookies=admin_cookies)
    assert r_hist.status_code == 200
    assert len(r_hist.json()['messages']) >= 2

    # Cleanup created note and knowledge
    assert client.delete(f'/api/cyber/notes/{note_id}', cookies=admin_cookies).status_code == 200
    assert client.delete(f'/api/cyber/knowledge/{know_id}', cookies=admin_cookies).status_code == 200


def test_cybersecurity_production_owner_email_enforced(monkeypatch):
    import app.api.cybersecurity as cyber_mod

    monkeypatch.setattr(cyber_mod, 'ENVIRONMENT', 'production')
    monkeypatch.setattr(cyber_mod, 'OWNER_ADMIN_EMAIL', 'm.gh.alaosimi@gmail.com')

    other_admin = _auth_cookies('other_admin', 'admin', {'auth_provider': 'google', 'email': 'someone@example.com'})
    assert client.get('/api/cyber/overview', cookies=other_admin).status_code == 403

    real_owner = _auth_cookies('owner', 'admin', {'auth_provider': 'google', 'email': 'm.gh.alaosimi@gmail.com'})
    assert client.get('/api/cyber/overview', cookies=real_owner).status_code == 200
