from fastapi.testclient import TestClient

from app.core.config import PERSISTENT_SESSION_MINUTES, TOKEN_TTL_MINUTES
from app.data import database
from app.main import app
from app.services.auth_service import create_token, decode_token, session_ttl_minutes


def _prepare_tmp_db(monkeypatch, tmp_path):
    db_file = tmp_path / "persistent_test.db"
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.initialize_database()
    return db_file


def test_google_user_session_survives_ephemeral_db_reset(monkeypatch, tmp_path):
    _prepare_tmp_db(monkeypatch, tmp_path)
    email = "google.persist@example.com"
    sub = "google-sub-persist-001"
    token = create_token(
        email,
        "user",
        ttl_minutes=session_ttl_minutes("user", "google"),
        auth_provider="google",
        google_sub=sub,
        email=email,
        display_name="Persistent User",
    )
    claims = decode_token(token)
    assert claims["exp"] - claims["iat"] == PERSISTENT_SESSION_MINUTES * 60
    assert PERSISTENT_SESSION_MINUTES >= 60 * 24 * 365

    # Simulate Render ephemeral SQLite reset: tables exist but user & google_accounts rows are gone.
    with database.connect() as conn:
        conn.execute("DELETE FROM google_accounts")
        conn.execute("DELETE FROM users WHERE username=?", (email,))
    assert database.get_user(email) is None

    client = TestClient(app)
    client.cookies.set("yemen_ai_token", token)

    home_res = client.get("/", follow_redirects=False)
    assert home_res.status_code == 303
    assert home_res.headers["location"] == "/assistant"

    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.json() == {"username": email, "role": "user"}

    restored = database.get_user(email)
    assert restored is not None
    assert restored["role"] == "user"


def test_explicitly_deleted_google_user_cannot_auto_restore(monkeypatch, tmp_path):
    _prepare_tmp_db(monkeypatch, tmp_path)
    email = "google.deleted@example.com"
    sub = "google-sub-deleted-002"
    user = database.get_or_create_google_user(sub, email, "Deleted User", lambda: "unused")
    token = create_token(
        email,
        "user",
        ttl_minutes=PERSISTENT_SESSION_MINUTES,
        auth_provider="google",
        google_sub=sub,
        email=email,
    )
    assert database.delete_user(user["id"]) == 1
    assert database.is_account_deleted(email, sub) is True

    client = TestClient(app)
    client.cookies.set("yemen_ai_token", token)
    assert client.get("/api/auth/me").status_code == 401

    home_res = client.get("/", follow_redirects=False)
    assert home_res.status_code == 200
    assert "yemen_ai_token=" in home_res.headers.get("set-cookie", "").lower()

    # Fresh interactive Google OAuth login clears tombstone.
    database.clear_deleted_account(email, sub)
    assert database.is_account_deleted(email, sub) is False


def test_privileged_role_never_auto_restores_and_keeps_short_ttl(monkeypatch, tmp_path):
    _prepare_tmp_db(monkeypatch, tmp_path)
    assert session_ttl_minutes("admin", "password") == TOKEN_TTL_MINUTES
    assert session_ttl_minutes("developer", "password") == TOKEN_TTL_MINUTES
    assert session_ttl_minutes("admin", "google") == max(TOKEN_TTL_MINUTES, 60 * 24 * 7)

    admin_email = "admin.google@example.com"
    token = create_token(
        admin_email,
        "admin",
        ttl_minutes=session_ttl_minutes("admin", "google"),
        auth_provider="google",
        google_sub="sub-admin-999",
        email=admin_email,
    )
    with database.connect() as conn:
        conn.execute("DELETE FROM users WHERE username=?", (admin_email,))

    client = TestClient(app)
    client.cookies.set("yemen_ai_token", token)
    assert client.get("/api/auth/me").status_code == 401
    assert database.get_user(admin_email) is None


def test_sliding_refresh_upgrades_short_user_cookie_and_logout_revokes(monkeypatch, tmp_path):
    _prepare_tmp_db(monkeypatch, tmp_path)
    username = "sliding_user_001"
    short_token = create_token(username, "user", ttl_minutes=60, auth_provider="password")

    client = TestClient(app)
    client.cookies.set("yemen_ai_token", short_token, domain="testserver.local", path="/")
    res = client.get("/api/auth/me")
    assert res.status_code == 200
    set_cookie = res.headers.get("set-cookie", "").lower()
    assert "yemen_ai_token=" in set_cookie
    assert f"max-age={60 * 60 * 24 * 365}" in set_cookie
    assert "path=/" in set_cookie
    assert "httponly" in set_cookie

    refreshed_token = res.cookies.get("yemen_ai_token")
    assert refreshed_token and refreshed_token != short_token

    logout_res = client.post("/api/auth/logout")
    assert logout_res.status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {refreshed_token}"}).status_code == 401
