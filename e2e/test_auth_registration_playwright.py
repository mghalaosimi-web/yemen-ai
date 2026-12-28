from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def isolated_auth_url(tmp_path):
    """Run the real API against a fresh SQLite database owned by this test."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    db_path = tmp_path / "yemen-ai-auth-e2e.sqlite3"
    bootstrap = (
        "import app.data.database as database\n"
        f"database.DB_PATH = __import__('pathlib').Path({str(db_path)!r})\n"
        "import uvicorn\n"
        f"uvicorn.run('app.main:app', host='127.0.0.1', port={port}, log_level='error')\n"
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    env["YEMEN_AI_ENV"] = "development"
    env["YEMEN_AI_SECRET_KEY"] = "e2e-isolated-secret-never-use-in-production"
    env["YEMEN_AI_COOKIE_SECURE"] = "false"
    process = subprocess.Popen(
        [sys.executable, "-c", bootstrap],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )
    url = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Isolated Yemen AI server exited with {process.returncode}")
            try:
                import urllib.request

                with urllib.request.urlopen(url + "/api/health", timeout=2) as response:
                    if response.status == 200:
                        break
            except Exception:
                time.sleep(0.5)
        else:
            raise RuntimeError("Isolated Yemen AI server did not become healthy")
        yield url
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def test_real_registration_validation_duplicate_and_case_insensitive_login(isolated_auth_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page_errors: list[str] = []
        register_requests: list[dict] = []
        observed_register_requests: list[str] = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.on("request", lambda request: observed_register_requests.append(request.url) if request.url.endswith("/api/auth/register") else None)
        page.goto(isolated_auth_url + "/assistant", wait_until="networkidle", timeout=45000)

        page.locator("#accountFooterBtn").click()
        page.locator("#authModalBody #switchAuthModeBtn").click()
        page.locator("#authName").wait_for(state="visible")
        assert page.locator("#authEmail").count() == 0
        assert page.locator("#authModalBody #authName").count() == 1

        page.locator("#authName").fill("ab")
        page.locator("#authPass").fill("secure-pass-123")
        page.locator("#authPassConfirm").fill("secure-pass-123")
        page.locator("#authSubmitBtn").click()
        assert "3" in page.locator("#authError").inner_text()
        assert page.locator("#authName").evaluate("(el) => el === document.activeElement")
        assert not observed_register_requests, "Invalid usernames must be rejected before the API request"

        page.locator("#authName").fill("E2E_Frontend_User")
        page.locator("#authPassConfirm").fill("different-pass")
        page.locator("#authSubmitBtn").click()
        mismatch = page.locator("#authError").inner_text()
        assert "متطابقتين" in mismatch or "match" in mismatch.lower()
        assert not observed_register_requests, "Mismatched passwords must not reach the API"

        def delayed_real_registration(route):
            register_requests.append({"url": route.request.url, "method": route.request.method, "body": route.request.post_data})
            time.sleep(0.35)
            response = route.fetch()
            route.fulfill(response=response)

        page.route("**/api/auth/register", delayed_real_registration)
        page.locator("#authPassConfirm").fill("secure-pass-123")
        with page.expect_navigation(wait_until="networkidle", timeout=45000):
            page.evaluate(
                "() => { const button = document.querySelector('#authSubmitBtn'); button.click(); button.click(); }"
            )
        assert len(register_requests) == 1, "The UI must submit one registration request only"
        assert '"username":"e2e_frontend_user"' in (register_requests[0]["body"] or "").replace(" ", "")

        page.locator("#accountFooterBtn").click()
        page.locator("#logoutBtn").wait_for(state="visible")
        assert "e2e_frontend_user" in page.locator("#authModalBody").inner_text()
        with page.expect_navigation(wait_until="networkidle", timeout=45000):
            page.locator("#logoutBtn").click()

        page.locator("#accountFooterBtn").click()
        page.locator("#switchAuthModeBtn").click()
        page.locator("#authName").fill("E2E_FRONTEND_USER")
        page.locator("#authPass").fill("secure-pass-123")
        page.locator("#authPassConfirm").fill("secure-pass-123")
        page.locator("#authSubmitBtn").click()
        assert "مستخدم بالفعل" in page.locator("#authError").inner_text()

        page.locator("#switchAuthModeBtn").click()
        page.locator("#authEmail").fill("E2E_FRONTEND_USER")
        page.locator("#authPass").fill("secure-pass-123")
        with page.expect_navigation(wait_until="networkidle", timeout=45000):
            page.locator("#authSubmitBtn").click()
        page.locator("#accountFooterBtn").click()
        page.locator("#logoutBtn").wait_for(state="visible")
        assert "e2e_frontend_user" in page.locator("#authModalBody").inner_text()
        assert not page_errors, "\n".join(page_errors)
        browser.close()
