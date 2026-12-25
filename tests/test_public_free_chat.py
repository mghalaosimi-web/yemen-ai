from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app

def test_home_and_assistant_are_public():
    client = TestClient(app)
    home = client.get("/", follow_redirects=False)
    assistant = client.get("/assistant", follow_redirects=False)
    assert home.status_code == 200
    assert "المساعد الذكي" in home.text
    assert assistant.status_code == 200

def test_self_registration_creates_only_a_user_account():
    client = TestClient(app)
    username = "trial_" + uuid4().hex[:12]
    response = client.post(
        "/api/auth/register",
        json={"username": username, "password": "FreeTrial!2026"},
    )
    assert response.status_code == 200
    assert response.json()["user"]["role"] == "user"
    assert client.get("/api/auth/me").status_code == 200
    assert client.get("/api/dashboard").status_code == 403

def test_registration_rejects_short_password():
    client = TestClient(app)
    response = client.post(
        "/api/auth/register",
        json={"username": "trial_" + uuid4().hex[:8], "password": "short"},
    )
    assert response.status_code == 422

def test_guest_chat_rate_limit_is_server_side():
    from app.api.routes import _check_public_chat_limit
    from fastapi import HTTPException
    key = "quota-test-" + uuid4().hex
    _check_public_chat_limit(key, 8)
    _check_public_chat_limit(key, 8)
    _check_public_chat_limit(key, 8)
    # The per-minute ceiling is enforced before the daily ceiling.
    try:
        _check_public_chat_limit(key, 8)
    except HTTPException as exc:
        assert exc.status_code == 429
    else:
        raise AssertionError("Expected per-minute public chat limit")
