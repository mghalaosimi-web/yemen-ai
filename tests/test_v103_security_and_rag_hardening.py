import io
import uuid
from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app
from app.services.auth_service import hash_password, verify_password, _LEGACY_SALT
import hashlib


client = TestClient(app)


def _login(username: str, password: str = "YemenAI2026!") -> dict:
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_per_user_random_salt_and_legacy_compat():
    h1 = hash_password("StrongPass!123")
    h2 = hash_password("StrongPass!123")
    assert h1.startswith("pbkdf2_sha256$")
    assert h1 != h2, "Same password must produce distinct salted hashes"
    assert verify_password("StrongPass!123", h1)
    assert verify_password("StrongPass!123", h2)
    assert not verify_password("WrongPass", h1)

    legacy = hashlib.pbkdf2_hmac("sha256", b"LegacyPass!", _LEGACY_SALT, 200000).hex()
    assert verify_password("LegacyPass!", legacy)


def test_logout_revokes_bearer_token():
    headers = _login("user")
    r_me = client.get("/api/auth/me", headers=headers)
    assert r_me.status_code == 200

    r_out = client.post("/api/auth/logout", headers=headers)
    assert r_out.status_code == 200

    r_after = client.get("/api/auth/me", headers=headers)
    assert r_after.status_code == 401


def test_intelligence_memory_idor_blocked():
    admin_h = _login("admin")
    user_h = _login("user")
    sid = f"sec_{uuid.uuid4().hex[:8]}"

    r_chat = client.post(
        "/api/intelligence/chat",
        json={"message": "مرحبا هذه جلسة خاصة بالمدير فقط", "session_id": sid},
        headers=admin_h,
    )
    assert r_chat.status_code == 200

    # User trying to read admin's scoped session directly -> 403
    r_idor_get = client.get(f"/api/intelligence/memory/admin:{sid}", headers=user_h)
    assert r_idor_get.status_code == 403

    # User trying to delete admin's scoped session directly -> 403
    r_idor_del = client.delete(f"/api/intelligence/memory/admin:{sid}", headers=user_h)
    assert r_idor_del.status_code == 403

    # User querying same raw sid sees only their own empty session, not admin's
    r_own = client.get(f"/api/intelligence/memory/{sid}", headers=user_h)
    assert r_own.status_code == 200
    assert r_own.json()["history"] == []

    # Admin still sees their own history and can delete it
    r_admin = client.get(f"/api/intelligence/memory/{sid}", headers=admin_h)
    assert r_admin.status_code == 200
    assert len(r_admin.json()["history"]) >= 2
    assert client.delete(f"/api/intelligence/memory/{sid}", headers=admin_h).status_code == 200


def test_private_document_not_leaked_to_other_users_and_search_route_works():
    admin_h = _login("admin")
    user_h = _login("user")
    secret_marker = f"CONFIDENTIAL_MARKER_{uuid.uuid4().hex[:10]}"
    content = f"تقرير سري خاص بالمدير يحتوي على الرمز {secret_marker} ولا يجوز كشفه."

    r_up = client.post(
        "/api/chat/documents",
        files={"file": ("secret_admin_doc.txt", io.BytesIO(content.encode("utf-8")), "text/plain")},
        headers=admin_h,
    )
    assert r_up.status_code == 200, r_up.text
    doc_id = r_up.json()["document_id"]

    try:
        # 1. Fixed shadowed route: /api/chat/documents/search MUST return 200
        r_search = client.get(
            "/api/chat/documents/search",
            params={"q": secret_marker, "document_ids": doc_id},
            headers=admin_h,
        )
        assert r_search.status_code == 200, r_search.text

        # 2. Other user searching admin's doc_id MUST get 404
        r_other_search = client.get(
            "/api/chat/documents/search",
            params={"q": secret_marker, "document_ids": doc_id},
            headers=user_h,
        )
        assert r_other_search.status_code == 404

        # 3. Other user general chat MUST NOT leak admin's private document chunks
        r_user_chat = client.post(
            "/api/chat",
            json={"message": f"ما هو {secret_marker}؟", "session_id": f"iso_{uuid.uuid4().hex[:6]}"},
            headers=user_h,
        )
        assert r_user_chat.status_code == 200
        body = r_user_chat.json()
        assert secret_marker not in str(body.get("sources", []))
        assert secret_marker not in str(body.get("reply", ""))
    finally:
        client.delete(f"/api/chat/documents/{doc_id}", headers=admin_h)


def test_models_config_ssrf_protection():
    admin_h = _login("admin")

    for bad_url in [
        "http://169.254.169.254/latest/meta-data/",
        "ftp://example.com/v1",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://127.0.0.1:8000/v1",
        "http://localhost:8000/v1",
        "http://10.0.0.1:8080/v1",
        "http://172.16.0.1:8080/v1",
        "http://192.168.1.1:8080/v1",
        "http://[fd00::1]:8080/v1",
    ]:
        r = client.put(
            "/api/models/config",
            json={"provider": "openai-compatible", "model": "gpt-test", "base_url": bad_url},
            headers=admin_h,
        )
        assert r.status_code == 400, f"Expected 400 for {bad_url}, got {r.status_code}"

    from backend.api.models import _validate_provider_url
    assert _validate_provider_url("ollama", "http://localhost:11434") == "http://localhost:11434"


def test_chat_activity_log_does_not_store_raw_prompt():
    admin_h = _login("admin")
    sensitive_prompt = f"PRIVATE_PROMPT_{uuid.uuid4().hex[:10]}"
    r = client.post("/api/chat", json={"message": sensitive_prompt, "session_id": "priv_log"}, headers=admin_h)
    assert r.status_code == 200

    acts = client.get("/api/activities", headers=admin_h)
    assert acts.status_code == 200
    assert sensitive_prompt not in acts.text


def test_developer_html_model_control_inside_body():
    html = Path("app/static/developer.html").read_text(encoding="utf-8")
    assert html.index('id="modelControl"') < html.index("</body>")
