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
            body=json.dumps({"detail": "Authentication required"}),
        ))
        page.route("**/api/auth/google/status", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps({"enabled": False}),
        ))
        page.route("**/api/ai/modes", lambda route: route.fulfill(
            status=200, content_type="application/json",
            body=json.dumps({"modes": {
                "fast": {"enabled": True, "configured": True},
                "deep": {"enabled": True, "configured": True},
                "agent": {"enabled": True, "configured": True},
            }}),
        ))
        page.route("**/api/conversations", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps({"conversations": []}),
        ))
        page.route("**/api/chat/documents", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps({"documents": []}),
        ))
        page.goto(app_url + "/assistant", wait_until="networkidle", timeout=45000)
        page.locator("#message").wait_for(state="visible", timeout=15000)
        page.page_errors = page_errors
        yield page
        context.close()
        browser.close()


def install_chat_mock(page, reply="E2E assistant reply"):
    calls: list[dict] = []

    def handler(route):
        payload = json.loads(route.request.post_data or "{}")
        calls.append(payload)
        route.fulfill(status=200, content_type="application/json", body=json.dumps({
            "reply": reply, "sources": [], "usage": {"daily_limit": 8},
        }))

    page.route("**/api/chat", handler)
    return calls


def test_canonical_assistant_page_matches_served_dom_and_has_no_runtime_errors(browser_page):
    page = browser_page
    assert "Yemen AI" in page.title()
    for selector in (
        "#chatSidebar", "#newConversation", "#chatScrollArea", "#messages",
        "#message", "#chatForm", "#sendMessage", "#voiceRecordButton",
        "#aiMode", "#fileUpload", "#themeToggle", "#langToggle", "#authModal",
    ):
        assert page.locator(selector).count() == 1, f"Missing production DOM contract: {selector}"
    assert page.locator("#message").is_visible()
    assert page.locator("#sendMessage").is_visible()
    assert page.locator("#voiceRecordButton").is_visible()
    assert not page.page_errors


def test_assistant_shell_keeps_brand_navigation_and_accessible_composer(browser_page):
    page = browser_page
    assert "Yemen AI" in page.locator("body").inner_text()
    assert page.locator("#chatSidebar").get_attribute("aria-label")
    assert page.locator("#message").get_attribute("aria-label")
    assert page.locator("#sendMessage").get_attribute("aria-label")
    assert page.locator("#voiceRecordButton").get_attribute("aria-label")
    assert page.locator("#messages").get_attribute("aria-live") == "polite"
    assert page.locator("#chatForm").count() == 1


def test_chat_submission_uses_real_chat_contract_and_renders_server_reply(browser_page):
    page = browser_page
    calls = install_chat_mock(page)
    message = "اختبار إرسال رسالة من الواجهة الفعلية"
    page.locator("#message").fill(message)
    page.locator("#sendMessage").click()
    page.get_by_text("E2E assistant reply").wait_for(timeout=15000)
    assert len(calls) == 1
    assert calls[0]["message"] == message
    assert calls[0]["ai_mode"] == "fast"
    assert calls[0]["retrieval_mode"] == "automatic"
    assert calls[0]["session_id"]
    assert page.locator("#chatForm").get_attribute("aria-busy") == "false"


def test_flash_deep_and_agent_selector_sends_selected_mode(browser_page):
    page = browser_page
    calls = install_chat_mock(page)
    mode = page.locator("#aiMode")
    assert {mode.locator("option").nth(i).get_attribute("value") for i in range(mode.locator("option").count())} == {"fast", "deep", "agent"}
    mode.select_option("deep")
    page.locator("#message").fill("اختبار الوضع المتعمق")
    page.locator("#sendMessage").click()
    page.get_by_text("E2E assistant reply").wait_for(timeout=15000)
    assert calls[0]["ai_mode"] == "deep"


def test_unconfigured_ai_modes_are_disabled_by_backend_capability_contract(browser_page):
    page = browser_page
    page.route("**/api/ai/modes", lambda route: route.fulfill(
        status=200, content_type="application/json",
        body=json.dumps({"modes": {
            "fast": {"enabled": True, "configured": True},
            "deep": {"enabled": False, "configured": False},
            "agent": {"enabled": True, "configured": True},
        }}),
    ))
    page.reload(wait_until="networkidle")
    assert page.locator('#aiMode option[value="deep"]').is_disabled()
    assert page.locator("#aiMode").is_enabled()


def test_document_upload_uses_existing_endpoint_and_attaches_returned_document_id(browser_page):
    page = browser_page
    page.locator("body").evaluate("(el) => el.dataset.authenticated = 'true'")
    uploads: list[dict] = []

    def upload_handler(route):
        uploads.append({
            "method": route.request.method,
            "content_type": route.request.headers.get("content-type", ""),
        })
        route.fulfill(status=200, content_type="application/json", body=json.dumps({
            "document_id": "doc-ui-regression", "filename": "notes.txt", "pages": 1,
        }))

    page.route("**/api/chat/documents", upload_handler)
    page.locator("#fileUpload").set_input_files({
        "name": "notes.txt", "mimeType": "text/plain",
        "buffer": "محتوى موثق للاختبار".encode("utf-8"),
    })
    page.get_by_text("notes.txt", exact=False).wait_for(timeout=10000)
    assert len(uploads) == 1
    assert uploads[0]["method"] == "POST"
    assert "multipart/form-data" in uploads[0]["content_type"]
    calls = install_chat_mock(page, reply="تم تحليل المستند")
    page.locator("#message").fill("لخص المستند")
    page.locator("#sendMessage").click()
    page.get_by_text("تم تحليل المستند").wait_for(timeout=15000)
    assert calls[0]["document_id"] == "doc-ui-regression"
    assert calls[0]["retrieval_mode"] == "selected_document_only"


def test_chat_api_failure_is_visible_and_never_replaced_with_success_answer(browser_page):
    page = browser_page
    page.route("**/api/chat", lambda route: route.fulfill(
        status=503, content_type="application/json",
        body=json.dumps({"detail": "backend unavailable for regression test"}),
    ))
    page.locator("#message").fill("طلب يجب أن يفشل بوضوح")
    page.locator("#sendMessage").click()
    page.get_by_text("backend unavailable for regression test").wait_for(timeout=15000)
    assert page.locator("#pending").count() == 0
    assert "backend unavailable for regression test" in page.locator("#messages").inner_text()
    assert "E2E assistant reply" not in page.locator("#messages").inner_text()


def test_language_and_theme_controls_switch_document_direction_and_theme(browser_page):
    page = browser_page
    assert page.locator("html").get_attribute("dir") == "rtl"
    page.locator("#langToggle").click()
    assert page.locator("html").get_attribute("lang") == "en"
    assert page.locator("html").get_attribute("dir") == "ltr"
    page.locator("#themeToggle").click()
    assert page.locator("html").get_attribute("data-theme") == "dark"
    page.locator("#langToggle").click()
    assert page.locator("html").get_attribute("dir") == "rtl"


def test_auth_modal_exposes_real_login_and_registration_forms(browser_page):
    page = browser_page
    page.locator("#openAuth").click()
    dialog = page.locator("#authModal [role=dialog]")
    assert dialog.get_attribute("aria-modal") == "true"
    assert dialog.get_attribute("aria-labelledby") == "authTitle"
    assert page.locator("#registerForm").is_visible()
    page.locator('[data-auth-mode="login"]').click()
    assert page.locator("#loginForm").is_visible()
    assert page.locator("#registerForm").is_hidden()
    page.locator('[data-auth-mode="register"]').click()
    assert page.locator("#registerForm").is_visible()


def test_registration_validation_prevents_invalid_requests(browser_page):
    page = browser_page
    page.locator("#openAuth").click()
    calls: list[dict] = []

    def register_handler(route):
        calls.append(json.loads(route.request.post_data or "{}"))
        route.fulfill(status=201, content_type="application/json", body=json.dumps({
            "user": {"username": "test_user", "role": "user"},
        }))

    page.route("**/api/auth/register", register_handler)
    page.locator("#registerUsername").fill("ab")
    page.locator("#registerPassword").fill("short")
    page.locator("#registerPasswordConfirm").fill("different")
    page.locator("#registerForm button[type=submit]").click()
    assert calls == []
    assert (
        page.locator("#registerUsernameError").is_visible()
        or page.locator("#registerPasswordError").is_visible()
        or page.locator("#registerConfirmError").is_visible()
    )


def test_login_error_is_reported_without_fake_authentication(browser_page):
    page = browser_page
    page.locator("#openAuth").click()
    page.locator('[data-auth-mode="login"]').click()
    calls: list[dict] = []

    def login_handler(route):
        calls.append(json.loads(route.request.post_data or "{}"))
        route.fulfill(status=401, content_type="application/json", body=json.dumps({
            "detail": "Invalid credentials",
        }))

    page.route("**/api/auth/login", login_handler)
    page.locator("#username").fill("wrong_user")
    page.locator("#password").fill("wrong_password")
    page.locator("#loginForm button[type=submit]").click()
    page.get_by_text("Invalid credentials").wait_for(timeout=10000)
    assert calls == [{"username": "wrong_user", "password": "wrong_password"}]
    assert page.locator("#authModal").is_visible()


def test_navigation_menu_and_new_conversation_controls_are_operable(browser_page):
    page = browser_page
    page.locator("#menuToggle").click()
    assert page.locator("#chatSidebar").is_visible()
    page.locator("#newConversation").click()
    assert page.locator("#message").is_visible()


@pytest.mark.parametrize("width", [320, 360, 390, 430, 768, 1280])
def test_composer_and_primary_actions_remain_visible_without_horizontal_page_overflow(browser_page, width):
    page = browser_page
    page.set_viewport_size({"width": width, "height": 844})
    assert page.locator("#message").is_visible()
    assert page.locator("#sendMessage").is_visible()
    assert page.locator("#voiceRecordButton").is_visible()
    overflow = page.evaluate("() => document.documentElement.scrollWidth > document.documentElement.clientWidth")
    assert not overflow, f"Unexpected horizontal document overflow at {width}px"


def test_voice_control_has_truthful_accessible_state_and_does_not_insert_fake_transcript(browser_page):
    page = browser_page
    page.add_init_script("""
      Object.defineProperty(navigator, 'mediaDevices', {
        configurable: true,
        value: { getUserMedia: () => Promise.reject(new Error('microphone permission denied')) }
      });
      Object.defineProperty(window, 'SpeechRecognition', { configurable: true, value: undefined });
      Object.defineProperty(window, 'webkitSpeechRecognition', { configurable: true, value: undefined });
    """)
    page.reload(wait_until="networkidle")
    page.locator("#voiceRecordButton").click()
    page.locator("#voiceStatus").wait_for(state="visible", timeout=10000)
    assert page.locator("#message").input_value() == ""
    assert page.locator("#voiceRecordButton").get_attribute("aria-pressed") == "false"


def test_pending_chat_is_announced_to_assistive_technology(browser_page):
    page = browser_page

    def delayed_chat(route):
        time.sleep(0.25)
        route.fulfill(status=200, content_type="application/json", body=json.dumps({
            "reply": "تم اكتمال الرد", "sources": [], "usage": {"daily_limit": 8},
        }))

    page.route("**/api/chat", delayed_chat)
    page.locator("#message").fill("اختبار حالة الانتظار")
    page.locator("#chatForm").evaluate("(form) => form.requestSubmit()")
    assert page.locator("#chatForm").get_attribute("aria-busy") == "true"
    assert page.locator("#pending").get_attribute("role") == "status"
    assert page.locator("#pending").get_attribute("aria-live") == "polite"
    page.get_by_text("تم اكتمال الرد").wait_for(timeout=15000)
    assert page.locator("#chatForm").get_attribute("aria-busy") == "false"


def test_markdown_reply_renders_code_as_ltr_without_corrupting_source(browser_page):
    page = browser_page
    fence = chr(96) * 3
    reply = "### مثال\\n\\n" + fence + "javascript\\nconst status = " + chr(34) + "ok" + chr(34) + ";\\n" + fence + "\\n\\nنهاية المثال."
    install_chat_mock(page, reply=reply)
    page.locator("#message").fill("اعرض مثال كود")
    page.locator("#sendMessage").click()
    code = page.locator("#messages .msg-code")
    code.wait_for(timeout=15000)
    assert code.inner_text() == 'const status = "ok";'
    assert code.get_attribute("dir") == "ltr"
    assert "نهاية المثال." in page.locator("#messages").inner_text()
    assert not page.page_errors


def test_first_visit_can_switch_between_login_registration_and_guest_assistant(browser_page):
    page = browser_page
    base_url = page.url.rsplit("/", 1)[0]
    page.goto(base_url + "/", wait_until="networkidle")
    page.locator("#loginForm").wait_for(state="visible")
    assert page.locator("#registerForm").is_hidden()
    page.locator('[data-auth-mode="register"]').click()
    page.locator("#registerForm").wait_for(state="visible")
    page.locator(".auth-public-link").click()
    page.locator("#message").wait_for(state="visible")
    assert page.url.endswith("/assistant")


def test_entry_registration_posts_valid_credentials_to_existing_auth_api(browser_page):
    page = browser_page
    base_url = page.url.rsplit("/", 1)[0]
    calls: list[dict] = []

    def register_handler(route):
        payload = json.loads(route.request.post_data or "{}")
        calls.append(payload)
        route.fulfill(
            status=201,
            headers={"Set-Cookie": "yemen_ai_token=ui-register-token; Path=/; HttpOnly; SameSite=Lax"},
            content_type="application/json",
            body=json.dumps({
                "access_token": "ui-register-token",
                "token_type": "bearer",
                "user": {"username": payload["username"], "role": "user"},
            }),
        )

    page.route("**/api/auth/register", register_handler)
    page.goto(base_url + "/?mode=register", wait_until="networkidle")
    page.locator("#registerUsername").fill("ui_regression_user")
    page.locator("#registerPassword").fill("secure-ui-password")
    page.locator("#registerPasswordConfirm").fill("secure-ui-password")
    page.locator("#registerForm button[type=submit]").click()
    page.wait_for_url("**/assistant")
    assert calls == [{"username": "ui_regression_user", "password": "secure-ui-password"}]


def test_entry_login_posts_valid_credentials_to_existing_auth_api(browser_page):
    page = browser_page
    base_url = page.url.rsplit("/", 1)[0]
    calls: list[dict] = []

    def login_handler(route):
        payload = json.loads(route.request.post_data or "{}")
        calls.append(payload)
        route.fulfill(
            status=200,
            headers={"Set-Cookie": "yemen_ai_token=ui-login-token; Path=/; HttpOnly; SameSite=Lax"},
            content_type="application/json",
            body=json.dumps({
                "access_token": "ui-login-token",
                "token_type": "bearer",
                "user": {"username": payload["username"], "role": "user"},
            }),
        )

    page.route("**/api/auth/login", login_handler)
    page.goto(base_url + "/login?next=%2Fassistant", wait_until="networkidle")
    page.locator("#username").fill("ui_regression_user")
    page.locator("#password").fill("secure-ui-password")
    page.locator("#loginForm button[type=submit]").click()
    page.wait_for_url("**/assistant")
    assert calls == [{"username": "ui_regression_user", "password": "secure-ui-password"}]


def test_admin_and_devops_do_not_report_local_simulated_success_or_unverified_metrics():
    devops_html = (ROOT / "app" / "static" / "06-developer-operations.html").read_text(encoding="utf-8")
    devops_runtime = (ROOT / "app" / "static" / "js" / "dev-ops-runtime.js").read_text(encoding="utf-8")
    admin_html = (ROOT / "app" / "static" / "05-administration.html").read_text(encoding="utf-8")
    admin_runtime = (ROOT / "app" / "static" / "js" / "admin-command-runtime.js").read_text(encoding="utf-8")

    assert "w.cpu = 14" not in devops_html
    assert "w.queue = 0" not in devops_html
    assert "job.progress = 100" not in devops_html
    assert 'data-retry-job="${j.id}" type="button" disabled' in devops_html
    assert 'progress: j.status === "completed" ? 100 : 50' not in devops_runtime
    assert "progress_percent ?? j.progress" in devops_runtime
    assert "99.98%" not in admin_html
    assert "428 ms" not in admin_html
    assert "automationRules: []" in admin_html
    assert "لم أحتسب أرقاماً تقديرية" in admin_html
    assert "tokensK: Number(counts.messages || 0)" not in admin_runtime
    assert "tokensK: null" in admin_runtime
