"""Portal role authorization and WCAG 2.2 AA browser checks.

The role matrix uses signed test tokens in an isolated test server. It does not
rely on demo accounts or on UI-only hiding of navigation links.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

os.environ["YEMEN_AI_SECRET_KEY"] = "e2e-verification-secret-key-at-least-32-characters"
os.environ["YEMEN_AI_ENV"] = "development"
playwright = pytest.importorskip("playwright.sync_api")
from app.services.auth_service import create_token  # noqa: E402

PORTAL_ACCESS = {
    "admin": {
        "/training", "/developer", "/user", "/dashboard", "/student",
        "/knowledge", "/administration", "/operations",
    },
    "developer": {
        "/training", "/developer", "/user", "/dashboard", "/student",
        "/knowledge", "/operations",
    },
    "trainer": {"/training", "/user", "/student", "/knowledge"},
    "user": {"/user", "/student"},
}
PROTECTED_PORTALS = sorted(set().union(*PORTAL_ACCESS.values()))


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_health(base_url: str, proc: subprocess.Popen[str], timeout: float = 45.0) -> None:
    deadline = time.monotonic() + timeout
    last_error = "health endpoint did not return HTTP 200"
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            output = proc.communicate(timeout=2)[0] or ""
            raise RuntimeError(
                "Yemen AI test server exited before becoming healthy "
                f"(exit={proc.returncode}). Startup output:\\n{output[-12000:]}"
            )
        try:
            with urllib.request.urlopen(f"{base_url}/api/health", timeout=2) as response:
                if response.status == 200:
                    return
                last_error = f"health endpoint returned HTTP {response.status}"
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            time.sleep(0.3)

    proc.terminate()
    try:
        output = proc.communicate(timeout=8)[0] or ""
    except subprocess.TimeoutExpired:
        proc.kill()
        output = proc.communicate(timeout=5)[0] or ""
    raise RuntimeError(
        "Yemen AI test server did not become healthy "
        f"({last_error}; exit={proc.returncode}). Startup output:\\n{output[-12000:]}"
    )


@pytest.fixture(scope="module")
def live_server(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("yemen_ai_portals")
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env.update({
        "YEMEN_AI_ENV": "development",
        "YEMEN_AI_DATA_DIR": str(data_dir),
        "YEMEN_AI_SECRET_KEY": "e2e-verification-secret-key-at-least-32-characters",
        "AI_PROVIDER": "echo",
        "YEMEN_AI_AUTO_TRAIN": "false",
    })
    # Seed synthetic identities in the same disposable SQLite database used by
    # the server. Live JWT validation now requires every token subject to exist.
    subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from app.data import database; "
                "database.initialize_database(); "
                "[database.create_user(f'e2e_{role}', 'test-only-unusable-password-hash', role) "
                "for role in ('admin', 'developer', 'trainer', 'user') "
                "if database.get_user(f'e2e_{role}') is None]"
            ),
        ],
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        _wait_health(base_url, proc)
        yield base_url
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)


def _authenticated_page(browser, base_url: str, role: str):
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    token = create_token(f"e2e_{role}", role)
    context.add_cookies([{
        "name": "yemen_ai_token",
        "value": token,
        "url": base_url,
        "httpOnly": True,
        "sameSite": "Lax",
    }])
    return context, context.new_page()
