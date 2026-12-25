import tempfile
from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app
from app.services import auth_service
from app.data.database import ensure_bootstrap_admin, get_user
from backend.rag.sqlite_store import SqliteVectorStore


client = TestClient(app)


def test_sqlite_persistent_token_revocation():
    r = client.post("/api/auth/login", json={"username": "user", "password": "YemenAI2026!"})
    assert r.status_code == 200
    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/api/auth/me", headers=headers).status_code == 200
    assert client.post("/api/auth/logout", headers=headers).status_code == 200

    # Simulate process restart / multi-worker by clearing in-memory revocation cache
    auth_service._REVOKED_TOKENS.clear()

    # Token MUST still be rejected via SQLite revoked_tokens table
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_bootstrap_admin_does_not_overwrite_existing_admin():
    # Since an admin already exists in dev/test DB, ensure_bootstrap_admin must return False
    created = ensure_bootstrap_admin("fresh_prod_admin", auth_service.hash_password("SuperSecureProd!2026"))
    assert created is False
    assert get_user("fresh_prod_admin") is None


def test_sqlite_vector_store_crud_and_dedup():
    with tempfile.TemporaryDirectory() as tmp:
        db_file = Path(tmp) / "vec.db"
        store = SqliteVectorStore(str(db_file))

        r1 = store.add("اليمن بلد الحضارة والتاريخ والذكاء الاصطناعي", {"owner": "admin", "source": "doc1.txt"})
        assert r1["added"] is True

        # Deduplication by SHA-256 content fingerprint
        r2 = store.add("اليمن بلد الحضارة والتاريخ والذكاء الاصطناعي", {"owner": "admin", "source": "doc1.txt"})
        assert r2["added"] is False and r2.get("duplicate") is True

        store.add("FastAPI framework for modern Python APIs", {"owner": "user", "source": "doc2.txt"})

        # Reload from disk to verify persistence
        store2 = SqliteVectorStore(str(db_file))
        assert store2.stats()["count"] == 2
        hits = store2.search("الذكاء الاصطناعي في اليمن", limit=2)
        assert len(hits) >= 1
        assert "اليمن" in hits[0]["text"]

        removed = store2.remove_where(lambda x: x["metadata"].get("owner") == "user")
        assert removed == 1
        assert store2.stats()["count"] == 1
