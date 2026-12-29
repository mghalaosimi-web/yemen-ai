"""Zero-DB-bloat per-user workspace persistence inside Google Drive appDataFolder.

Stores a single JSON snapshot (`yemen-ai-workspace.json`) inside the signed-in user's
private Google Drive `appDataFolder`, using only the narrow `drive.appdata` OAuth scope.
No Google tokens or conversation backups are persisted in the server SQLite database.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

import httpx

DRIVE_APPDATA_SCOPE = "https://www.googleapis.com/auth/drive.appdata"
WORKSPACE_FILENAME = "yemen-ai-workspace.json"
MAX_WORKSPACE_BYTES = 2 * 1024 * 1024  # 2 MiB hard cap per user snapshot
_FILES_URL = "https://www.googleapis.com/drive/v3/files"
_UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files"
_REQUEST_TIMEOUT = 15.0


def is_drive_sync_enabled() -> bool:
    """Feature flag: defaults to false so live Google login never breaks before Drive API is enabled."""
    return os.getenv("GOOGLE_DRIVE_SYNC_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}


def _auth_headers(access_token: str) -> dict[str, str]:
    token = str(access_token or "").strip()
    if not token:
        raise ValueError("Google Drive access token is missing")
    return {"Authorization": f"Bearer {token}"}


def find_workspace_file(access_token: str) -> str | None:
    """Return the existing appDataFolder file ID for `yemen-ai-workspace.json`, if present."""
    resp = httpx.get(
        _FILES_URL,
        params={
            "spaces": "appDataFolder",
            "q": f"name = '{WORKSPACE_FILENAME}' and trashed = false",
            "fields": "files(id, name, modifiedTime, size)",
            "pageSize": 1,
        },
        headers=_auth_headers(access_token),
        timeout=_REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    files = resp.json().get("files") or []
    return str(files[0]["id"]) if files and files[0].get("id") else None


def load_workspace(access_token: str) -> dict[str, Any]:
    """Load the user's saved workspace JSON from their own Google Drive appDataFolder."""
    file_id = find_workspace_file(access_token)
    if not file_id:
        return {"found": False, "file_id": None, "workspace": None}
    resp = httpx.get(
        f"{_FILES_URL}/{file_id}",
        params={"alt": "media"},
        headers=_auth_headers(access_token),
        timeout=_REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    raw = resp.content
    if len(raw) > MAX_WORKSPACE_BYTES:
        raise ValueError("Google Drive workspace exceeds maximum allowed size")
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Google Drive workspace payload is not a valid JSON object")
    return {"found": True, "file_id": file_id, "workspace": data}


def _build_multipart(metadata: dict[str, Any], payload_bytes: bytes, boundary: str) -> bytes:
    parts = [
        f"--{boundary}\r\n".encode("ascii"),
        b"Content-Type: application/json; charset=UTF-8\r\n\r\n",
        json.dumps(metadata, ensure_ascii=False).encode("utf-8"),
        f"\r\n--{boundary}\r\n".encode("ascii"),
        b"Content-Type: application/json; charset=UTF-8\r\n\r\n",
        payload_bytes,
        f"\r\n--{boundary}--\r\n".encode("ascii"),
    ]
    return b"".join(parts)


def save_workspace(access_token: str, workspace: dict[str, Any]) -> dict[str, Any]:
    """Create or update `yemen-ai-workspace.json` inside the user's Google Drive appDataFolder."""
    if not isinstance(workspace, dict):
        raise ValueError("workspace must be a JSON object")
    updated_at = datetime.now(timezone.utc).isoformat()
    envelope = {**workspace, "schema_version": 1, "updated_at": updated_at}
    payload_bytes = json.dumps(envelope, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(payload_bytes) > MAX_WORKSPACE_BYTES:
        raise ValueError(f"workspace exceeds {MAX_WORKSPACE_BYTES} bytes limit")

    headers = _auth_headers(access_token)
    file_id = find_workspace_file(access_token)
    boundary = "yemen_ai_drive_boundary"
    headers["Content-Type"] = f"multipart/related; boundary={boundary}"

    if file_id:
        metadata: dict[str, Any] = {"name": WORKSPACE_FILENAME, "mimeType": "application/json"}
        body = _build_multipart(metadata, payload_bytes, boundary)
        resp = httpx.patch(
            f"{_UPLOAD_URL}/{file_id}",
            params={"uploadType": "multipart", "fields": "id, modifiedTime, size"},
            headers=headers,
            content=body,
            timeout=_REQUEST_TIMEOUT,
        )
    else:
        metadata = {
            "name": WORKSPACE_FILENAME,
            "parents": ["appDataFolder"],
            "mimeType": "application/json",
        }
        body = _build_multipart(metadata, payload_bytes, boundary)
        resp = httpx.post(
            _UPLOAD_URL,
            params={"uploadType": "multipart", "fields": "id, modifiedTime, size"},
            headers=headers,
            content=body,
            timeout=_REQUEST_TIMEOUT,
        )
    resp.raise_for_status()
    try:
        info = resp.json()
    except Exception:
        info = {}
    if not isinstance(info, dict):
        info = {}
    return {
        "file_id": str(info.get("id") or file_id or ""),
        "updated_at": str(info.get("modifiedTime") or updated_at),
        "size_bytes": len(payload_bytes),
        "folder": "appDataFolder",
    }
