from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.main import app
from app.data import database
from app.api import routes


def _prepare_test_database(monkeypatch, tmp_path):
    db_path = tmp_path / "registration-tests.sqlite3"
    monkeypatch.setattr(database, "DB_PATH", db_path)
    database.initialize_database()
    routes._registration_usage.clear()
    return db_path


def test_registration_normalizes_username_and_rejects_case_variant_duplicate(monkeypatch, tmp_path):
    _prepare_test_database(monkeypatch, tmp_path)
    client = TestClient(app)

    created = client.post(
        "/api/auth/register",
        json={"username": "Mohammed_Test", "password": "secure-pass-123"},
    )
    assert created.status_code == 200
    assert created.json()["user"]["username"] == "mohammed_test"
    assert created.cookies.get("yemen_ai_token")

    duplicate = client.post(
        "/api/auth/register",
        json={"username": "MOHAMMED_TEST", "password": "another-pass-123"},
    )
    assert duplicate.status_code == 409
    assert "مستخدم بالفعل" in duplicate.json()["detail"]

    with database.connect() as conn:
        rows = conn.execute(
            "SELECT username FROM users WHERE username=? COLLATE NOCASE",
            ("mohammed_test",),
        ).fetchall()
    assert len(rows) == 1


def test_login_username_lookup_is_case_insensitive(monkeypatch, tmp_path):
    _prepare_test_database(monkeypatch, tmp_path)
    client = TestClient(app)
    created = client.post(
        "/api/auth/register",
        json={"username": "Case_Login", "password": "secure-pass-123"},
    )
    assert created.status_code == 200
    client.post("/api/auth/logout")

    signed_in = client.post(
        "/api/auth/login",
        json={"username": "CASE_LOGIN", "password": "secure-pass-123"},
    )
    assert signed_in.status_code == 200
    assert signed_in.json()["user"]["username"] == "case_login"


def test_safe_user_creation_serializes_case_variant_duplicates(monkeypatch, tmp_path):
    _prepare_test_database(monkeypatch, tmp_path)

    def create_variant(username: str):
        return database.create_user_safe(username, "test-hash", "user")

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(create_variant, ["Concurrent_User", "CONCURRENT_USER"]))

    assert sum(result is not None for result in results) == 1
    with database.connect() as conn:
        count = conn.execute(
            "SELECT COUNT(*) AS n FROM users WHERE username=? COLLATE NOCASE",
            ("concurrent_user",),
        ).fetchone()["n"]
    assert count == 1

def test_login_rate_limit_ignores_untrusted_forwarded_for(monkeypatch, tmp_path):
    _prepare_test_database(monkeypatch, tmp_path)
    from app.services.rate_limiter import limiter

    limiter.clear()
    client = TestClient(app)
    response = client.post(
        "/api/auth/login",
        headers={"X-Forwarded-For": "203.0.113.77"},
        json={"username": "missing-user", "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert ("testclient", "") in limiter._buckets
    assert ("203.0.113.77", "") not in limiter._buckets
    limiter.clear()




def test_registration_rate_limit_prunes_expired_ip_buckets(monkeypatch, tmp_path):
    _prepare_test_database(monkeypatch, tmp_path)
    now = [1000.0]
    monkeypatch.setattr(routes.time, "monotonic", lambda: now[0])

    routes._check_registration_limit("198.51.100.10")
    routes._check_registration_limit("198.51.100.11")
    assert set(routes._registration_usage) == {"198.51.100.10", "198.51.100.11"}

    now[0] += 3601
    routes._check_registration_limit("198.51.100.12")
    assert set(routes._registration_usage) == {"198.51.100.12"}


def test_role_change_invalidates_existing_jwt_immediately(monkeypatch, tmp_path):
    _prepare_test_database(monkeypatch, tmp_path)
    from app.services.auth_service import create_token

    database.create_user("role_revocation_user", "unused-test-hash", "developer")
    token = create_token("role_revocation_user", "developer")

    client = TestClient(app)
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200

    with database.connect() as conn:
        conn.execute(
            "UPDATE users SET role=? WHERE username=?",
            ("user", "role_revocation_user"),
        )

    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    # Optional-auth routes must not continue accepting downgraded/deleted accounts.
    conversations = client.get("/api/conversations", headers={"Authorization": f"Bearer {token}"})
    assert conversations.status_code == 401



def test_legacy_case_variant_username_ambiguity_fails_closed(monkeypatch, tmp_path):
    _prepare_test_database(monkeypatch, tmp_path)
    database.create_user("Legacy_User", "hash-one", "user")
    with database.connect() as conn:
        conn.execute(
            "INSERT INTO users(username,password_hash,role) VALUES (?,?,?)",
            ("legacy_user", "hash-two", "user"),
        )

    assert database.get_user("LEGACY_USER") is None
    assert database.create_user_safe("Legacy_User", "hash-three", "user") is None


def test_public_chat_quota_prunes_previous_day_keys():
    from datetime import datetime, timezone

    routes._public_usage.clear()
    routes._public_usage["stale-guest-ip"] = {
        "day": "2000-01-01",
        "count": 8,
        "recent": [],
    }

    routes._check_public_chat_limit("current-guest-ip", daily_limit=8)
    current_day = datetime.now(timezone.utc).date().isoformat()
    assert "stale-guest-ip" not in routes._public_usage
    assert routes._public_usage["current-guest-ip"]["day"] == current_day
    routes._public_usage.clear()


def test_account_deletion_invalidates_existing_jwt(monkeypatch, tmp_path):
    _prepare_test_database(monkeypatch, tmp_path)
    from app.services.auth_service import create_token

    database.create_user("deleted_account_user", "unused-test-hash", "user")
    token = create_token("deleted_account_user", "user")
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/api/auth/me", headers=headers).status_code == 200
    with database.connect() as conn:
        conn.execute("DELETE FROM users WHERE username=?", ("deleted_account_user",))

    assert client.get("/api/auth/me", headers=headers).status_code == 401
    assert client.get("/api/conversations", headers=headers).status_code == 401


def test_successful_login_upgrades_legacy_static_salt_hash(monkeypatch, tmp_path):
    import hashlib

    _prepare_test_database(monkeypatch, tmp_path)
    from app.services.rate_limiter import limiter
    limiter.clear()

    password = "legacy-password-should-be-upgraded"
    legacy_salt = b"yemen-ai-v4"
    legacy_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), legacy_salt, 200000
    ).hex()
    database.create_user("legacy_hash_user", legacy_hash, "user")

    client = TestClient(app)
    response = client.post(
        "/api/auth/login",
        json={"username": "legacy_hash_user", "password": password},
    )
    assert response.status_code == 200

    upgraded = database.get_user("legacy_hash_user")["password_hash"]
    assert upgraded.startswith("pbkdf2_sha256$260000$")
    assert upgraded != legacy_hash

    # The new hash is independently salted and still verifies normally.
    from app.services.auth_service import verify_password, hash_password
    assert verify_password(password, upgraded)
    assert hash_password(password) != upgraded
    limiter.clear()
