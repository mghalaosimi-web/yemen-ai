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
TEMPLATE_PATH = ROOT / "reference" / "yemen-ai.html"


@pytest.fixture(scope="session")
def app_url():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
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
                raise RuntimeError(
                    f"Yemen AI server exited with code {process.returncode}"
                )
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
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page_errors: list[str] = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        def auth_me_handler(route):
            if "yemen_ai_token=e2e-token" in route.request.headers.get("cookie", ""):
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({"username": "e2e-user", "role": "user"}),
                )
            else:
                route.fulfill(
                    status=401,
                    content_type="application/json",
                    body=json.dumps({"detail": "Authentication required"}),
                )

        page.route("**/api/auth/me", auth_me_handler)
        page.route(
            "**/api/auth/google/status",
            lambda route: route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({"enabled": False}),
            ),
        )
        page.route(
            "**/api/ai/modes",
            lambda route: route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(
                    {
                        "modes": {
                            "fast": {"enabled": True, "configured": True},
                            "deep": {"enabled": True, "configured": True},
                            "agent": {"enabled": True, "configured": True},
                        }
                    }
                ),
            ),
        )
        page.route(
            "**/api/conversations",
            lambda route: route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({"conversations": []}),
            ),
        )
        page.goto(app_url + "/assistant", wait_until="networkidle", timeout=45000)
        page.locator("#message").wait_for(state="visible", timeout=15000)
        page.page_errors = page_errors
        yield page
        browser.close()


def install_chat_mock(page, reply="E2E assistant reply"):
    calls: list[dict] = []
    server_history: list[dict] = []

    def chat_handler(route):
        payload = json.loads(route.request.post_data or "{}")
        calls.append(payload)
        server_history[:] = [
            {"id": "e2e-user", "role": "user", "content": payload.get("message", "")},
            {"id": "e2e-assistant", "role": "assistant", "content": reply},
        ]
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {"reply": reply, "sources": [], "usage": {"daily_limit": 8}}
            ),
        )

    def conversations_handler(route):
        rows = []
        if calls:
            rows = [
                {
                    "id": calls[-1]["session_id"],
                    "title": calls[-1]["message"][:38],
                    "updated_at": "2026-12-28T00:00:00Z",
                }
            ]
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({"conversations": rows}),
        )

    def history_handler(route):
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(server_history),
        )

    page.route("**/api/chat", chat_handler)
    page.route("**/api/conversations", conversations_handler)
    page.route("**/api/conversations/*", history_handler)
    return calls


def test_first_visit_opens_auth_portal_and_guest_assistant_remains_available(browser_page):
    page = browser_page
    page.goto(page.url.rsplit("/", 1)[0] + "/", wait_until="networkidle")
    page.locator("#loginForm").wait_for(state="visible")
    assert page.locator("#authTitle").inner_text() == "تسجيل الدخول إلى حسابك"
    assert page.locator("#registerForm").is_hidden()

    page.locator('[data-auth-mode="register"]').click()
    page.locator("#registerForm").wait_for(state="visible")
    assert page.locator("#loginForm").is_hidden()

    page.locator(".auth-public-link").click()
    page.locator("#message").wait_for(state="visible")
    assert page.url.endswith("/assistant")


def test_entry_portal_registration_submits_to_real_auth_contract(browser_page):
    page = browser_page
    base_url = page.url.rsplit("/", 1)[0]
    calls = []

    def register_handler(route):
        payload = json.loads(route.request.post_data or "{}")
        calls.append(payload)
        route.fulfill(
            status=200,
            headers={"Set-Cookie": "yemen_ai_token=entry-register-token; Path=/; HttpOnly; SameSite=Lax"},
            content_type="application/json",
            body=json.dumps({
                "access_token": "entry-register-token",
                "token_type": "bearer",
                "user": {"username": payload["username"], "role": "user"},
            }),
        )

    page.route("**/api/auth/register", register_handler)
    page.goto(base_url + "/?mode=register", wait_until="networkidle")
    page.locator("#registerUsername").fill("entry_portal_user")
    page.locator("#registerPassword").fill("secure-entry-password")
    page.locator("#registerPasswordConfirm").fill("secure-entry-password")
    page.locator("#registerForm button[type=submit]").click()
    page.wait_for_url("**/assistant")
    assert calls == [{
        "username": "entry_portal_user",
        "password": "secure-entry-password",
    }]


def test_entry_portal_signin_submits_and_redirects(browser_page):
    page = browser_page
    base_url = page.url.rsplit("/", 1)[0]
    calls = []

    def login_handler(route):
        payload = json.loads(route.request.post_data or "{}")
        calls.append(payload)
        route.fulfill(
            status=200,
            headers={"Set-Cookie": "yemen_ai_token=entry-login-token; Path=/; HttpOnly; SameSite=Lax"},
            content_type="application/json",
            body=json.dumps({
                "access_token": "entry-login-token",
                "token_type": "bearer",
                "user": {"username": "entry_portal_user", "role": "user"},
            }),
        )

    page.route("**/api/auth/login", login_handler)
    page.goto(base_url + "/login?next=%2Fassistant", wait_until="networkidle")
    page.locator("#username").fill("entry_portal_user")
    page.locator("#password").fill("secure-entry-password")
    page.locator("#loginForm button[type=submit]").click()
    page.wait_for_url("**/assistant")
    assert calls == [{
        "username": "entry_portal_user",
        "password": "secure-entry-password",
    }]


def test_canonical_template_loads_without_browser_errors(browser_page):
    page = browser_page
    assert page.title() == "Yemen AI"
    assert page.locator("#message").is_visible()
    assert page.locator("#sendMessage").is_visible()
    assert page.locator("#micBtn").is_visible()
    assert page.locator("#authModal").count() == 1
    assert page.locator("#settingsView").count() == 1
    assert page.locator("#message").get_attribute("placeholder")
    assert not page.page_errors


def test_template_is_served_without_replacing_its_original_markup(browser_page):
    page = browser_page
    served = page.content()
    original = TEMPLATE_PATH.read_text(encoding="utf-8")
    for element_id in (
        "appShell",
        "brandHomeBtn",
        "newChatBtn",
        "sidebarList",
        "topbarLogoSlot",
        "welcomeScreen",
        "message",
        "sendMessage",
        "micBtn",
        "authModal",
        "settingsView",
        "labGrid",
    ):
        assert f'id="{element_id}"' in served
        assert f'id="{element_id}"' in original
    assert "Yemen AI · Flash" in served
    assert "Yemen AI · Deep" in served
    assert "Yemen AI · Agent" in served
    for provider in ("OpenAI", "Gemini", "OpenRouter", "Groq", "Mistral"):
        assert provider not in page.locator("body").inner_text()


def test_text_message_uses_real_chat_api_and_renders_server_reply(browser_page):
    page = browser_page
    calls = install_chat_mock(page)
    message = "اختبار إرسال الرسالة إلى الخادم"
    page.locator("#message").fill(message)
    page.locator("#sendMessage").click()
    page.get_by_text("E2E assistant reply").wait_for(timeout=15000)
    assert len(calls) == 1
    assert calls[0]["message"] == message
    assert calls[0]["ai_mode"] == "fast"
    assert calls[0]["retrieval_mode"] == "automatic"
    assert calls[0]["session_id"].startswith("chat-")


def test_mode_selector_sends_the_selected_backend_mode(browser_page):
    page = browser_page
    calls = install_chat_mock(page)
    page.locator("#composerAgentBtn").click()
    page.locator('[data-set-mode="deep"]').click()
    assert page.locator("#composerAgentLabel").inner_text() == "Yemen AI · Deep"
    page.locator("#message").fill("اختبار وضع التحليل المعمق")
    page.locator("#sendMessage").click()
    page.get_by_text("E2E assistant reply").wait_for(timeout=15000)
    assert len(calls) == 1
    assert calls[0]["ai_mode"] == "deep"


def test_unconfigured_mode_and_prototype_lab_actions_are_disabled(browser_page):
    page = browser_page
    page.route(
        "**/api/ai/modes",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {
                    "modes": {
                        "fast": {"enabled": True, "configured": True},
                        "deep": {"enabled": False, "configured": False},
                        "agent": {"enabled": True, "configured": True},
                    }
                }
            ),
        ),
    )
    page.reload(wait_until="networkidle")
    page.locator("#composerAgentBtn").click()
    deep_option = page.locator('[data-set-mode="deep"]')
    assert deep_option.is_disabled()
    assert deep_option.get_attribute("aria-disabled") == "true"
    assert page.locator("#pickDemoPdfBtn").is_disabled()
    assert page.locator("#labGrid button").count() > 0
    assert page.locator("#labGrid button:disabled").count() == page.locator(
        "#labGrid button"
    ).count()


def test_real_document_file_object_is_uploaded_and_attached_to_chat(browser_page):
    page = browser_page
    calls = install_chat_mock(page, reply="تم تحليل المستند")
    uploads: list[dict] = []

    def upload_handler(route):
        uploads.append(
            {"content_type": route.request.headers.get("content-type", "")}
        )
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {
                    "document_id": "doc-e2e-123",
                    "filename": "notes.txt",
                    "pages": 1,
                    "chunks": 2,
                    "message": "Document indexed",
                }
            ),
        )

    page.route("**/api/chat/documents", upload_handler)
    page.locator("#chatFileInput").set_input_files(
        {
            "name": "notes.txt",
            "mimeType": "text/plain",
            "buffer": "محتوى مستند للاختبار".encode("utf-8"),
        }
    )
    page.locator("#sendMessage").click()
    page.get_by_text("تم تحليل المستند").wait_for(timeout=15000)
    assert len(uploads) == 1
    assert "multipart/form-data" in uploads[0]["content_type"]
    assert len(calls) == 1
    assert calls[0]["document_id"] == "doc-e2e-123"


def test_chat_api_failure_is_shown_as_failure_not_a_fake_answer(browser_page):
    page = browser_page
    page.route(
        "**/api/chat",
        lambda route: route.fulfill(
            status=503,
            content_type="application/json",
            body=json.dumps({"detail": "simulated backend failure"}),
        ),
    )
    page.locator("#message").fill("طلب يتعذر تنفيذه")
    page.locator("#sendMessage").click()
    page.get_by_text("simulated backend failure").wait_for(timeout=15000)
    assert "فشل الاتصال بالخدمة الفعلية" in page.locator("#messagesWrap").inner_text()


def test_voice_recognition_transcript_is_sent_once_when_browser_supports_it(browser_page):
    page = browser_page
    calls = install_chat_mock(page, reply="تم استلام النص الصوتي")
    page.add_init_script(
        """
        class FakeRecognition {
          start() {
            const result = [{ transcript: 'هذا نص صوتي للاختبار' }];
            result.isFinal = true;
            this.onresult?.({ resultIndex: 0, results: [result] });
          }
          stop() {}
        }
        Object.defineProperty(window, 'SpeechRecognition', {
          configurable: true,
          value: FakeRecognition
        });
        """
    )
    page.reload(wait_until="networkidle")
    page.locator("#micBtn").click()
    page.get_by_text("هذا نص صوتي للاختبار").wait_for(timeout=5000)
    page.locator("#voiceConfirmBtn").click()
    page.get_by_text("تم استلام النص الصوتي").wait_for(timeout=15000)
    assert len(calls) == 1
    assert "هذا نص صوتي للاختبار" in calls[0]["message"]


@pytest.mark.parametrize("width", [320, 360, 390, 430, 768, 1280])
def test_original_composer_remains_available_at_supported_viewports(browser_page, width):
    page = browser_page
    page.set_viewport_size({"width": width, "height": 844})
    assert page.locator("#message").is_visible()
    assert page.locator("#sendMessage").is_visible()
    assert page.locator("#micBtn").is_visible()


def test_language_and_theme_controls_switch_rtl_ltr_and_light_dark(browser_page):
    page = browser_page
    assert page.locator("html").get_attribute("dir") == "rtl"
    page.locator("#openSettingsBtn").click()
    page.locator("#langDropBtn").click()
    page.locator('[data-set-lang="en"]').click()
    assert page.locator("html").get_attribute("dir") == "ltr"
    assert page.locator("html").get_attribute("lang") == "en"
    page.locator("#themeDropBtn").click()
    page.locator('[data-set-theme="dark"]').click()
    assert page.locator("html").get_attribute("data-theme") == "dark"
    page.locator("#themeDropBtn").click()
    page.locator('[data-set-theme="light"]').click()
    assert page.locator("html").get_attribute("data-theme") == "light"


def test_authentication_form_uses_the_real_login_endpoint(browser_page):
    page = browser_page
    login_calls: list[dict] = []

    def login_handler(route):
        login_calls.append(json.loads(route.request.post_data or "{}"))
        route.fulfill(
            status=200,
            content_type="application/json",
            headers={
                "Set-Cookie": "yemen_ai_token=e2e-token; Path=/; HttpOnly; SameSite=Lax"
            },
            body=json.dumps(
                {
                    "access_token": "test-token",
                    "token_type": "bearer",
                    "user": {"username": "e2e-user", "role": "user"},
                }
            ),
        )

    page.route("**/api/auth/login", login_handler)
    page.locator("#accountFooterBtn").click()
    page.locator("#authEmail").fill("e2e-user")
    page.locator("#authPass").fill("correct-test-password")
    page.locator("#authSubmitBtn").click()
    page.get_by_text("e2e-user", exact=True).wait_for(timeout=10000)
    assert login_calls == [
        {"username": "e2e-user", "password": "correct-test-password"}
    ]
    assert "open" not in (page.locator("#authModal").get_attribute("class") or "")


def test_unconfigured_google_and_password_recovery_are_disabled(browser_page):
    page = browser_page
    page.locator("#accountFooterBtn").click()
    assert page.locator("#googleModeBtn").is_disabled()
    assert page.locator("#googleModeBtn").get_attribute("aria-disabled") == "true"
    assert page.locator("#forgotPassBtn").is_disabled()
    assert page.locator("#forgotPassBtn").get_attribute("aria-disabled") == "true"
    assert page.url.endswith("/assistant")



def test_voice_does_not_invent_transcription_without_browser_speech_support(browser_page):
    page = browser_page
    page.add_init_script(
        """
        Object.defineProperty(window, 'SpeechRecognition', {
          configurable: true,
          value: undefined
        });
        Object.defineProperty(window, 'webkitSpeechRecognition', {
          configurable: true,
          value: undefined
        });
        """
    )
    page.reload(wait_until="networkidle")
    page.locator("#micBtn").click()
    page.get_by_text("التعرف الصوتي غير مدعوم في هذا المتصفح.").wait_for(
        timeout=5000
    )
    assert page.locator("#voiceBar").get_attribute("class").find("active") == -1
    assert page.locator("#message").input_value() == ""



def test_sidebar_delete_uses_server_api_and_local_only_actions_are_disabled(browser_page):
    page = browser_page
    calls = install_chat_mock(page, reply="محادثة للاختبار")
    page.locator("#message").fill("محادثة يجب حذفها من الخادم")
    page.locator("#sendMessage").click()
    page.get_by_text("محادثة للاختبار").wait_for(timeout=15000)
    delete_calls: list[str] = []

    def delete_handler(route):
        if route.request.method == "DELETE":
            delete_calls.append(route.request.url)
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({"message": "Conversation cleared", "deleted": 2}),
            )
        else:
            route.fallback()

    page.route("**/api/conversations/*", delete_handler)
    pin_buttons = page.locator("[data-pin-chat]")
    rename_buttons = page.locator("[data-rename-chat]")
    delete_buttons = page.locator("[data-del-chat]")
    pin_buttons.first.wait_for(timeout=10000)
    assert pin_buttons.count() > 0
    assert rename_buttons.count() > 0
    assert all(pin_buttons.nth(i).is_disabled() for i in range(pin_buttons.count()))
    assert all(rename_buttons.nth(i).is_disabled() for i in range(rename_buttons.count()))
    assert page.locator("#voicePauseBtn").is_disabled()

    session_id = delete_buttons.first.get_attribute("data-del-chat")
    delete_buttons.first.click()
    page.get_by_text("تم حذف المحادثة من الخادم").wait_for(timeout=10000)
    assert len(delete_calls) == 1
    assert delete_calls[0].endswith("/api/conversations/" + session_id)
    assert len(calls) == 1
    assert page.locator('[data-del-chat="' + session_id + '"]').count() == 0


def test_pwa_manifest_service_worker_and_offline_shell(browser_page, app_url):
    page = browser_page
    manifest_link = page.locator('link[rel="manifest"]')
    assert manifest_link.get_attribute("href") == "/manifest.webmanifest"

    manifest_response = page.request.get(app_url + "/manifest.webmanifest")
    assert manifest_response.status == 200
    manifest = manifest_response.json()
    assert manifest["display"] == "standalone"
    assert manifest["start_url"] == "/"
    assert any(icon["sizes"] == "192x192" and icon["type"] == "image/png" for icon in manifest["icons"])
    assert any(icon["sizes"] == "512x512" and icon["type"] == "image/png" for icon in manifest["icons"])

    worker_response = page.request.get(app_url + "/sw.js")
    assert worker_response.status == 200
    assert worker_response.headers.get("service-worker-allowed") == "/"
    assert "url.pathname.startsWith('/api/')" in worker_response.text()
    assert "const ENTRY_SHELL_PATH = '/';" in worker_response.text()
    assert "const ASSISTANT_SHELL_PATH = '/assistant';" in worker_response.text()
    assert "await cache.put(url.pathname, response.clone())" in worker_response.text()

    registration = page.evaluate(
        """async () => {
          const registration = await navigator.serviceWorker.ready;
          return { scope: registration.scope, active: Boolean(registration.active) };
        }"""
    )
    assert registration["scope"] == app_url + "/"
    assert registration["active"] is True

    page.wait_for_function("Boolean(navigator.serviceWorker.controller)", timeout=10000)
    # Visit the assistant once under the active worker so its distinct shell is cached.
    page.goto(app_url + "/assistant", wait_until="networkidle")
    page.context.set_offline(True)
    try:
        page.goto(app_url + "/", wait_until="domcontentloaded", timeout=15000)
        assert page.locator("#loginForm").is_visible()
        page.goto(app_url + "/assistant", wait_until="domcontentloaded", timeout=15000)
        assert page.locator("#message").is_visible()
        assert page.locator("#sendMessage").is_visible()
    finally:
        page.context.set_offline(False)




def test_assistant_response_renders_rich_markdown_without_mutating_code(browser_page):
    page = browser_page
    reply = """# دليل تنسيق الإجابة

مقدمة قصيرة توضّح الفكرة.

## 1. عناصر الإجابة
- **Over-fetching:** جلب بيانات أكثر من المطلوب.

- **Under-fetching:** الحاجة إلى بيانات إضافية.
1. الخطوة الأولى
2. الخطوة الثانية

| التقنية | الاستخدام |
| --- | --- |
| REST | موارد وواجهات مستقلة |
| GraphQL | استعلامات مرنة |

> **ملاحظة مهمة:** يجب الحفاظ على وضوح الإجابة.

\x60\x60\x60javascript
console.log("Done. Status: - Continue:");
\x60\x60\x60

\x60\x60\x60mermaid
flowchart TD
  A[Start] --> B{Choose}
  B -->|Yes| C[Finish]
\x60\x60\x60"""
    install_chat_mock(page, reply=reply)
    page.evaluate(
        """() => {
          window.__copiedText = null;
          Object.defineProperty(navigator, 'clipboard', {
            configurable: true,
            value: { writeText: (value) => { window.__copiedText = value; return Promise.resolve(); } }
          });
        }"""
    )
    page.locator("#composerInput").fill("اعرض الإجابة بتنسيق منظم")
    page.locator("#sendBtn").click()

    content = page.locator(".msg-content")
    content.locator("h1").wait_for(timeout=15000)
    assert content.locator("h1").inner_text() == "دليل تنسيق الإجابة"
    assert content.locator("h2").count() == 1
    assert content.locator("ul > li").count() == 2
    assert content.locator("ol > li").count() == 2
    assert content.locator("table.md-table").count() == 1
    assert content.locator("blockquote").count() == 1
    assert content.locator(".md-diagram .md-flow-node").count() == 3

    code = content.locator(".code-block pre code")
    assert code.inner_text() == 'console.log("Done. Status: - Continue:");'
    content.locator(".copy-code-btn").click()
    assert page.evaluate("window.__copiedText") == 'console.log("Done. Status: - Continue:");'

    page.set_viewport_size({"width": 360, "height": 800})
    table_region = content.locator(".md-table-wrap")
    assert table_region.is_visible()
    assert table_region.evaluate("(el) => getComputedStyle(el).overflowX") in ("auto", "scroll")
    assert not page.page_errors

def test_unavailable_saved_assistant_mode_falls_back_to_available_mode(browser_page):
    page = browser_page
    page.evaluate(
        "localStorage.setItem('yemen_ai_prod_v1', JSON.stringify({defaultMode: 'flash'}))"
    )
    page.route(
        "**/api/ai/modes",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {
                    "modes": {
                        "fast": {"enabled": False, "configured": False},
                        "deep": {"enabled": True, "configured": True},
                        "agent": {"enabled": False, "configured": True},
                    }
                }
            ),
        ),
    )
    page.reload(wait_until="networkidle")

    assert page.locator("#composerAgentLabel").inner_text() == "Yemen AI · Deep"
    saved = page.evaluate("JSON.parse(localStorage.getItem('yemen_ai_prod_v1'))")
    assert saved["defaultMode"] == "deep"

    page.locator("#composerAgentBtn").click()
    assert page.locator('[data-set-mode="flash"]').is_disabled()
    assert page.locator('[data-set-mode="deep"]').is_enabled()
    assert page.locator('[data-set-mode="agent"]').is_disabled()


def test_all_assistant_modes_unavailable_are_truthfully_disabled(browser_page):
    page = browser_page
    page.route(
        "**/api/ai/modes",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {
                    "modes": {
                        "fast": {"enabled": False, "configured": False},
                        "deep": {"enabled": False, "configured": False},
                        "agent": {"enabled": False, "configured": False},
                    }
                }
            ),
        ),
    )
    page.reload(wait_until="networkidle")
    page.locator("#composerAgentBtn").click()

    for mode in ("flash", "deep", "agent"):
        assert page.locator(f'[data-set-mode="{mode}"]').is_disabled()
    page.get_by_text(
        "لا توجد أوضاع ذكاء اصطناعي مهيأة حالياً. حاول لاحقاً."
    ).wait_for(state="visible", timeout=5000)


# Real API authentication flow using an isolated SQLite database.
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

        page.locator("#toggleSidebarBtn").click()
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

        page.locator("#toggleSidebarBtn").click()
        page.locator("#accountFooterBtn").click()
        page.locator("#logoutBtn").wait_for(state="visible")
        assert "e2e_frontend_user" in page.locator("#authModalBody").inner_text()
        with page.expect_navigation(wait_until="networkidle", timeout=45000):
            page.locator("#logoutBtn").click()

        page.locator("#toggleSidebarBtn").click()
        page.locator("#accountFooterBtn").click()
        page.locator("#switchAuthModeBtn").click()
        page.locator("#authName").fill("E2E_FRONTEND_USER")
        page.locator("#authPass").fill("secure-pass-123")
        page.locator("#authPassConfirm").fill("secure-pass-123")
        page.locator("#authSubmitBtn").click()
        page.wait_for_function("() => document.querySelector('#authError')?.textContent.includes('مستخدم بالفعل')", timeout=15000)
        assert "مستخدم بالفعل" in page.locator("#authError").inner_text()

        page.locator("#switchAuthModeBtn").click()
        page.locator("#authEmail").fill("E2E_FRONTEND_USER")
        page.locator("#authPass").fill("secure-pass-123")
        with page.expect_navigation(wait_until="networkidle", timeout=45000):
            page.locator("#authPass").press("Enter")
        page.locator("#toggleSidebarBtn").click()
        page.locator("#accountFooterBtn").click()
        page.locator("#logoutBtn").wait_for(state="visible")
        assert "e2e_frontend_user" in page.locator("#authModalBody").inner_text()
        assert not page_errors, "\n".join(page_errors)
        browser.close()

def test_markdown_inline_tokens_and_rtl_code_presentation(browser_page):
    page = browser_page
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    match = __import__("re").search(
        r"function renderInlineMd\(str\) \{[\s\S]*?\n      \}",
        template,
    )
    assert match, "canonical inline Markdown renderer must exist"
    result = page.evaluate(
        """(source) => {
          const escHtml = (value) => String(value).replace(/[&<>"]/g, ch => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'
          }[ch]));
          const renderInlineMd = new Function('escHtml', 'return (' + source + ')')(escHtml);
          const html = renderInlineMd('البريد \x60@\x60 والنطاق \x60.com\x60 و (domain) مع **نص مهم**');
          const host = document.createElement('div');
          host.className = 'msg-content';
          host.innerHTML = '<ul><li>عنصر عربي متعدد الأسطر</li></ul>' +
            '<div class="code-block"><pre><code>const email = "a@example.com";</code></pre></div>';
          document.body.appendChild(host);
          const li = host.querySelector('li');
          const pre = host.querySelector('pre');
          const styles = {
            listTextAlign: getComputedStyle(li).textAlign,
            codeDirection: getComputedStyle(pre).direction,
            codeTextAlign: getComputedStyle(pre).textAlign,
            codeOverflowX: getComputedStyle(pre).overflowX
          };
          host.remove();
          return { html, styles };
        }""",
        match.group(0),
    )
    assert "MDTOKEN" not in result["html"]
    assert "%%" not in result["html"]
    assert '<bdi class="inline-code-bdi" dir="ltr"><code class="inline-code" dir="ltr">@</code></bdi>' in result["html"]
    assert '<bdi class="inline-code-bdi" dir="ltr"><code class="inline-code" dir="ltr">.com</code></bdi>' in result["html"]
    assert 'class="msg-ltr-term" dir="ltr">domain</bdi>' in result["html"]
    assert result["styles"]["listTextAlign"] == "right"
    assert result["styles"]["codeDirection"] == "ltr"
    assert result["styles"]["codeTextAlign"] == "left"
    assert result["styles"]["codeOverflowX"] == "auto"

def test_markdown_multiple_fenced_blocks_keep_prose_and_code_separate(browser_page):
    page = browser_page
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    match = __import__("re").search(
        r"function renderMarkdown\(md\) \{[\s\S]*?\n      \}\n\n      /\*",
        template,
    )
    assert match, "canonical Markdown renderer must exist"
    renderer_source = match.group(0).rsplit("\n\n      /*", 1)[0]
    result = page.evaluate(
        """(source) => {
          const escHtml = (value) => String(value).replace(/[&<>\"]/g, ch => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'
          }[ch]));
          const renderInlineMd = (value) => escHtml(value);
          const renderMermaidFlowchart = () => null;
          const state = { lang: 'ar' };
          const t = () => 'نسخ';
          const renderMarkdown = new Function(
            'renderInlineMd', 'renderMermaidFlowchart', 'escHtml', 'state', 't',
            source + '; return renderMarkdown;'
          )(renderInlineMd, renderMermaidFlowchart, escHtml, state, t);

          const fence = String.fromCharCode(96).repeat(3);
          const input = [
            '### مثال الاستخدام',
            '',
            fence + 'javascript',
            'function isValidEmail(email) {',
            '  return typeof email === "string" && email.includes("@") && email.endsWith(".com");',
            '}',
            fence,
            '',
            '### ملاحظات مهمة',
            '',
            'يجب أن يبقى هذا النص خارج صندوق الكود، مع الرمز > والنص "سليم".',
            '',
            fence + 'json',
            '{ "ok": true, "count": 2 }',
            fence,
            '',
            'انتهى المثال.'
          ].join('\\n');

          const html = renderMarkdown(input);
          const host = document.createElement('div');
          host.className = 'msg-content';
          host.setAttribute('dir', 'rtl');
          host.innerHTML = html;
          document.body.appendChild(host);
          const blocks = [...host.querySelectorAll('.code-block')];
          const headings = [...host.querySelectorAll('h3')].map(node => node.textContent.trim());
          const codeTexts = blocks.map(block => block.querySelector('pre code').textContent);
          const preAttributes = blocks.map(block => ({
            dir: block.querySelector('pre').getAttribute('dir'),
            style: block.querySelector('pre').getAttribute('style'),
            direction: getComputedStyle(block.querySelector('pre')).direction,
            textAlign: getComputedStyle(block.querySelector('pre')).textAlign
          }));
          return {
            html,
            blocks: blocks.length,
            headings,
            codeTexts,
            prose: host.textContent,
            preAttributes
          };
        }""",
        renderer_source,
    )
    assert result["blocks"] == 2
    assert result["headings"] == ["مثال الاستخدام", "ملاحظات مهمة"]
    assert result["codeTexts"][0] == (
        'function isValidEmail(email) {\n'
        '  return typeof email === "string" && email.includes("@") && email.endsWith(".com");\n'
        '}'
    )
    assert result["codeTexts"][1] == '{ "ok": true, "count": 2 }'
    assert "يجب أن يبقى هذا النص خارج صندوق الكود" in result["prose"]
    assert "انتهى المثال." in result["prose"]
    assert "مثال الاستخدام" in result["prose"]
    assert "ملاحظات مهمة" in result["prose"]
    assert "MDTOKEN" not in result["html"]
    assert "&amp;quot;" not in result["html"]
    assert "&amp;gt;" not in result["html"]
    assert all(item["dir"] == "ltr" for item in result["preAttributes"])
    assert all("text-align:left" in item["style"] for item in result["preAttributes"])
    assert all("direction:ltr" in item["style"] for item in result["preAttributes"])
    assert all(item["direction"] == "ltr" for item in result["preAttributes"])
    assert all(item["textAlign"] == "left" for item in result["preAttributes"])



def test_pending_chat_response_is_announced_and_composer_exposes_busy_state(browser_page, app_url):
    page = browser_page
    page.goto(app_url + "/static/03-ai-assistant.html", wait_until="networkidle")
    page.locator("#message").wait_for(state="visible", timeout=10000)
    install_chat_mock(page, reply="تم اكتمال الرد")
    page.evaluate(
        """() => {
          const originalFetch = window.fetch.bind(window);
          window.fetch = async (...args) => {
            const url = String(args[0]?.url || args[0] || '');
            if (url.includes('/api/chat')) {
              await new Promise(resolve => setTimeout(resolve, 400));
            }
            return originalFetch(...args);
          };
        }"""
    )
    page.locator("#message").fill("اختبار حالة الانتظار لقارئ الشاشة")
    page.locator("#chatForm").evaluate("(form) => form.requestSubmit()")
    assert page.locator("#chatForm").get_attribute("aria-busy") == "true"
    pending = page.locator("#pending")
    assert pending.get_attribute("role") == "status"
    assert pending.get_attribute("aria-live") == "polite"
    page.get_by_text("تم اكتمال الرد").wait_for(timeout=15000)
    assert page.locator("#chatForm").get_attribute("aria-busy") == "false"
    assert page.locator("#pending").count() == 0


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
