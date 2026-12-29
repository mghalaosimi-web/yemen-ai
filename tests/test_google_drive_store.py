from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.auth_service import create_token
from backend.services import google_drive_store


def _mock_response(status_code: int = 200, json_data=None, content: bytes = b""):
    class _Resp:
        def __init__(self):
            self.status_code = status_code
            self._json = json_data if json_data is not None else {}
            self.content = content

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

        def json(self):
            return self._json

    return _Resp()


def test_drive_sync_flag_defaults_false(monkeypatch):
    monkeypatch.delenv("GOOGLE_DRIVE_SYNC_ENABLED", raising=False)
    assert google_drive_store.is_drive_sync_enabled() is False

    monkeypatch.setenv("GOOGLE_DRIVE_SYNC_ENABLED", "true")
    assert google_drive_store.is_drive_sync_enabled() is True


def test_google_login_scope_respects_flag(monkeypatch):
    client = TestClient(app)
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "client-123")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "secret-123")

    monkeypatch.delenv("GOOGLE_DRIVE_SYNC_ENABLED", raising=False)
    r_off = client.get("/api/auth/google/login", follow_redirects=False)
    assert r_off.status_code == 302
    assert "drive.appdata" not in r_off.headers["location"]

    monkeypatch.setenv("GOOGLE_DRIVE_SYNC_ENABLED", "true")
    r_on = client.get("/api/auth/google/login", follow_redirects=False)
    assert r_on.status_code == 302
    assert "drive.appdata" in r_on.headers["location"]


def test_save_and_load_workspace_create_and_update(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(("GET", url, kwargs))
        if "alt" in (kwargs.get("params") or {}):
            return _mock_response(200, content=b'{"conversations":[{"id":"c1"}],"schema_version":1}')
        return _mock_response(200, json_data={"files": []})

    def fake_post(url, **kwargs):
        calls.append(("POST", url, kwargs))
        return _mock_response(200, json_data={"id": "file-123", "modifiedTime": "2026-12-29T12:00:00Z"})

    def fake_patch(url, **kwargs):
        calls.append(("PATCH", url, kwargs))
        return _mock_response(200, json_data={"id": "file-123", "modifiedTime": "2026-12-29T12:05:00Z"})

    monkeypatch.setattr(google_drive_store.httpx, "get", fake_get)
    monkeypatch.setattr(google_drive_store.httpx, "post", fake_post)
    monkeypatch.setattr(google_drive_store.httpx, "patch", fake_patch)

    created = google_drive_store.save_workspace("tok", {"conversations": [{"id": "c1"}]})
    assert created["file_id"] == "file-123"
    assert created["folder"] == "appDataFolder"
    assert any(method == "POST" for method, _, _ in calls)

    monkeypatch.setattr(
        google_drive_store.httpx,
        "get",
        lambda url, **kw: _mock_response(200, content=b'{"conversations":[{"id":"c1"}],"schema_version":1}')
        if "alt" in (kw.get("params") or {})
        else _mock_response(200, json_data={"files": [{"id": "file-123"}]}),
    )
    updated = google_drive_store.save_workspace("tok", {"conversations": [{"id": "c1"}, {"id": "c2"}]})
    assert updated["file_id"] == "file-123"
    assert any(method == "PATCH" for method, _, _ in calls)

    loaded = google_drive_store.load_workspace("tok")
    assert loaded["found"] is True
    assert loaded["workspace"]["conversations"] == [{"id": "c1"}]


def test_save_workspace_rejects_oversized_payload():
    big = {"conversations": [{"id": "x", "text": "a" * (google_drive_store.MAX_WORKSPACE_BYTES + 10)}]}
    with pytest.raises(ValueError, match="limit"):
        google_drive_store.save_workspace("tok", big)


def test_drive_api_endpoints_security_and_prune(monkeypatch):
    client = TestClient(app)
    assert client.get("/api/drive/status").status_code == 401

    tok = create_token("drive_test_user", "user")
    client.cookies.set("yemen_ai_token", tok)
    monkeypatch.delenv("GOOGLE_DRIVE_SYNC_ENABLED", raising=False)
    st_off = client.get("/api/drive/status")
    assert st_off.status_code == 200
    assert st_off.json()["enabled"] is False
    assert st_off.json()["connected"] is False

    monkeypatch.setenv("GOOGLE_DRIVE_SYNC_ENABLED", "true")
    assert client.post("/api/drive/workspace", json={"conversations": []}).status_code == 409

    client.cookies.set("yemen_ai_gdrive_token", "fake-google-token")
    st_on = client.get("/api/drive/status")
    assert st_on.status_code == 200
    assert st_on.json()["connected"] is True
    assert "fake-google-token" not in st_on.text

    monkeypatch.setattr(
        google_drive_store,
        "save_workspace",
        lambda token, ws: {"file_id": "f1", "updated_at": "2026-12-29T12:00:00Z", "size_bytes": 100, "folder": "appDataFolder"},
    )
    saved = client.post(
        "/api/drive/workspace",
        json={"conversations": [{"id": "c1", "messages": []}], "preferences": {"lang": "ar"}, "prune_server_sessions": True},
    )
    assert saved.status_code == 200
    assert saved.json()["file_id"] == "f1"
    assert "pruned_server_rows" in saved.json()

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200
    assert "yemen_ai_gdrive_token=" in logout.headers.get("set-cookie", "").lower()
