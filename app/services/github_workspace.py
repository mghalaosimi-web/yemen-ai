"""Secure GitHub Repository Connector & Development Workspace for Yemen AI."""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import json
import logging
import os
import re
from pathlib import Path
from typing import Any

import httpx

from app.services.cyber_tools import (
    analyze_python_sast_snippet,
    audit_requirements_manifest,
)

logger = logging.getLogger(__name__)

_GITHUB_API = "https://api.github.com"
_STATE_PATH = Path(os.getenv("YEMEN_AI_GITHUB_STATE", "data/github_connections.json"))
_SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_BRANCH_RE = re.compile(r"^[A-Za-z0-9_./-]{1,120}$")


def _secret_bytes() -> bytes:
    raw = (
        os.getenv("YEMEN_AI_SECRET_KEY")
        or os.getenv("YEMEN_AI_JWT_SECRET")
        or os.getenv("SECRET_KEY")
        or "yemen-ai-github-workspace-key"
    )
    return hashlib.sha256(raw.encode("utf-8")).digest()


def _seal_token(token: str) -> str:
    key = _secret_bytes()
    data = token.encode("utf-8")
    pad = bytearray()
    counter = 0
    while len(pad) < len(data):
        pad.extend(hmac.new(key, counter.to_bytes(4, "big"), hashlib.sha256).digest())
        counter += 1
    xored = bytes(b ^ pad[i] for i, b in enumerate(data))
    return base64.urlsafe_b64encode(xored).decode("ascii")


def _unseal_token(sealed: str) -> str:
    if not sealed:
        return ""
    key = _secret_bytes()
    xored = base64.urlsafe_b64decode(sealed.encode("ascii"))
    pad = bytearray()
    counter = 0
    while len(pad) < len(xored):
        pad.extend(hmac.new(key, counter.to_bytes(4, "big"), hashlib.sha256).digest())
        counter += 1
    return bytes(b ^ pad[i] for i, b in enumerate(xored)).decode("utf-8")


def _db_load_store() -> dict[str, Any] | None:
    try:
        from app.data.database import connect

        with connect() as c:
            c.execute(
                "CREATE TABLE IF NOT EXISTS github_workspace_store ("
                "id INTEGER PRIMARY KEY CHECK(id=1), "
                "payload_json TEXT NOT NULL, "
                "updated_at TEXT DEFAULT CURRENT_TIMESTAMP)"
            )
            row = c.execute("SELECT payload_json FROM github_workspace_store WHERE id=1").fetchone()
            if row and row[0]:
                data = json.loads(row[0])
                if isinstance(data, dict):
                    data.setdefault("connections", {})
                    data.setdefault("audit", [])
                    return data
    except Exception as exc:
        logger.debug("GitHub DB store read fallback: %s", exc)
    return None


def _db_save_store(store: dict[str, Any]) -> bool:
    try:
        from app.data.database import connect

        payload = json.dumps(store, ensure_ascii=False)
        now = dt.datetime.now(dt.UTC).isoformat()
        with connect() as c:
            c.execute(
                "CREATE TABLE IF NOT EXISTS github_workspace_store ("
                "id INTEGER PRIMARY KEY CHECK(id=1), "
                "payload_json TEXT NOT NULL, "
                "updated_at TEXT DEFAULT CURRENT_TIMESTAMP)"
            )
            c.execute(
                "INSERT INTO github_workspace_store(id, payload_json, updated_at) VALUES (1, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET payload_json=excluded.payload_json, updated_at=excluded.updated_at",
                (payload, now),
            )
        return True
    except Exception as exc:
        logger.debug("GitHub DB store write fallback: %s", exc)
        return False


def _load_store() -> dict[str, Any]:
    if not os.getenv("YEMEN_AI_GITHUB_STATE"):
        from_db = _db_load_store()
        if from_db is not None:
            return from_db
    if _STATE_PATH.exists():
        try:
            data = json.loads(_STATE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("connections", {})
                data.setdefault("audit", [])
                return data
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Failed to load GitHub workspace store: %s", exc)
    return {"connections": {}, "audit": []}


def _save_store(store: dict[str, Any]) -> None:
    if not os.getenv("YEMEN_AI_GITHUB_STATE"):
        _db_save_store(store)
    try:
        _STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        _STATE_PATH.write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError as exc:
        logger.debug("GitHub file store fallback write skipped: %s", exc)


def _record_audit(actor_id: str, action: str, target: str, detail: str = "") -> None:
    store = _load_store()
    entry = {
        "actor_id": actor_id,
        "action": action,
        "target": target,
        "detail": detail[:240],
        "at": dt.datetime.now(dt.UTC).isoformat(),
    }
    store["audit"] = ([entry] + store.get("audit", []))[:100]
    _save_store(store)


def _validate_repo(owner: str, repo: str) -> tuple[str, str]:
    o = owner.strip()
    r = repo.strip()
    if not _SLUG_RE.match(o) or not _SLUG_RE.match(r):
        raise ValueError("Invalid repository owner or name.")
    return o, r


def _validate_path(path: str) -> str:
    clean = path.strip().lstrip("/")
    if not clean or ".." in clean.split("/") or clean.startswith(".git/"):
        raise ValueError("Invalid repository file path.")
    return clean


def _get_headers(actor_id: str, require_auth: bool = False) -> dict[str, str]:
    store = _load_store()
    conn = store.get("connections", {}).get(actor_id)
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "YemenAI-Workspace/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if conn and conn.get("sealed_token"):
        token = _unseal_token(conn["sealed_token"])
        if token:
            headers["Authorization"] = f"Bearer {token}"
            return headers
    if require_auth:
        raise PermissionError("GitHub access token is not connected for this user.")
    return headers


def get_github_status(actor_id: str) -> dict[str, Any]:
    store = _load_store()
    conn = store.get("connections", {}).get(actor_id)
    audit = [a for a in store.get("audit", []) if a.get("actor_id") == actor_id][:15]
    if not conn:
        return {
            "connected": False,
            "login": None,
            "write_enabled": False,
            "default_repo": None,
            "audit": audit,
        }
    return {
        "connected": True,
        "login": conn.get("login"),
        "avatar_url": conn.get("avatar_url"),
        "write_enabled": bool(conn.get("write_enabled", False)),
        "default_repo": conn.get("default_repo"),
        "scopes": conn.get("scopes", []),
        "connected_at": conn.get("connected_at"),
        "audit": audit,
    }


async def connect_github(
    actor_id: str,
    token: str,
    *,
    write_enabled: bool = False,
    default_repo: str | None = None,
) -> dict[str, Any]:
    clean_token = token.strip()
    if len(clean_token) < 10:
        raise ValueError("Invalid GitHub token format.")

    async with httpx.AsyncClient(timeout=8.0) as client:
        resp = await client.get(
            f"{_GITHUB_API}/user",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {clean_token}",
                "User-Agent": "YemenAI-Workspace/1.0",
            },
        )
        if resp.status_code != 200:
            raise PermissionError("GitHub rejected the provided token.")
        user_data = resp.json()
        scopes_hdr = resp.headers.get("x-oauth-scopes", "")
        scopes = [s.strip() for s in scopes_hdr.split(",") if s.strip()]

    store = _load_store()
    store["connections"][actor_id] = {
        "login": user_data.get("login"),
        "avatar_url": user_data.get("avatar_url"),
        "sealed_token": _seal_token(clean_token),
        "write_enabled": bool(write_enabled),
        "default_repo": (default_repo or "").strip() or None,
        "scopes": scopes,
        "connected_at": dt.datetime.now(dt.UTC).isoformat(),
    }
    _save_store(store)
    _record_audit(actor_id, "connect", str(user_data.get("login")), f"write_enabled={bool(write_enabled)}")
    return get_github_status(actor_id)


def disconnect_github(actor_id: str) -> dict[str, Any]:
    store = _load_store()
    removed = store.get("connections", {}).pop(actor_id, None)
    _save_store(store)
    if removed:
        _record_audit(actor_id, "disconnect", str(removed.get("login") or "user"))
    return get_github_status(actor_id)


async def list_user_repos(actor_id: str) -> list[dict[str, Any]]:
    headers = _get_headers(actor_id, require_auth=True)
    async with httpx.AsyncClient(timeout=8.0) as client:
        resp = await client.get(
            f"{_GITHUB_API}/user/repos",
            params={"sort": "updated", "per_page": 30},
            headers=headers,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"GitHub API error ({resp.status_code}) while listing repositories.")
        return [
            {
                "full_name": r.get("full_name"),
                "name": r.get("name"),
                "owner": (r.get("owner") or {}).get("login"),
                "private": bool(r.get("private")),
                "default_branch": r.get("default_branch") or "main",
                "html_url": r.get("html_url"),
                "updated_at": r.get("updated_at"),
            }
            for r in resp.json()
        ]


async def list_branches(actor_id: str, owner: str, repo: str) -> list[dict[str, Any]]:
    o, r = _validate_repo(owner, repo)
    headers = _get_headers(actor_id, require_auth=False)
    async with httpx.AsyncClient(timeout=8.0) as client:
        resp = await client.get(f"{_GITHUB_API}/repos/{o}/{r}/branches", params={"per_page": 30}, headers=headers)
        if resp.status_code != 200:
            raise RuntimeError(f"Failed to list branches ({resp.status_code}).")
        return [{"name": b.get("name"), "sha": (b.get("commit") or {}).get("sha")} for b in resp.json()]


async def list_commits(actor_id: str, owner: str, repo: str, branch: str = "main") -> list[dict[str, Any]]:
    o, r = _validate_repo(owner, repo)
    if not _BRANCH_RE.match(branch):
        raise ValueError("Invalid branch name.")
    headers = _get_headers(actor_id, require_auth=False)
    async with httpx.AsyncClient(timeout=8.0) as client:
        resp = await client.get(
            f"{_GITHUB_API}/repos/{o}/{r}/commits",
            params={"sha": branch, "per_page": 15},
            headers=headers,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Failed to list commits ({resp.status_code}).")
        return [
            {
                "sha": (c.get("sha") or "")[:8],
                "full_sha": c.get("sha"),
                "message": ((c.get("commit") or {}).get("message") or "").splitlines()[0],
                "author": ((c.get("commit") or {}).get("author") or {}).get("name"),
                "date": ((c.get("commit") or {}).get("author") or {}).get("date"),
            }
            for c in resp.json()
        ]


async def get_repo_tree(actor_id: str, owner: str, repo: str, ref: str = "main") -> list[dict[str, Any]]:
    o, r = _validate_repo(owner, repo)
    if not _BRANCH_RE.match(ref):
        raise ValueError("Invalid branch/ref name.")
    headers = _get_headers(actor_id, require_auth=False)
    async with httpx.AsyncClient(timeout=8.0) as client:
        resp = await client.get(
            f"{_GITHUB_API}/repos/{o}/{r}/git/trees/{ref}",
            params={"recursive": "1"},
            headers=headers,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Failed to load repository tree ({resp.status_code}).")
        tree = resp.json().get("tree", [])
        return [
            {"path": item.get("path"), "type": item.get("type"), "size": item.get("size", 0)}
            for item in tree[:250]
            if item.get("type") == "blob"
        ]


async def read_repo_file(actor_id: str, owner: str, repo: str, path: str, ref: str = "main") -> dict[str, Any]:
    o, r = _validate_repo(owner, repo)
    clean_path = _validate_path(path)
    if not _BRANCH_RE.match(ref):
        raise ValueError("Invalid branch/ref name.")
    headers = _get_headers(actor_id, require_auth=False)
    async with httpx.AsyncClient(timeout=8.0) as client:
        resp = await client.get(
            f"{_GITHUB_API}/repos/{o}/{r}/contents/{clean_path}",
            params={"ref": ref},
            headers=headers,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Failed to read file ({resp.status_code}).")
        data = resp.json()
        raw_b64 = data.get("content", "")
        decoded = base64.b64decode(raw_b64).decode("utf-8", errors="replace") if raw_b64 else ""
        _record_audit(actor_id, "read_file", f"{o}/{r}@{ref}", clean_path)
        return {
            "path": clean_path,
            "sha": data.get("sha"),
            "size": data.get("size", len(decoded)),
            "content": decoded,
            "html_url": data.get("html_url"),
        }


async def scan_repo_file(actor_id: str, owner: str, repo: str, path: str, ref: str = "main") -> dict[str, Any]:
    file_data = await read_repo_file(actor_id, owner, repo, path, ref)
    content = file_data["content"]
    if path.endswith(("requirements.txt", ".txt")):
        scan = audit_requirements_manifest(content)
    else:
        scan = analyze_python_sast_snippet(content, filename=path)
    _record_audit(actor_id, "scan_file", f"{owner}/{repo}@{ref}", f"{path} ({scan.get('findings_count', 0)} findings)")
    return {"file": {"path": path, "sha": file_data["sha"]}, "scan": scan}


def _require_write_permission(actor_id: str) -> dict[str, str]:
    store = _load_store()
    conn = store.get("connections", {}).get(actor_id)
    if not conn or not conn.get("write_enabled"):
        raise PermissionError("Write permission is disabled. Enable write permission when connecting GitHub.")
    return _get_headers(actor_id, require_auth=True)


async def create_branch(
    actor_id: str,
    owner: str,
    repo: str,
    *,
    new_branch: str,
    from_branch: str = "main",
    confirm: bool = False,
) -> dict[str, Any]:
    if not confirm:
        raise PermissionError("Explicit confirmation (confirm=true) is required to create a branch.")
    o, r = _validate_repo(owner, repo)
    if not _BRANCH_RE.match(new_branch) or not _BRANCH_RE.match(from_branch):
        raise ValueError("Invalid branch name.")
    headers = _require_write_permission(actor_id)

    async with httpx.AsyncClient(timeout=8.0) as client:
        ref_resp = await client.get(f"{_GITHUB_API}/repos/{o}/{r}/git/ref/heads/{from_branch}", headers=headers)
        if ref_resp.status_code != 200:
            raise RuntimeError(f"Base branch '{from_branch}' not found ({ref_resp.status_code}).")
        base_sha = (ref_resp.json().get("object") or {}).get("sha")
        create_resp = await client.post(
            f"{_GITHUB_API}/repos/{o}/{r}/git/refs",
            headers=headers,
            json={"ref": f"refs/heads/{new_branch}", "sha": base_sha},
        )
        if create_resp.status_code not in {200, 201}:
            raise RuntimeError(f"Failed to create branch ({create_resp.status_code}).")

    _record_audit(actor_id, "create_branch", f"{o}/{r}", f"{from_branch} -> {new_branch}")
    return {"branch": new_branch, "base_sha": base_sha}


async def commit_file_change(
    actor_id: str,
    owner: str,
    repo: str,
    *,
    branch: str,
    path: str,
    content: str,
    message: str,
    sha: str | None = None,
    confirm: bool = False,
) -> dict[str, Any]:
    if not confirm:
        raise PermissionError("Explicit confirmation (confirm=true) is required to commit changes.")
    o, r = _validate_repo(owner, repo)
    clean_path = _validate_path(path)
    if not _BRANCH_RE.match(branch):
        raise ValueError("Invalid branch name.")
    headers = _require_write_permission(actor_id)

    encoded = base64.b64encode(content.encode("utf-8")).decode("ascii")
    payload: dict[str, Any] = {
        "message": message.strip() or f"chore: update {clean_path} via Yemen AI",
        "content": encoded,
        "branch": branch,
    }
    if sha:
        payload["sha"] = sha

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.put(
            f"{_GITHUB_API}/repos/{o}/{r}/contents/{clean_path}",
            headers=headers,
            json=payload,
        )
        if resp.status_code not in {200, 201}:
            raise RuntimeError(f"Failed to commit file ({resp.status_code}).")
        data = resp.json()

    commit_sha = (data.get("commit") or {}).get("sha")
    _record_audit(actor_id, "commit", f"{o}/{r}@{branch}", f"{clean_path} ({commit_sha})")
    return {"path": clean_path, "branch": branch, "commit_sha": commit_sha}


async def create_pull_request(
    actor_id: str,
    owner: str,
    repo: str,
    *,
    title: str,
    head: str,
    base: str = "main",
    body: str = "",
    confirm: bool = False,
) -> dict[str, Any]:
    if not confirm:
        raise PermissionError("Explicit confirmation (confirm=true) is required to open a Pull Request.")
    o, r = _validate_repo(owner, repo)
    if not _BRANCH_RE.match(head) or not _BRANCH_RE.match(base):
        raise ValueError("Invalid branch name.")
    headers = _require_write_permission(actor_id)

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            f"{_GITHUB_API}/repos/{o}/{r}/pulls",
            headers=headers,
            json={"title": title.strip(), "head": head, "base": base, "body": body.strip()},
        )
        if resp.status_code not in {200, 201}:
            raise RuntimeError(f"Failed to create Pull Request ({resp.status_code}).")
        data = resp.json()

    _record_audit(actor_id, "create_pr", f"{o}/{r}", f"#{data.get('number')} {head} -> {base}")
    return {"number": data.get("number"), "html_url": data.get("html_url"), "state": data.get("state")}


async def search_github_repos(actor_id: str, query: str, limit: int = 12) -> list[dict[str, Any]]:
    q = query.strip()
    if not q:
        raise ValueError("Search query cannot be empty.")
    headers = _get_headers(actor_id, require_auth=False)
    async with httpx.AsyncClient(timeout=8.0) as client:
        resp = await client.get(
            f"{_GITHUB_API}/search/repositories",
            params={"q": q, "sort": "stars", "order": "desc", "per_page": max(1, min(25, limit))},
            headers=headers,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"GitHub search failed ({resp.status_code}).")
        items = resp.json().get("items", [])
    _record_audit(actor_id, "search_repos", q, f"{len(items)} results")
    return [
        {
            "full_name": r.get("full_name"),
            "description": (r.get("description") or "")[:180],
            "stars": r.get("stargazers_count", 0),
            "language": r.get("language") or "—",
            "default_branch": r.get("default_branch") or "main",
            "html_url": r.get("html_url"),
        }
        for r in items
    ]


async def list_pull_requests(actor_id: str, owner: str, repo: str, state: str = "open") -> list[dict[str, Any]]:
    o, r = _validate_repo(owner, repo)
    st = state if state in {"open", "closed", "all"} else "open"
    headers = _get_headers(actor_id, require_auth=False)
    async with httpx.AsyncClient(timeout=8.0) as client:
        resp = await client.get(
            f"{_GITHUB_API}/repos/{o}/{r}/pulls",
            params={"state": st, "per_page": 20},
            headers=headers,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Failed to list Pull Requests ({resp.status_code}).")
        return [
            {
                "number": p.get("number"),
                "title": p.get("title"),
                "state": p.get("state"),
                "head": ((p.get("head") or {}).get("ref")),
                "base": ((p.get("base") or {}).get("ref")),
                "html_url": p.get("html_url"),
                "user": ((p.get("user") or {}).get("login")),
            }
            for p in resp.json()
        ]


async def merge_pull_request(
    actor_id: str,
    owner: str,
    repo: str,
    pull_number: int,
    *,
    merge_method: str = "squash",
    commit_title: str | None = None,
    confirm: bool = False,
) -> dict[str, Any]:
    if not confirm:
        raise PermissionError("Explicit confirmation (confirm=true) is required to merge a Pull Request.")
    o, r = _validate_repo(owner, repo)
    headers = _require_write_permission(actor_id)
    method = merge_method if merge_method in {"merge", "squash", "rebase"} else "squash"
    payload: dict[str, Any] = {"merge_method": method}
    if commit_title:
        payload["commit_title"] = commit_title.strip()[:200]

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.put(
            f"{_GITHUB_API}/repos/{o}/{r}/pulls/{int(pull_number)}/merge",
            headers=headers,
            json=payload,
        )
        if resp.status_code not in {200, 201}:
            raise RuntimeError(f"Failed to merge Pull Request #{pull_number} ({resp.status_code}).")
        data = resp.json()

    _record_audit(actor_id, "merge_pr", f"{o}/{r}", f"#{pull_number} ({method})")
    return {"merged": bool(data.get("merged", True)), "sha": data.get("sha"), "message": data.get("message")}


async def ai_develop_repo(
    actor_id: str,
    owner: str,
    repo: str,
    *,
    instruction: str,
    path: str | None = None,
    ref: str = "main",
) -> dict[str, Any]:
    from app.services.ai_service import ai_service

    o, r = _validate_repo(owner, repo)
    tree = await get_repo_tree(actor_id, o, r, ref)
    target_path = path.strip() if path else (tree[0]["path"] if tree else "README.md")
    file_data = await read_repo_file(actor_id, o, r, target_path, ref)
    scan = await scan_repo_file(actor_id, o, r, target_path, ref)

    tree_sample = "\n".join(f"- {item['path']}" for item in tree[:40])
    prompt = (
        f"أنت مطور برمجيات خبير داخل Yemen AI تعمل على مستودع `{o}/{r}` (الفرع `{ref}`).\n"
        f"طلب المستخدم:\n{instruction.strip()}\n\n"
        f"عينة من ملفات المستودع:\n{tree_sample}\n\n"
        f"الملف المستهدف ({target_path}):\n```\n{file_data['content'][:3500]}\n```\n\n"
        f"نتائج الفحص الأمني للملف: {scan['scan'].get('findings_count', 0)} ملاحظة.\n"
        "قدّم خطة التطوير والتعديل المقترح بوضوح مع الكود الجاهز للتطبيق."
    )
    ai_reply = ""
    try:
        res = ai_service.respond(prompt, session_id=f"gh-{o}-{r}", ai_mode="deep")
        if isinstance(res, dict):
            ai_reply = str(res.get("reply") or res.get("answer") or "")
        else:
            ai_reply = str(res or "")
    except (RuntimeError, ValueError, OSError) as exc:
        logger.info("AI repo develop fallback used: %s", exc)

    if not ai_reply.strip():
        ai_reply = (
            f"### تحليل وتطوير `{o}/{r}` (`{target_path}`)\n"
            f"- **الفرع:** `{ref}` | **عدد الملفات المفحوصة في الشجرة:** {len(tree)}\n"
            f"- **نتائج الفحص الأمني SAST:** {scan['scan'].get('findings_count', 0)} ملاحظة\n"
            f"- **التوصية:** راجع التعديل المطلوب (`{instruction.strip()}`), ثم أنشئ فرعاً جديداً وارفعه عبر Commit وافتح Pull Request."
        )

    _record_audit(actor_id, "ai_develop", f"{o}/{r}@{ref}", f"{target_path}: {instruction[:80]}")
    return {
        "repo": f"{o}/{r}",
        "ref": ref,
        "target_path": target_path,
        "file_sha": file_data.get("sha"),
        "tree_count": len(tree),
        "sast_findings": scan["scan"].get("findings_count", 0),
        "reply": ai_reply,
    }


async def ai_plan_multi_file_repo(
    actor_id: str,
    owner: str,
    repo: str,
    *,
    instruction: str,
    paths: list[str] | None = None,
    ref: str = "main",
) -> dict[str, Any]:
    o, r = _validate_repo(owner, repo)
    tree = await get_repo_tree(actor_id, o, r, ref)
    chosen = [p.strip() for p in (paths or []) if p.strip()][:5]
    if not chosen:
        priority = [f["path"] for f in tree if f["path"].endswith((".py", ".js", ".ts", "requirements.txt", "README.md"))]
        chosen = priority[:4] or [f["path"] for f in tree[:3]]

    file_reports = []
    total_findings = 0
    for fp in chosen:
        try:
            sc = await scan_repo_file(actor_id, o, r, fp, ref)
            cnt = int(sc["scan"].get("findings_count", 0))
            total_findings += cnt
            file_reports.append({"path": fp, "sha": sc["file"]["sha"], "findings_count": cnt})
        except (ValueError, RuntimeError) as exc:
            file_reports.append({"path": fp, "error": str(exc), "findings_count": 0})

    _record_audit(actor_id, "ai_multi_plan", f"{o}/{r}@{ref}", f"{len(file_reports)} files, {total_findings} findings")
    plan_lines = [
        f"### خطة التطوير متعددة الملفات لمستودع `{o}/{r}` (`{ref}`)",
        f"- **الهدف:** {instruction.strip()}",
        f"- **الملفات المفحوصة ({len(file_reports)}):** " + ", ".join(f"`{x['path']}`" for x in file_reports),
        f"- **إجمالي ملاحظات SAST:** `{total_findings}`",
        "",
        "#### الخطوات التنفيذية:",
        "1. إنشاء فرع تطوير معزول (`feat/...`).",
        "2. معالجة الملفات ذات الملاحظات الأمنية أو التعديل المطلوب.",
        "3. تنفيذ `Commit & Push` ثم فتح `Pull Request` ودمجه بعد المراجعة.",
    ]
    return {
        "repo": f"{o}/{r}",
        "ref": ref,
        "files_analyzed": file_reports,
        "total_findings": total_findings,
        "plan_markdown": "\n".join(plan_lines),
    }
