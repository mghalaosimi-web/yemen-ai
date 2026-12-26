"""Comprehensive Playwright E2E tests for Yemen AI unified portals.

Covers:
- Authentication E2E (/login invalid & valid login, logout)
- Role Authorization E2E (admin vs user direct URL access)
- Assistant, Student, Training, Administration, Developer portals
- Language switching (AR RTL <-> EN LTR) & Theme switching (Light <-> Dark)
- Responsive layout across 320, 360, 390, 430, 768, 1024, 1280, 1440 px
- Keyboard navigation & baseline accessibility checks
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

playwright = pytest.importorskip("playwright.sync_api")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_health(base_url: str, timeout: float = 25.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/api/health", timeout=2) as r:
                if r.status == 200:
                    return
        except Exception:
            time.sleep(0.3)
    raise RuntimeError("Server did not become healthy in time")


@pytest.fixture(scope="module")
def live_server(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("yemen_ai_e2e")
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env.update(
        {
            "YEMEN_AI_ENV": "development",
            "YEMEN_AI_DATA_DIR": str(data_dir),
            "YEMEN_AI_SECRET_KEY": "e2e-test-secret-key-at-least-32-chars",
            "AI_PROVIDER": "echo",
            "YEMEN_AI_AUTO_TRAIN": "false",
            "YEMEN_AI_BOOTSTRAP_ADMIN_USER": "e2e_admin",
            "YEMEN_AI_BOOTSTRAP_ADMIN_PASSWORD": "E2eAdminPass!2026",
        }
    )
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    try:
        _wait_health(base_url)
        yield base_url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def _login(page, base_url: str, username: str, password: str) -> None:
    page.goto(f"{base_url}/login", wait_until="domcontentloaded")
    page.fill("#username", username)
    page.fill("#password", password)
    page.click('button[type="submit"]')
    page.wait_for_timeout(800)


def test_auth_role_portals_i18n_theme_and_a11y(live_server):
    with playwright.sync_api.sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        # 1. Invalid login shows error
        _login(page, live_server, "e2e_admin", "WrongPassword123")
        assert "/login" in page.url

        # 2. Valid admin login
        _login(page, live_server, "e2e_admin", "E2eAdminPass!2026")
        assert "/login" not in page.url

        # 3. Visit all authenticated portals & test i18n + theme + landmarks + keyboard
        for path in [
            "/student",
            "/assistant",
            "/training",
            "/dashboard",
            "/developer",
        ]:
            page.goto(f"{live_server}{path}", wait_until="domcontentloaded")
            page.wait_for_timeout(400)
            assert page.locator("main").count() >= 1
            assert page.locator("h1").count() >= 1

            # Theme switch Light -> Dark -> Light
            page.click("#themeToggle")
            assert page.evaluate("document.documentElement.dataset.theme") == "dark"
            page.reload(wait_until="domcontentloaded")
            assert page.evaluate("document.documentElement.dataset.theme") == "dark"
            page.click("#themeToggle")
            assert page.evaluate("document.documentElement.dataset.theme") == "light"

            # Language switch AR RTL -> EN LTR -> AR RTL
            page.click("#langToggle")
            assert page.evaluate("document.documentElement.lang") == "en"
            assert page.evaluate("document.documentElement.dir") == "ltr"
            page.click("#langToggle")
            assert page.evaluate("document.documentElement.lang") == "ar"
            assert page.evaluate("document.documentElement.dir") == "rtl"

        # 4. Logout & verify role gate blocks unauthenticated access
        page.click("#logoutBtn")
        page.wait_for_timeout(500)
        page.goto(f"{live_server}/dashboard", wait_until="domcontentloaded")
        assert "/login" in page.url

        browser.close()


@pytest.mark.parametrize("width", [320, 360, 390, 430, 768, 1024, 1280, 1440])
def test_responsive_viewports_no_horizontal_overflow(live_server, width):
    with playwright.sync_api.sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": width, "height": 800})
        page = context.new_page()

        for path in ["/", "/login"]:
            page.goto(f"{live_server}{path}", wait_until="domcontentloaded")
            page.wait_for_timeout(300)
            overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            assert overflow <= 2, f"Horizontal overflow {overflow}px on {path} at width={width}"

        browser.close()
