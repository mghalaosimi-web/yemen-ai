from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def app_url():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
    )
    url = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Yemen AI server exited with code {process.returncode}")
            try:
                import urllib.request
                with urllib.request.urlopen(url + "/api/health", timeout=2) as response:
                    if response.status == 200:
                        break
            except Exception:
                time.sleep(0.5)
        else:
            raise RuntimeError("Yemen AI server did not become healthy within 90 seconds")
        yield url
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


@pytest.fixture
def browser_page(app_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.route("**/api/auth/me", lambda route: route.fulfill(
            status=401, content_type="application/json",
            body=json.dumps({"detail": "Guest session"}),
        ))
        page.route("**/api/auth/guest", lambda route: route.fulfill(
            status=200, content_type="application/json",
            body=json.dumps({"ok": True, "guest": True}),
        ))
        page.route("**/api/drive/status", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps({"connected": False}),
        ))
        page.route("**/api/github/status", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps({"connected": False}),
        ))
        page.route("**/api/capabilities/plugins", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps({"plugins": []}),
        ))
        page.route("**/api/capabilities/projects", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps({"projects": []}),
        ))
        page.route("**/api/chat/documents", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps({"documents": []}),
        ))
        page.route("**/api/conversations", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps({"conversations": []}),
        ))
        page.route("**/api/capabilities/memory-snapshot", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps({"notes": []}),
        ))
        page.route("**/api/capabilities/watchers", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps({"watchers": []}),
        ))
        page.goto(app_url + "/assistant", wait_until="domcontentloaded", timeout=45000)
        page.locator("#message").wait_for(state="visible", timeout=20000)
        page.page_errors = page_errors
        yield page
        context.close()
        browser.close()


def install_chat_mock(page, reply="E2E assistant reply"):
    calls: list[dict] = []

    def handler(route):
        calls.append(json.loads(route.request.post_data or "{}"))
        route.fulfill(status=200, content_type="application/json", body=json.dumps({
            "reply": reply, "sources": [],
        }))

    page.route("**/api/chat", handler)
    return calls


def test_canonical_assistant_route_uses_reference_dom_without_runtime_errors(browser_page):
    page = browser_page
    assert "Yemen AI" in page.title()
    for selector in (
        "#sidebar", "#newChatBtn", "#chatScroll", "#messagesList", "#message",
        "#sendMessage", "#voiceRecordButton", "#aiModeBtn", "#hiddenFileInput",
        "#openSettingsBtn", "#mobileMenuBtn", "#accountModal",
    ):
        assert page.locator(selector).count() == 1, f"Missing reference DOM contract: {selector}"
    assert page.locator("#message").is_visible()
    assert page.locator("#sendMessage").is_visible()
    assert page.locator("#voiceRecordButton").is_visible()
    assert not page.page_errors


def test_reference_brand_navigation_and_composer_have_accessible_names(browser_page):
    page = browser_page
    assert "Yemen AI" in page.locator("#sidebar").inner_text()
    assert page.locator("#message").get_attribute("aria-label") == "رسالتك إلى Yemen AI"
    assert page.locator("#sendMessage").get_attribute("aria-label")
    assert page.locator("#voiceRecordButton").get_attribute("aria-label")
    assert page.locator("#messagesList").get_attribute("role") == "log"
    assert page.locator("#messagesList").get_attribute("aria-live") == "polite"
    assert page.locator("#sidebar").get_attribute("aria-label") == "التنقل الرئيسي"


def test_chat_submission_uses_the_live_api_payload_and_renders_server_reply(browser_page):
    page = browser_page
    calls = install_chat_mock(page)
    message = "اختبار إرسال رسالة من DOM الفعلي"
    page.locator("#message").fill(message)
    page.locator("#sendMessage").click()
    page.get_by_text("E2E assistant reply", exact=True).wait_for(timeout=15000)
    assert len(calls) == 1
    assert calls[0]["message"] == message
    assert calls[0]["ai_mode"] == "fast"
    assert calls[0]["retrieval_mode"] == "automatic"
    assert calls[0]["session_id"]
    assert calls[0]["document_id"] is None


@pytest.mark.parametrize(("mode", "api_mode"), [("DEEP", "deep"), ("AGENT", "agent")])
def test_deep_and_agent_modes_are_selected_and_sent_to_the_backend(browser_page, mode, api_mode):
    page = browser_page
    calls = install_chat_mock(page)
    page.locator("#aiModeBtn").click()
    page.locator('#modePopover [data-mode="' + mode + '"]').click()
    assert mode in page.locator("#aiModeLabel").inner_text()
    page.locator("#message").fill("اختبار وضع " + mode)
    page.locator("#sendMessage").click()
    page.get_by_text("E2E assistant reply", exact=True).wait_for(timeout=15000)
    assert calls[0]["ai_mode"] == api_mode


def test_document_upload_uses_the_real_upload_endpoint_and_attaches_server_id(browser_page):
    page = browser_page
    uploads: list[dict] = []

    def upload_handler(route):
        uploads.append({"method": route.request.method, "content_type": route.request.headers.get("content-type", "")})
        route.fulfill(status=200, content_type="application/json", body=json.dumps({
            "document_id": "doc-ui-regression", "filename": "notes.txt",
        }))

    page.route("**/api/chat/documents/upload", upload_handler)
    with page.expect_response(lambda response: response.url.endswith("/api/chat/documents/upload") and response.request.method == "POST") as upload_response:
        page.locator("#hiddenFileInput").set_input_files({
            "name": "notes.txt", "mimeType": "text/plain",
            "buffer": "محتوى موثق للاختبار".encode("utf-8"),
        })
    response = upload_response.value
    assert response.status == 200
    assert response.json()["document_id"] == "doc-ui-regression"
    assert len(uploads) == 1
    assert uploads[0]["method"] == "POST"
    assert "multipart/form-data" in uploads[0]["content_type"]

    calls = install_chat_mock(page, reply="تم تحليل المستند")
    page.locator("#message").fill("لخص المستند المرفق")
    page.locator("#sendMessage").click()
    page.get_by_text("تم تحليل المستند", exact=True).wait_for(timeout=15000)
    assert calls[0]["document_id"] == "doc-ui-regression"
    assert calls[0]["retrieval_mode"] == "automatic"


def test_chat_api_failure_is_rendered_as_failure_not_a_fake_answer(browser_page):
    page = browser_page
    page.route("**/api/chat", lambda route: route.fulfill(
        status=503, content_type="application/json",
        body=json.dumps({"detail": "backend unavailable for regression test"}),
    ))
    page.locator("#message").fill("طلب يجب أن يفشل بوضوح")
    page.locator("#sendMessage").click()
    page.get_by_text("backend unavailable for regression test", exact=False).wait_for(timeout=15000)
    assert "E2E assistant reply" not in page.locator("#messagesList").inner_text()


def test_language_and_theme_controls_switch_rtl_ltr_and_dark_light(browser_page):
    page = browser_page
    assert page.locator("html").get_attribute("dir") == "rtl"
    assert page.locator("html").get_attribute("data-theme") == "dark"
    page.locator("#openSettingsBtn").click()
    page.locator('[data-set-item="general"]').click()
    page.locator("#genLangRow").click()
    assert page.locator("html").get_attribute("dir") == "ltr"
    page.locator("#genThemeRow").click()
    assert page.locator("html").get_attribute("data-theme") == "light"
    page.locator("#genLangRow").click()
    assert page.locator("html").get_attribute("dir") == "rtl"


def test_mobile_navigation_and_new_chat_controls_are_operable(browser_page):
    page = browser_page
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator("#mobileMenuBtn").click()
    assert "mobile-open" in (page.locator("#sidebar").get_attribute("class") or "")
    page.locator("#newChatBtn").click()
    assert page.locator("#message").is_visible()


@pytest.mark.parametrize("width", [320, 360, 390, 430, 768, 1280])
def test_composer_and_primary_actions_fit_supported_viewports(browser_page, width):
    page = browser_page
    page.set_viewport_size({"width": width, "height": 844})
    assert page.locator("#message").is_visible()
    assert page.locator("#sendMessage").is_visible()
    assert page.locator("#voiceRecordButton").is_visible()
    overflow = page.evaluate("() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1")
    assert not overflow, f"Unexpected horizontal overflow at {width}px"


def test_voice_without_speech_recognition_does_not_create_a_fake_transcript(browser_page):
    page = browser_page
    page.add_init_script("""
      Object.defineProperty(window, 'SpeechRecognition', { configurable: true, value: undefined });
      Object.defineProperty(window, 'webkitSpeechRecognition', { configurable: true, value: undefined });
    """)
    page.reload(wait_until="domcontentloaded")
    page.locator("#message").wait_for(state="visible", timeout=15000)
    page.locator("#voiceRecordButton").click()
    page.get_by_text("متصفحك لا يدعم التفريغ الصوتي المباشر", exact=False).wait_for(timeout=10000)
    assert page.locator("#message").input_value() == ""
    assert page.locator("#yaiRecBar").count() == 0


def test_markdown_reply_preserves_code_and_prose(browser_page):
    page = browser_page
    fence = chr(96) * 3
    reply = "### مثال" + chr(10) + chr(10) + fence + "javascript" + chr(10) + "const status = " + chr(34) + "ok" + chr(34) + ";" + chr(10) + fence + chr(10) + chr(10) + "نهاية المثال."
    install_chat_mock(page, reply=reply)
    page.locator("#message").fill("اعرض مثال كود")
    page.locator("#sendMessage").click()
    page.get_by_text('const status = "ok";', exact=False).wait_for(timeout=15000)
    assert "نهاية المثال." in page.locator("#messagesList").inner_text()


def test_first_visit_can_switch_between_login_registration_and_guest_assistant(browser_page, app_url):
    page = browser_page
    page.goto(app_url + "/login", wait_until="domcontentloaded")
    page.locator("#loginForm").wait_for(state="visible")
    assert page.locator("#registerForm").is_hidden()
    page.locator('[data-auth-mode="register"]').click()
    assert page.locator("#registerForm").is_visible()
    page.locator('[data-auth-mode="login"]').click()
    assert page.locator("#loginForm").is_visible()


def test_registration_validation_prevents_invalid_requests(browser_page, app_url):
    page = browser_page
    page.goto(app_url + "/login", wait_until="domcontentloaded")
    page.locator('[data-auth-mode="register"]').click()
    calls: list[dict] = []

    def register_handler(route):
        calls.append(json.loads(route.request.post_data or "{}"))
        route.fulfill(status=201, content_type="application/json", body=json.dumps({
            "access_token": "not-used", "user": {"username": "test_user", "role": "user"},
        }))

    page.route("**/api/auth/register", register_handler)
    page.locator("#registerUsername").fill("ab")
    page.locator("#registerPassword").fill("short")
    page.locator("#registerPasswordConfirm").fill("different")
    page.locator("#registerForm button[type=submit]").click()
    assert calls == []
    assert page.locator("#registerUsernameError").is_visible() or page.locator("#registerPasswordError").is_visible() or page.locator("#registerConfirmError").is_visible()


def test_login_failure_is_reported_without_fake_authentication(browser_page, app_url):
    page = browser_page
    page.goto(app_url + "/login", wait_until="domcontentloaded")
    calls: list[dict] = []

    def login_handler(route):
        calls.append(json.loads(route.request.post_data or "{}"))
        route.fulfill(status=401, content_type="application/json", body=json.dumps({"detail": "Invalid credentials"}))

    page.route("**/api/auth/login", login_handler)
    page.locator("#username").fill("wrong_user")
    page.locator("#password").fill("wrong_password")
    page.locator("#loginForm button[type=submit]").click()
    page.locator("#loginStatus").get_by_text("Invalid credentials", exact=True).wait_for(timeout=10000)
    assert calls
    assert page.locator("#loginForm").is_visible()


def test_registration_success_uses_existing_auth_endpoint(browser_page, app_url):
    page = browser_page
    page.goto(app_url + "/login", wait_until="domcontentloaded")
    page.locator('[data-auth-mode="register"]').click()
    calls: list[dict] = []

    def register_handler(route):
        payload = json.loads(route.request.post_data or "{}")
        calls.append(payload)
        route.fulfill(
            status=201,
            headers={"Set-Cookie": "yemen_ai_token=ui-register-token; Path=/; HttpOnly; SameSite=Lax"},
            content_type="application/json",
            body=json.dumps({"access_token": "ui-register-token", "token_type": "bearer", "user": {"username": payload["username"], "role": "user"}}),
        )

    page.route("**/api/auth/register", register_handler)
    page.locator("#registerUsername").fill("ui_regression_user")
    page.locator("#registerPassword").fill("secure-ui-password")
    page.locator("#registerPasswordConfirm").fill("secure-ui-password")
    page.locator("#registerForm button[type=submit]").click()
    page.wait_for_url("**/assistant", timeout=15000)
    assert calls == [{"username": "ui_regression_user", "password": "secure-ui-password"}]


def test_login_success_uses_existing_auth_endpoint(browser_page, app_url):
    page = browser_page
    page.goto(app_url + "/login?next=%2Fassistant", wait_until="domcontentloaded")
    calls: list[dict] = []

    def login_handler(route):
        payload = json.loads(route.request.post_data or "{}")
        calls.append(payload)
        route.fulfill(
            status=200,
            headers={"Set-Cookie": "yemen_ai_token=ui-login-token; Path=/; HttpOnly; SameSite=Lax"},
            content_type="application/json",
            body=json.dumps({"access_token": "ui-login-token", "token_type": "bearer", "user": {"username": payload["username"], "role": "user"}}),
        )

    page.route("**/api/auth/login", login_handler)
    page.locator("#username").fill("ui_regression_user")
    page.locator("#password").fill("secure-ui-password")
    page.locator("#loginForm button[type=submit]").click()
    page.wait_for_url("**/assistant", timeout=15000)
    assert calls == [{"username": "ui_regression_user", "password": "secure-ui-password"}]


def test_pwa_manifest_and_service_worker_are_served(browser_page, app_url):
    page = browser_page
    manifest = page.request.get(app_url + "/manifest.webmanifest")
    worker = page.request.get(app_url + "/sw.js")
    assert manifest.status == 200
    assert worker.status == 200


def test_primary_touch_targets_meet_wcag_22_minimum(browser_page):
    page = browser_page
    for selector in ("#sendMessage", "#voiceRecordButton", "#aiModeBtn"):
        rect = page.locator(selector).bounding_box()
        assert rect is not None
        assert rect["width"] >= 24 and rect["height"] >= 24, f"Touch target too small: {selector}"


def test_admin_and_devops_do_not_report_local_simulated_success_or_unverified_metrics():
    devops_html = (ROOT / "app" / "static" / "06-developer-operations.html").read_text(encoding="utf-8")
    devops_runtime = (ROOT / "app" / "static" / "js" / "dev-ops-runtime.js").read_text(encoding="utf-8")
    admin_html = (ROOT / "app" / "static" / "05-administration.html").read_text(encoding="utf-8")
    admin_runtime = (ROOT / "app" / "static" / "js" / "admin-command-runtime.js").read_text(encoding="utf-8")

    assert "w.cpu = 14" not in devops_html
    assert "w.queue = 0" not in devops_html
    assert "job.progress = 100" not in devops_html
    assert 'data-retry-job="' + chr(36) + '{j.id}" type="button" disabled' in devops_html
    assert 'progress: j.status === "completed" ? 100 : 50' not in devops_runtime
    assert "progress_percent ?? j.progress" in devops_runtime
    assert "99.98%" not in admin_html
    assert "428 ms" not in admin_html
    assert "automationRules: []" in admin_html
    assert "لم أحتسب أرقاماً تقديرية" in admin_html
    assert "tokensK: Number(counts.messages || 0)" not in admin_runtime
    assert "tokensK: null" in admin_runtime


def test_reference_ui_does_not_fabricate_chat_success_and_exposes_accessible_states():
    reference = (ROOT / "reference" / "yemen-ai.html").read_text(encoding="utf-8")

    assert "تمت المعالجة بوضع" not in reference
    assert "نتيجة الربط مع Google Drive" not in reference
    assert "نتيجة فحص GitHub Workspace" not in reference
    assert "تم تجهيز المشهد بنجاح" not in reference
    assert "لم يتم إنشاء رد تجريبي" in reference
    assert 'role="log"' in reference
    assert 'aria-live="polite"' in reference
    assert 'aria-label="رسالتك إلى Yemen AI"' in reference
    assert 'aria-label="التنقل الرئيسي"' in reference
    assert 'aria-pressed="false"' in reference


def test_reference_ui_updates_mobile_and_voice_accessible_state_in_handlers():
    reference = (ROOT / "reference" / "yemen-ai.html").read_text(encoding="utf-8")

    assert 'setAttribute("aria-expanded", "true")' in reference
    assert 'setAttribute("aria-expanded", "false")' in reference
    assert 'setAttribute("aria-label", "إغلاق قائمة التنقل")' in reference
    assert 'setAttribute("aria-pressed", "true")' in reference
    assert 'setAttribute("aria-pressed", "false")' in reference
