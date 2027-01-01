"""Tests for secure GitHub Repository Connector & Development Workspace."""

from __future__ import annotations

import base64

from fastapi.testclient import TestClient

from app.main import app
from app.services.auth_service import create_token


def _login_user(_client: TestClient) -> dict[str, str]:
    return {"yemen_ai_token": create_token("dev-yemen", "developer")}


def test_github_workspace_security_and_workflow(tmp_path, monkeypatch):
    import app.services.github_workspace as gh_mod

    monkeypatch.setattr(gh_mod, "_STATE_PATH", tmp_path / "gh_conn.json")

    class FakeResp:
        def __init__(self, status_code: int, json_data=None, headers=None):
            self.status_code = status_code
            self._json = json_data or {}
            self.headers = headers or {}

        def json(self):
            return self._json

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url, params=None, headers=None):
            if url.endswith("/user"):
                return FakeResp(200, {"login": "dev-yemen", "avatar_url": "https://example.com/a.png"}, {"x-oauth-scopes": "repo"})
            if url.endswith("/user/repos"):
                return FakeResp(200, [{"full_name": "dev-yemen/demo", "name": "demo", "owner": {"login": "dev-yemen"}, "default_branch": "main"}])
            if url.endswith("/search/repositories"):
                return FakeResp(200, {"items": [{"full_name": "mghalaosimi-web/yemen-ai", "description": "Yemen AI", "stargazers_count": 42, "language": "Python", "default_branch": "main", "html_url": "https://github.com/mghalaosimi-web/yemen-ai"}]})
            if "/git/trees/" in url:
                return FakeResp(200, {"tree": [{"path": "app.py", "type": "blob", "size": 42}]})
            if url.endswith("/pulls"):
                return FakeResp(200, [{"number": 7, "title": "Fix shell=True", "state": "open", "head": {"ref": "feat/fix"}, "base": {"ref": "main"}, "html_url": "https://github.com/dev-yemen/demo/pull/7", "user": {"login": "dev-yemen"}}])
            if "/contents/" in url:
                raw = base64.b64encode(b"import subprocess\nsubprocess.run('ls', shell=True)\n").decode("ascii")
                return FakeResp(200, {"sha": "abc123", "size": 42, "content": raw, "html_url": "https://github.com/dev-yemen/demo/blob/main/app.py"})
            if "/git/ref/heads/" in url:
                return FakeResp(200, {"object": {"sha": "base999"}})
            return FakeResp(200, [])

        async def post(self, url, headers=None, json=None):
            if url.endswith("/git/refs"):
                return FakeResp(201, {"ref": json["ref"]})
            if url.endswith("/pulls"):
                return FakeResp(201, {"number": 7, "html_url": "https://github.com/dev-yemen/demo/pull/7", "state": "open"})
            return FakeResp(200, {})

        async def put(self, url, headers=None, json=None):
            if url.endswith("/merge"):
                return FakeResp(200, {"merged": True, "sha": "merge999", "message": "Pull Request successfully merged"})
            return FakeResp(201, {"commit": {"sha": "commit777"}})

    monkeypatch.setattr(gh_mod.httpx, "AsyncClient", FakeClient)

    client = TestClient(app)

    # 1. Guest status is safe & disconnected
    r_guest = client.get("/api/github/status")
    assert r_guest.status_code == 200
    assert r_guest.json()["connected"] is False

    # 2. Path traversal blocked
    r_bad = client.get("/api/github/repos/dev-yemen/demo/file", params={"path": "../../etc/passwd"})
    assert r_bad.status_code == 400

    # 3. Connect as authenticated user with write permission
    cookies = _login_user(client)
    secret_tok = "ghp_super_secret_token_123456"
    r_conn = client.post(
        "/api/github/connect",
        cookies=cookies,
        json={"token": secret_tok, "write_enabled": True, "default_repo": "dev-yemen/demo"},
    )
    assert r_conn.status_code == 200
    assert r_conn.json()["github"]["login"] == "dev-yemen"
    assert secret_tok not in r_conn.text
    assert secret_tok not in (tmp_path / "gh_conn.json").read_text(encoding="utf-8")

    # 4. Scan repo file with SAST
    r_scan = client.post("/api/github/repos/dev-yemen/demo/scan", cookies=cookies, json={"path": "app.py", "ref": "main"})
    assert r_scan.status_code == 200
    assert r_scan.json()["scan"]["findings_count"] >= 1

    # 5. Unconfirmed commit is blocked
    r_unconf = client.post(
        "/api/github/repos/dev-yemen/demo/commit",
        cookies=cookies,
        json={"branch": "feat/fix", "path": "app.py", "content": "print('ok')\n", "message": "fix", "confirm": False},
    )
    assert r_unconf.status_code == 403

    # 6. Confirmed branch -> commit -> PR works
    r_br = client.post(
        "/api/github/repos/dev-yemen/demo/branch",
        cookies=cookies,
        json={"new_branch": "feat/fix", "from_branch": "main", "confirm": True},
    )
    assert r_br.status_code == 200

    r_cm = client.post(
        "/api/github/repos/dev-yemen/demo/commit",
        cookies=cookies,
        json={"branch": "feat/fix", "path": "app.py", "content": "print('ok')\n", "message": "fix shell=True", "sha": "abc123", "confirm": True},
    )
    assert r_cm.status_code == 200
    assert r_cm.json()["commit_sha"] == "commit777"

    r_pr = client.post(
        "/api/github/repos/dev-yemen/demo/pr",
        cookies=cookies,
        json={"title": "Fix shell=True", "head": "feat/fix", "base": "main", "confirm": True},
    )
    assert r_pr.status_code == 200
    assert r_pr.json()["number"] == 7

    # 7. Search GitHub projects & AI-assisted repo development
    r_search = client.get("/api/github/search", params={"q": "yemen ai"})
    assert r_search.status_code == 200
    assert r_search.json()["items"][0]["full_name"] == "mghalaosimi-web/yemen-ai"

    r_aidev = client.post(
        "/api/github/repos/dev-yemen/demo/ai-develop",
        cookies=cookies,
        json={"instruction": "Fix shell=True security issue", "path": "app.py", "ref": "main"},
    )
    assert r_aidev.status_code == 200
    assert r_aidev.json()["sast_findings"] >= 1
    assert r_aidev.json()["reply"]

    # 8. List & merge Pull Request (confirmation required)
    r_pulls = client.get("/api/github/repos/dev-yemen/demo/pulls", cookies=cookies)
    assert r_pulls.status_code == 200
    assert r_pulls.json()["pulls"][0]["number"] == 7

    r_merge_unconf = client.post(
        "/api/github/repos/dev-yemen/demo/pulls/7/merge",
        cookies=cookies,
        json={"merge_method": "squash", "confirm": False},
    )
    assert r_merge_unconf.status_code == 403

    r_merge = client.post(
        "/api/github/repos/dev-yemen/demo/pulls/7/merge",
        cookies=cookies,
        json={"merge_method": "squash", "confirm": True},
    )
    assert r_merge.status_code == 200
    assert r_merge.json()["merged"] is True

    # 9. Disconnect revokes token
    r_disc = client.post("/api/github/disconnect", cookies=cookies)
    assert r_disc.status_code == 200
    assert r_disc.json()["github"]["connected"] is False
