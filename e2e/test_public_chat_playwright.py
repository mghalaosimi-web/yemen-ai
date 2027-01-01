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
    assert page.title() == "Yemen AI — المنصة الموحدة"
    assert page.locator(".app-shell").is_visible()
    for selector in ("#message", "#sendMessage", "#voiceRecordButton", "#aiModeBtn", "#messagesList", "#sidebar"):
        assert page.locator(selector).count() == 1
    assert page.locator("#messagesList").get_attribute("role") == "log"
    assert page.locator("#message").get_attribute("aria-label") == "رسالتك إلى Yemen AI"
    assert not page.page_errors, "\n".join(page.page_errors)


def test_template_is_served_without_replacing_its_original_markup(browser_page):
    page = browser_page
    served = page.content()
    original = TEMPLATE_PATH.read_text(encoding="utf-8")
    for element_id in (
        "brandHomeBtn", "newChatBtn", "sbGeneralChats", "welcomeStage",
        "messagesList", "message", "sendMessage", "voiceRecordButton",
        "aiModeBtn", "hiddenFileInput", "viewSettings", "viewGeneralSettings",
        "viewModule",
    ):
        assert f'id="{element_id}"' in served
        assert f'id="{element_id}"' in original
    assert 'class="app-shell"' in served and 'class="app-shell"' in original
    assert "Yemen AI" in page.locator("body").inner_text()
    for provider in ("OpenAI", "OpenRouter", "Groq", "Mistral"):
        assert provider not in page.locator("body").inner_text()


def test_reference_chat_never_fabricates_a_successful_server_reply(browser_page):
    page = browser_page
    page.locator("#message").fill("اختبار عدم اختلاق الرد")
    page.locator("#sendMessage").click()
    failure = page.locator("#messagesList .msg-row.ai .msg-body-ai > div[style*='white-space']")
    failure.wait_for(state="visible")
    failure_text = failure.inner_text()
    # The unified runtime delegates to the real chat API. With no provider configured,
    # the backend's truthful mode-unavailable error is expected (not the legacy
    # reference-template fallback message).
    assert "تعذر إتمام الطلب" in failure_text
    assert "تعذر تشغيل وضع الذكاء الاصطناعي المحدد حالياً" in failure_text
    assert "رد تجريبي" not in failure_text
    assert page.locator("#messagesList .msg-row.user").count() == 1
    assert page.locator("#messagesList .msg-row.ai").count() == 1


def test_mode_selector_uses_the_real_reference_controls(browser_page):
    page = browser_page
    mode_button = page.locator("#aiModeBtn")
    mode_button.click()
    assert mode_button.get_attribute("aria-expanded") == "true"
    page.locator('#modePopover [data-mode="DEEP"]').click()
    assert page.locator("#aiModeLabel").inner_text().strip().endswith("DEEP")
    assert mode_button.get_attribute("aria-expanded") == "false"
    mode_button.click()
    page.locator('#modePopover [data-mode="AGENT"]').click()
    assert page.locator("#aiModeLabel").inner_text().strip().endswith("AGENT")


def test_document_upload_attaches_the_selected_real_file_name(browser_page):
    page = browser_page
    page.locator("#composerAddButton").click()
    page.locator("#actUploadDoc").click()
    page.locator("#hiddenFileInput").set_input_files({
        "name": "e2e-notes.txt",
        "mimeType": "text/plain",
        "buffer": "محتوى مستند للاختبار".encode("utf-8"),
    })
    assert page.locator("#composerChips").get_by_text("e2e-notes.txt").is_visible()
    assert page.locator("#messagesList .msg-row.ai").count() == 0


def test_voice_recording_exposes_accessible_state_and_can_be_cancelled(browser_page):
    page = browser_page
    page.add_init_script("""
        class MockSpeechRecognition {
            start() {}
            stop() {}
        }
        window.SpeechRecognition = MockSpeechRecognition;
    """)
    page.reload(wait_until="networkidle")
    button = page.locator("#voiceRecordButton")
    button.click()
    assert button.get_attribute("aria-pressed") == "true"
    assert button.get_attribute("aria-label") == "إيقاف التسجيل الصوتي"
    assert page.locator("#yaiRecBar").is_visible()
    page.locator("#yaiRecCancel").click()
    assert button.get_attribute("aria-pressed") == "false"
    assert button.get_attribute("aria-label") == "تسجيل صوتي"
    assert page.locator("#yaiRecBar").count() == 0


@pytest.mark.parametrize("width", [320, 360, 390, 430, 768, 1280])
def test_original_composer_remains_available_at_supported_viewports(browser_page, width):
    page = browser_page
    page.set_viewport_size({"width": width, "height": 844})
    for selector in ("#message", "#sendMessage", "#voiceRecordButton", "#aiModeBtn"):
        assert page.locator(selector).is_visible(), f"{selector} hidden at {width}px"
    assert page.locator(".app-shell").evaluate("(el) => el.scrollWidth <= window.innerWidth")


def test_language_and_theme_controls_switch_rtl_ltr_and_light_dark(browser_page):
    page = browser_page
    assert page.locator("html").get_attribute("dir") == "rtl"
    page.locator("#openSettingsBtn").click()
    page.locator('[data-set-item="general"]').click()
    page.locator("#genLangRow").click()
    assert page.locator("html").get_attribute("dir") == "ltr"
    page.locator("#genThemeRow").click()
    assert page.locator("html").get_attribute("data-theme") == "light"
    page.locator("#genLangRow").click()
    assert page.locator("html").get_attribute("dir") == "rtl"
    page.locator("#genThemeRow").click()
    assert page.locator("html").get_attribute("data-theme") == "dark"


def test_mobile_navigation_updates_expanded_state_and_closes_on_backdrop(browser_page):
    page = browser_page
    page.set_viewport_size({"width": 390, "height": 844})
    button = page.locator("#mobileMenuBtn")
    button.click()
    assert button.get_attribute("aria-expanded") == "true"
    assert button.get_attribute("aria-label") == "إغلاق قائمة التنقل"
    page.locator("#sbBackdrop").click(position={"x": 5, "y": 5})
    assert button.get_attribute("aria-expanded") == "false"
    assert button.get_attribute("aria-label") == "فتح قائمة التنقل"


def test_project_creation_opens_a_real_project_workspace(browser_page):
    page = browser_page
    requests = []

    def projects_handler(route):
        if route.request.method == "POST":
            payload = json.loads(route.request.post_data or "{}")
            requests.append(payload)
            route.fulfill(
                status=201,
                content_type="application/json",
                body=json.dumps({
                    "project": {
                        "id": "e2e-project-1",
                        "name": payload["name"],
                        "description": payload.get("description", ""),
                    }
                }),
            )
        else:
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({
                    "projects": [{
                        "id": "e2e-project-1",
                        "name": "مشروع اختبار الواجهة",
                        "description": "اختبار إنشاء مشروع من الواجهة المرجعية",
                        "created_at": "2027-01-02T00:00:00Z",
                    }]
                }),
            )

    page.route("**/api/capabilities/projects", projects_handler)
    page.route(
        "**/api/capabilities/projects/*/chats",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({"chats": []}),
        ),
    )
    page.locator('[data-nav="projects"]').click()
    page.locator("#projAddBtn").click()
    page.locator("#newProjName").fill("مشروع اختبار الواجهة")
    page.locator("#newProjDesc").fill("اختبار إنشاء مشروع من الواجهة المرجعية")
    page.locator("#saveProjectBtn").click()
    page.locator("#projectsListCard").get_by_text("مشروع اختبار الواجهة").wait_for(state="visible")
    assert requests == [{
        "name": "مشروع اختبار الواجهة",
        "description": "اختبار إنشاء مشروع من الواجهة المرجعية",
        "system_prompt": "",
    }]
    assert page.locator("#projectModal").evaluate("(el) => !el.classList.contains('open')")
    page.locator("#projectsListCard .g-row").click()
    assert page.locator("#viewProjectDetail").is_visible()
    assert page.locator("#pdTitle").inner_text() == "مشروع اختبار الواجهة"


def test_settings_and_personalization_navigation_remain_operable(browser_page):
    page = browser_page
    page.locator("#openSettingsBtn").click()
    assert page.locator("#viewSettings").is_visible()
    page.locator("#setPersonalizeCard").click()
    assert page.locator("#viewPersonalize").is_visible()
    page.locator("#persExtRow").click()
    assert page.locator("#viewExtensions").is_visible()
    assert page.locator("#extensionsContent").is_visible()


def test_markdown_formatter_escapes_html_and_preserves_code_blocks(browser_page):
    page = browser_page
    result = page.evaluate("""() => {
      const fence = String.fromCharCode(96).repeat(3);
      const formatted = window.__YAI_BRIDGE.formatRich(
        '# عنوان\\nنص **مهم** مع <script>alert(1)</script>\\n\\n' +
        fence + 'js\\nconst value = \"<safe>\";\\n' + fence
      );
      const host = document.createElement('div');
      host.innerHTML = formatted;
      return {
        html: formatted,
        scriptCount: host.querySelectorAll('script').length,
        code: host.querySelector('pre code')?.textContent || '',
        strong: host.querySelector('strong')?.textContent || ''
      };
    }""")
    assert result["scriptCount"] == 0
    assert "&lt;script&gt;" in result["html"]
    assert result["strong"] == "مهم"
    assert result["code"] == 'const value = "<safe>";'


def test_pwa_manifest_service_worker_and_offline_shell(browser_page, app_url):
    page = browser_page
    manifest = page.locator('link[rel="manifest"]').get_attribute("href")
    assert manifest
    response = page.request.get(app_url + manifest)
    assert response.ok
    assert response.json().get("name")
    worker = page.request.get(app_url + "/sw.js")
    assert worker.ok


def test_reference_ui_exposes_accessible_states_and_does_not_claim_mock_success():
    reference = TEMPLATE_PATH.read_text(encoding="utf-8")
    assert "لم يتم إنشاء رد تجريبي" in reference
    assert 'role="log"' in reference
    assert 'aria-live="polite"' in reference
    assert 'aria-label="رسالتك إلى Yemen AI"' in reference
    assert 'aria-label="التنقل الرئيسي"' in reference
    assert 'aria-pressed="false"' in reference
    assert 'aria-expanded="false"' in reference


def test_reference_ui_updates_mobile_and_voice_accessible_state_in_handlers():
    reference = TEMPLATE_PATH.read_text(encoding="utf-8")
    assert 'setAttribute("aria-expanded", "true")' in reference
    assert 'setAttribute("aria-expanded", "false")' in reference
    assert 'setAttribute("aria-label", "إغلاق قائمة التنقل")' in reference
    assert 'setAttribute("aria-pressed", "true")' in reference
    assert 'setAttribute("aria-pressed", "false")' in reference
