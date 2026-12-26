from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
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
                raise RuntimeError(f"Yemen AI server exited with code {process.returncode}")
            try:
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
        page.goto(app_url + "/assistant", wait_until="networkidle", timeout=45000)
        page.locator("#chatForm").wait_for(state="visible", timeout=15000)
        yield page
        browser.close()


def mock_chat(page, calls):
    def handler(route):
        calls.append(json.loads(route.request.post_data or "{}"))
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({"reply": "E2E assistant reply", "sources": [], "usage": {"daily_limit": 8}}),
        )

    page.route("**/api/chat", handler)


def test_public_assistant_loads_without_page_errors(browser_page):
    errors = []
    browser_page.on("pageerror", lambda error: errors.append(str(error)))
    browser_page.reload(wait_until="networkidle")
    assert browser_page.locator("#chatForm").is_visible()
    assert browser_page.locator("#sendMessage").is_enabled()
    assert not errors


def test_text_message_is_sent_once_and_reply_is_rendered(browser_page):
    calls = []
    mock_chat(browser_page, calls)
    browser_page.locator("#message").fill("اختبار إرسال رسالة")
    browser_page.locator("#sendMessage").click()
    browser_page.get_by_text("E2E assistant reply").wait_for(timeout=15000)
    assert len(calls) == 1
    assert "اختبار إرسال رسالة" in calls[0]["message"]


def test_new_conversation_and_tools_panel_are_interactive(browser_page):
    browser_page.locator("#message").fill("draft that stays in the composer")
    previous_session = browser_page.evaluate("localStorage.getItem('yemen_ai_session')")
    browser_page.locator("#newConversation").click()
    current_session = browser_page.evaluate("localStorage.getItem('yemen_ai_session')")
    assert current_session and current_session != previous_session
    assert browser_page.locator("#message").input_value() == "draft that stays in the composer"
    browser_page.locator("#pythonToolsToggle").click()
    assert browser_page.locator("#pythonToolsPanel").is_visible()
    assert browser_page.locator("#pythonToolsToggle").get_attribute("aria-expanded") == "true"


@pytest.mark.parametrize('typed_message', ['', 'رسالة مكتوبة أثناء التسجيل'])
def test_voice_send_finishes_recording_and_posts_final_transcript_once(browser_page, typed_message):
    calls = []
    mock_chat(browser_page, calls)
    browser_page.add_init_script(
        """
        class FakeRecognition extends EventTarget {
          start() {
            const result = [{ transcript: 'مرحبا هذا اختبار صوتي' }];
            result.isFinal = true;
            this.onresult?.({ resultIndex: 0, results: [result] });
          }
          stop() { this.dispatchEvent(new Event('end')); this.onend?.(); }
          abort() { this.dispatchEvent(new Event('end')); }
        }
        class FakeRecorder {
          constructor() { this.state = 'inactive'; this.mimeType = 'audio/webm'; }
          start() { this.state = 'recording'; }
          stop() {
            this.ondataavailable?.({ data: new Blob(['final-audio-chunk'], { type: this.mimeType }) });
            this.state = 'inactive';
            this.onstop?.();
          }
        }
        Object.defineProperty(window, 'SpeechRecognition', { configurable: true, value: FakeRecognition });
        Object.defineProperty(window, 'MediaRecorder', { configurable: true, value: FakeRecorder });
        Object.defineProperty(navigator, 'mediaDevices', {
          configurable: true,
          value: { getUserMedia: async () => {
            const track = { readyState: 'live', enabled: true, stop() { this.readyState = 'ended'; } };
            return { active: true, getAudioTracks: () => [track], getTracks: () => [track] };
          } }
        });
        """
    )
    browser_page.reload(wait_until="networkidle")
    browser_page.locator("#voiceRecordButton").click()
    if typed_message:
        browser_page.locator("#message").fill(typed_message)
    browser_page.locator("#sendMessage").click()
    browser_page.get_by_text("E2E assistant reply").wait_for(timeout=15000)
    assert len(calls) == 1
    assert "مرحبا هذا اختبار صوتي" in calls[0]["message"]
    if typed_message:
        assert typed_message in calls[0]["message"]
    assert browser_page.locator("#voiceRecordButton").get_attribute("aria-pressed") == "false"


@pytest.mark.parametrize("width", [320, 360, 390, 430])
def test_mobile_composer_remains_available(browser_page, width):
    browser_page.set_viewport_size({"width": width, "height": 844})
    assert browser_page.locator("#message").is_visible()
    assert browser_page.locator("#sendMessage").is_visible()
    assert browser_page.locator("#voiceRecordButton").is_visible()


def test_failed_chat_api_preserves_composer_text(browser_page):
    browser_page.route(
        re.compile(r".*/api/chat/?(?:\?.*)?$"),
        lambda route: route.fulfill(
            status=503,
            content_type="application/json",
            body=json.dumps({"detail": "simulated backend failure"}),
        ),
    )
    browser_page.locator("#message").fill("رسالة يجب الاحتفاظ بها عند فشل API")
    browser_page.locator("#sendMessage").click()
    browser_page.locator("#messages").get_by_text("simulated backend failure").wait_for(timeout=15000)
    assert browser_page.locator("#message").input_value() == "رسالة يجب الاحتفاظ بها عند فشل API"


def test_unsupported_document_upload_shows_real_error(browser_page):
    browser_page.evaluate("document.body.dataset.authenticated = 'true'")
    browser_page.route(
        "**/api/chat/documents",
        lambda route: route.fulfill(
            status=415,
            content_type="application/json",
            body=json.dumps({"detail": "Only PDF, DOCX, TXT and MD are supported"}),
        ),
    )
    browser_page.locator("#fileUpload").set_input_files(
        {"name": "unsupported.exe", "mimeType": "application/octet-stream", "buffer": b"not a document"}
    )
    browser_page.get_by_text("Only PDF, DOCX, TXT and MD are supported").wait_for(timeout=10000)


def test_document_delete_resets_active_retrieval_scope(browser_page, app_url):
    document_id = "doc-e2e"
    def document_route(route):
        request = route.request
        if request.method == "DELETE":
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"removed": 2, "files_removed": 1}))
        elif request.url.endswith("/outline"):
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"filename": "guide.txt", "pages": 1, "outline": [{"page": 1, "summary": "Document text"}]}))
        else:
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"document_id": document_id, "filename": "guide.txt", "pages": 1, "chunks": 2}))
    browser_page.route(f"**/api/chat/documents/{document_id}**", document_route)
    browser_page.on("dialog", lambda dialog: dialog.accept())
    browser_page.goto(app_url + f"/assistant?doc={document_id}", wait_until="networkidle")
    browser_page.evaluate("document.getElementById('retrievalMode').value = 'selected_document_only'")
    browser_page.locator("#viewerDeleteBtn").click()
    browser_page.wait_for_function("document.getElementById('activeDoc').hidden === true")
    assert browser_page.locator("#retrievalMode").input_value() == "automatic"



def test_send_during_permission_wait_uses_bounded_recognition_shutdown(browser_page):
    calls = []
    mock_chat(browser_page, calls)
    browser_page.add_init_script(
        """
        class FakeRecognition extends EventTarget {
          start() {
            const result = [{ transcript: 'نص صوتي نهائي' }];
            result.isFinal = true;
            this.onresult?.({ resultIndex: 0, results: [result] });
          }
          stop() { /* Deliberately omit the end event to exercise the timeout. */ }
        }
        class FakeRecorder {
          constructor() { this.state = 'inactive'; this.mimeType = 'audio/webm'; }
          start() { this.state = 'recording'; }
          stop() {
            this.ondataavailable?.({ data: new Blob(['last audio chunk'], { type: this.mimeType }) });
            this.state = 'inactive';
            this.onstop?.();
          }
        }
        Object.defineProperty(window, 'SpeechRecognition', { configurable: true, value: FakeRecognition });
        Object.defineProperty(window, 'MediaRecorder', { configurable: true, value: FakeRecorder });
        Object.defineProperty(navigator, 'mediaDevices', {
          configurable: true,
          value: {
            getUserMedia: () => new Promise(resolve => setTimeout(() => {
              const track = { readyState: 'live', enabled: true, stop() { this.readyState = 'ended'; window.__microphoneTrackStopped = true; } };
              resolve({ active: true, getAudioTracks: () => [track], getTracks: () => [track] });
            }, 120))
          }
        });
        """
    )
    browser_page.reload(wait_until="networkidle")
    browser_page.locator("#voiceRecordButton").click()
    browser_page.locator("#sendMessage").click()
    browser_page.get_by_text("E2E assistant reply").wait_for(timeout=15000)
    assert len(calls) == 1
    assert "نص صوتي نهائي" in calls[0]["message"]
    assert browser_page.evaluate("window.__microphoneTrackStopped === true")
    assert browser_page.locator("#voiceRecordButton").get_attribute("aria-pressed") == "false"


def test_media_recorder_start_failure_releases_microphone_and_shows_recovery(browser_page):
    calls = []
    mock_chat(browser_page, calls)
    browser_page.add_init_script(
        """
        class FakeRecognition {
          start() {}
          abort() {}
        }
        class FakeRecorder {
          constructor() { this.state = 'inactive'; this.mimeType = 'audio/webm'; }
          start() {
            const error = new DOMException('Recorder cannot start', 'InvalidStateError');
            throw error;
          }
          stop() { this.state = 'inactive'; this.onstop?.(); }
        }
        const track = {
          readyState: 'live',
          enabled: true,
          stop() { this.readyState = 'ended'; window.__failedRecorderTrackStopped = true; }
        };
        const stream = {
          active: true,
          getAudioTracks: () => [track],
          getTracks: () => [track]
        };
        Object.defineProperty(window, 'SpeechRecognition', { configurable: true, value: FakeRecognition });
        Object.defineProperty(window, 'MediaRecorder', { configurable: true, value: FakeRecorder });
        Object.defineProperty(navigator, 'mediaDevices', {
          configurable: true,
          value: { getUserMedia: async () => stream }
        });
        """
    )
    browser_page.reload(wait_until="networkidle")
    browser_page.locator("#voiceRecordButton").click()
    browser_page.wait_for_function("window.__failedRecorderTrackStopped === true", timeout=5000)
    assert browser_page.locator("#voiceRecordButton").get_attribute("aria-pressed") == "false"
    assert browser_page.locator("#voiceRecordButton").get_attribute("aria-pressed") == "false"
    assert len(calls) == 0


def test_local_whisper_fallback_transcribes_recording_without_browser_speech_api(browser_page):
    calls = []
    mock_chat(browser_page, calls)
    browser_page.route(
        "**/static/js/local-transcriber.js",
        lambda route: route.fulfill(
            status=200,
            content_type="application/javascript",
            body="export async function transcribeAudioBlob(blob, language) { window.__localStt = { size: blob.size, language }; return 'تم تفريغ التسجيل محلياً'; }",
        ),
    )
    browser_page.add_init_script(
        """
        Object.defineProperty(window, 'SpeechRecognition', { configurable: true, value: undefined });
        Object.defineProperty(window, 'webkitSpeechRecognition', { configurable: true, value: undefined });
        class FakeRecorder {
          constructor() { this.state = 'inactive'; this.mimeType = 'audio/webm'; }
          start() { this.state = 'recording'; }
          stop() {
            this.ondataavailable?.({ data: new Blob(['recorded-audio'], { type: this.mimeType }) });
            this.state = 'inactive';
            this.onstop?.();
          }
        }
        const track = { readyState: 'live', enabled: true, stop() { this.readyState = 'ended'; } };
        Object.defineProperty(window, 'MediaRecorder', { configurable: true, value: FakeRecorder });
        Object.defineProperty(navigator, 'mediaDevices', {
          configurable: true,
          value: { getUserMedia: async () => ({ active: true, getAudioTracks: () => [track], getTracks: () => [track] }) }
        });
        """
    )
    browser_page.reload(wait_until="networkidle")
    browser_page.locator("#voiceRecordButton").click()
    browser_page.locator("#sendMessage").click()
    browser_page.get_by_text("E2E assistant reply").wait_for(timeout=15000)
    assert len(calls) == 1
    assert "تم تفريغ التسجيل محلياً" in calls[0]["message"]
    assert browser_page.evaluate("window.__localStt.size > 0") is True
    assert browser_page.evaluate("window.__localStt.language") == "ar-SA"


def test_selected_audio_file_can_be_transcribed_locally(browser_page):
    browser_page.route(
        "**/static/js/local-transcriber.js",
        lambda route: route.fulfill(
            status=200,
            content_type="application/javascript",
            body="export async function transcribeAudioBlob(blob, language) { return 'نص الملف الصوتي'; }",
        ),
    )
    browser_page.locator("#voiceFileInput").set_input_files(
        {"name": "sample.webm", "mimeType": "audio/webm", "buffer": b"fake-audio"}
    )
    browser_page.locator("#voiceTranscribeButton").click()
    browser_page.get_by_text("نص الملف الصوتي").wait_for(timeout=5000)
    assert browser_page.locator("#voiceInsertTranscript").is_enabled()


def test_mixed_arabic_and_ltr_content_uses_direction_isolation(browser_page):
    answer = "## ملخص\\nاستخدم API مع `fetch()` وافتح https://example.com\\n```js\\nconst value = 1;\\n```"
    browser_page.route(
        "**/api/chat",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({"reply": answer, "sources": [], "usage": {"daily_limit": 8}}),
        ),
    )
    browser_page.locator("#message").fill("نسّق النص المختلط")
    browser_page.locator("#sendMessage").click()
    content = browser_page.locator(".message.assistant .message-content").last
    content.get_by_text("ملخص").wait_for(timeout=15000)

    assert content.get_attribute("dir") == "auto"
    assert content.locator("h3.msg-heading").get_attribute("dir") == "auto"
    assert content.locator("bdi[dir='ltr'] code.msg-inline-code").inner_text() == "fetch()"
    assert content.locator("a.msg-link").get_attribute("dir") == "ltr"
    assert content.locator("pre.msg-code").get_attribute("dir") == "ltr"


def test_markdown_table_renders_safely_and_scrolls_on_mobile(browser_page):
    answer = (
        "| الاسم | القيمة |\n"
        "| --- | ---: |\n"
        "| أ | 2 |\n"
        "| <img src=x onerror=alert(1)> | 3 |"
    )
    browser_page.route(
        "**/api/chat",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({"reply": answer, "sources": [], "usage": {"daily_limit": 8}}),
        ),
    )
    browser_page.locator("#message").fill("اعرض نتيجة التحليل في جدول")
    browser_page.locator("#sendMessage").click()

    content = browser_page.locator(".message.assistant .message-content").last
    table = content.locator("table.msg-table")
    table.wait_for(timeout=15000)

    assert table.locator("thead th").all_inner_texts() == ["الاسم", "القيمة"]
    assert table.locator("tbody tr").count() == 2
    assert "<img src=x onerror=alert(1)>" in table.locator("tbody tr").nth(1).inner_text()
    assert content.locator("img").count() == 0

    browser_page.set_viewport_size({"width": 320, "height": 844})
    wrapper = content.locator(".msg-table-wrap")
    assert wrapper.evaluate("(node) => node.scrollWidth > node.clientWidth")


def test_requested_chart_from_active_csv_is_rendered_inside_chat(browser_page):
    browser_page.on("console", lambda message: print("BROWSER CONSOLE:", message.text))
    browser_page.on("pageerror", lambda error: print("BROWSER PAGE ERROR:", error))
    browser_page.on("request", lambda request: print("BROWSER REQUEST:", request.method, request.url))
    browser_page.on("requestfailed", lambda request: print("BROWSER REQUEST FAILED:", request.url, request.failure))
    browser_page.evaluate("document.body.dataset.authenticated = 'true'")
    browser_page.route(
        "**/api/chat/documents",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({"filename": "sales.csv", "pages": 1, "chunks": 1}),
        ),
    )
    browser_page.route(
        "**/api/tools/analyze-file",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {
                    "rows": 2,
                    "columns": ["month", "sales"],
                    "numeric_statistics": {"sales": {"mean": 15, "median": 15}},
                    "numeric_summary": {},
                    "missing_values": {"month": 0, "sales": 0},
                    "duplicate_rows": 0,
                    "outlier_summary": {"sales": {"count": 0}},
                }
            ),
        ),
    )
from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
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
                raise RuntimeError(f"Yemen AI server exited with code {process.returncode}")
            try:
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
        page.goto(app_url + "/assistant", wait_until="networkidle", timeout=45000)
        page.locator("#chatForm").wait_for(state="visible", timeout=15000)
        yield page
        browser.close()


def mock_chat(page, calls):
    def handler(route):
        calls.append(json.loads(route.request.post_data or "{}"))
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({"reply": "E2E assistant reply", "sources": [], "usage": {"daily_limit": 8}}),
        )

    page.route("**/api/chat", handler)


def test_public_assistant_loads_without_page_errors(browser_page):
    errors = []
    browser_page.on("pageerror", lambda error: errors.append(str(error)))
    browser_page.reload(wait_until="networkidle")
    assert browser_page.locator("#chatForm").is_visible()
    assert browser_page.locator("#sendMessage").is_enabled()
    assert not errors


def test_text_message_is_sent_once_and_reply_is_rendered(browser_page):
    calls = []
    mock_chat(browser_page, calls)
    browser_page.locator("#message").fill("اختبار إرسال رسالة")
    browser_page.locator("#sendMessage").click()
    browser_page.get_by_text("E2E assistant reply").wait_for(timeout=15000)
    assert len(calls) == 1
    assert "اختبار إرسال رسالة" in calls[0]["message"]


def test_new_conversation_and_tools_panel_are_interactive(browser_page):
    browser_page.locator("#message").fill("draft that stays in the composer")
    previous_session = browser_page.evaluate("localStorage.getItem('yemen_ai_session')")
    browser_page.locator("#newConversation").click()
    current_session = browser_page.evaluate("localStorage.getItem('yemen_ai_session')")
    assert current_session and current_session != previous_session
    assert browser_page.locator("#message").input_value() == "draft that stays in the composer"
    browser_page.locator("#pythonToolsToggle").click()
    assert browser_page.locator("#pythonToolsPanel").is_visible()
    assert browser_page.locator("#pythonToolsToggle").get_attribute("aria-expanded") == "true"


@pytest.mark.parametrize('typed_message', ['', 'رسالة مكتوبة أثناء التسجيل'])
def test_voice_send_finishes_recording_and_posts_final_transcript_once(browser_page, typed_message):
    calls = []
    mock_chat(browser_page, calls)
    browser_page.add_init_script(
        """
        class FakeRecognition extends EventTarget {
          start() {
            const result = [{ transcript: 'مرحبا هذا اختبار صوتي' }];
            result.isFinal = true;
            this.onresult?.({ resultIndex: 0, results: [result] });
          }
          stop() { this.dispatchEvent(new Event('end')); this.onend?.(); }
          abort() { this.dispatchEvent(new Event('end')); }
        }
        class FakeRecorder {
          constructor() { this.state = 'inactive'; this.mimeType = 'audio/webm'; }
          start() { this.state = 'recording'; }
          stop() {
            this.ondataavailable?.({ data: new Blob(['final-audio-chunk'], { type: this.mimeType }) });
            this.state = 'inactive';
            this.onstop?.();
          }
        }
        Object.defineProperty(window, 'SpeechRecognition', { configurable: true, value: FakeRecognition });
        Object.defineProperty(window, 'MediaRecorder', { configurable: true, value: FakeRecorder });
        Object.defineProperty(navigator, 'mediaDevices', {
          configurable: true,
          value: { getUserMedia: async () => {
            const track = { readyState: 'live', enabled: true, stop() { this.readyState = 'ended'; } };
            return { active: true, getAudioTracks: () => [track], getTracks: () => [track] };
          } }
        });
        """
    )
    browser_page.reload(wait_until="networkidle")
    browser_page.locator("#voiceRecordButton").click()
    if typed_message:
        browser_page.locator("#message").fill(typed_message)
    browser_page.locator("#sendMessage").click()
    browser_page.get_by_text("E2E assistant reply").wait_for(timeout=15000)
    assert len(calls) == 1
    assert "مرحبا هذا اختبار صوتي" in calls[0]["message"]
    if typed_message:
        assert typed_message in calls[0]["message"]
    assert browser_page.locator("#voiceRecordButton").get_attribute("aria-pressed") == "false"


@pytest.mark.parametrize("width", [320, 360, 390, 430])
def test_mobile_composer_remains_available(browser_page, width):
    browser_page.set_viewport_size({"width": width, "height": 844})
    assert browser_page.locator("#message").is_visible()
    assert browser_page.locator("#sendMessage").is_visible()
    assert browser_page.locator("#voiceRecordButton").is_visible()


def test_failed_chat_api_preserves_composer_text(browser_page):
    browser_page.route(
        re.compile(r".*/api/chat/?(?:\?.*)?$"),
        lambda route: route.fulfill(
            status=503,
            content_type="application/json",
            body=json.dumps({"detail": "simulated backend failure"}),
        ),
    )
    browser_page.locator("#message").fill("رسالة يجب الاحتفاظ بها عند فشل API")
    browser_page.locator("#sendMessage").click()
    browser_page.locator("#messages").get_by_text("simulated backend failure").wait_for(timeout=15000)
    assert browser_page.locator("#message").input_value() == "رسالة يجب الاحتفاظ بها عند فشل API"


def test_unsupported_document_upload_shows_real_error(browser_page):
    browser_page.evaluate("document.body.dataset.authenticated = 'true'")
    browser_page.route(
        "**/api/chat/documents",
        lambda route: route.fulfill(
            status=415,
            content_type="application/json",
            body=json.dumps({"detail": "Only PDF, DOCX, TXT and MD are supported"}),
        ),
    )
    browser_page.locator("#fileUpload").set_input_files(
        {"name": "unsupported.exe", "mimeType": "application/octet-stream", "buffer": b"not a document"}
    )
    browser_page.get_by_text("Only PDF, DOCX, TXT and MD are supported").wait_for(timeout=10000)


def test_document_delete_resets_active_retrieval_scope(browser_page, app_url):
    document_id = "doc-e2e"
    def document_route(route):
        request = route.request
        if request.method == "DELETE":
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"removed": 2, "files_removed": 1}))
        elif request.url.endswith("/outline"):
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"filename": "guide.txt", "pages": 1, "outline": [{"page": 1, "summary": "Document text"}]}))
        else:
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"document_id": document_id, "filename": "guide.txt", "pages": 1, "chunks": 2}))
    browser_page.route(f"**/api/chat/documents/{document_id}**", document_route)
    browser_page.on("dialog", lambda dialog: dialog.accept())
    browser_page.goto(app_url + f"/assistant?doc={document_id}", wait_until="networkidle")
    browser_page.evaluate("document.getElementById('retrievalMode').value = 'selected_document_only'")
    browser_page.locator("#viewerDeleteBtn").click()
    browser_page.wait_for_function("document.getElementById('activeDoc').hidden === true")
    assert browser_page.locator("#retrievalMode").input_value() == "automatic"



def test_send_during_permission_wait_uses_bounded_recognition_shutdown(browser_page):
    calls = []
    mock_chat(browser_page, calls)
    browser_page.add_init_script(
        """
        class FakeRecognition extends EventTarget {
          start() {
            const result = [{ transcript: 'نص صوتي نهائي' }];
            result.isFinal = true;
            this.onresult?.({ resultIndex: 0, results: [result] });
          }
          stop() { /* Deliberately omit the end event to exercise the timeout. */ }
        }
        class FakeRecorder {
          constructor() { this.state = 'inactive'; this.mimeType = 'audio/webm'; }
          start() { this.state = 'recording'; }
          stop() {
            this.ondataavailable?.({ data: new Blob(['last audio chunk'], { type: this.mimeType }) });
            this.state = 'inactive';
            this.onstop?.();
          }
        }
        Object.defineProperty(window, 'SpeechRecognition', { configurable: true, value: FakeRecognition });
        Object.defineProperty(window, 'MediaRecorder', { configurable: true, value: FakeRecorder });
        Object.defineProperty(navigator, 'mediaDevices', {
          configurable: true,
          value: {
            getUserMedia: () => new Promise(resolve => setTimeout(() => {
              const track = { readyState: 'live', enabled: true, stop() { this.readyState = 'ended'; window.__microphoneTrackStopped = true; } };
              resolve({ active: true, getAudioTracks: () => [track], getTracks: () => [track] });
            }, 120))
          }
        });
        """
    )
    browser_page.reload(wait_until="networkidle")
    browser_page.locator("#voiceRecordButton").click()
    browser_page.locator("#sendMessage").click()
    browser_page.get_by_text("E2E assistant reply").wait_for(timeout=15000)
    assert len(calls) == 1
    assert "نص صوتي نهائي" in calls[0]["message"]
    assert browser_page.evaluate("window.__microphoneTrackStopped === true")
    assert browser_page.locator("#voiceRecordButton").get_attribute("aria-pressed") == "false"


def test_media_recorder_start_failure_releases_microphone_and_shows_recovery(browser_page):
    calls = []
    mock_chat(browser_page, calls)
    browser_page.add_init_script(
        """
        class FakeRecognition {
          start() {}
          abort() {}
        }
        class FakeRecorder {
          constructor() { this.state = 'inactive'; this.mimeType = 'audio/webm'; }
          start() {
            const error = new DOMException('Recorder cannot start', 'InvalidStateError');
            throw error;
          }
          stop() { this.state = 'inactive'; this.onstop?.(); }
        }
        const track = {
          readyState: 'live',
          enabled: true,
          stop() { this.readyState = 'ended'; window.__failedRecorderTrackStopped = true; }
        };
        const stream = {
          active: true,
          getAudioTracks: () => [track],
          getTracks: () => [track]
        };
        Object.defineProperty(window, 'SpeechRecognition', { configurable: true, value: FakeRecognition });
        Object.defineProperty(window, 'MediaRecorder', { configurable: true, value: FakeRecorder });
        Object.defineProperty(navigator, 'mediaDevices', {
          configurable: true,
          value: { getUserMedia: async () => stream }
        });
        """
    )
    browser_page.reload(wait_until="networkidle")
    browser_page.locator("#voiceRecordButton").click()
    browser_page.wait_for_function("window.__failedRecorderTrackStopped === true", timeout=5000)
    assert browser_page.locator("#voiceRecordButton").get_attribute("aria-pressed") == "false"
    assert browser_page.locator("#voiceRecordButton").get_attribute("aria-pressed") == "false"
    assert len(calls) == 0


def test_local_whisper_fallback_transcribes_recording_without_browser_speech_api(browser_page):
    calls = []
    mock_chat(browser_page, calls)
    browser_page.route(
        "**/static/js/local-transcriber.js",
        lambda route: route.fulfill(
            status=200,
            content_type="application/javascript",
            body="export async function transcribeAudioBlob(blob, language) { window.__localStt = { size: blob.size, language }; return 'تم تفريغ التسجيل محلياً'; }",
        ),
    )
    browser_page.add_init_script(
        """
        Object.defineProperty(window, 'SpeechRecognition', { configurable: true, value: undefined });
        Object.defineProperty(window, 'webkitSpeechRecognition', { configurable: true, value: undefined });
        class FakeRecorder {
          constructor() { this.state = 'inactive'; this.mimeType = 'audio/webm'; }
          start() { this.state = 'recording'; }
          stop() {
            this.ondataavailable?.({ data: new Blob(['recorded-audio'], { type: this.mimeType }) });
            this.state = 'inactive';
            this.onstop?.();
          }
        }
        const track = { readyState: 'live', enabled: true, stop() { this.readyState = 'ended'; } };
        Object.defineProperty(window, 'MediaRecorder', { configurable: true, value: FakeRecorder });
        Object.defineProperty(navigator, 'mediaDevices', {
          configurable: true,
          value: { getUserMedia: async () => ({ active: true, getAudioTracks: () => [track], getTracks: () => [track] }) }
        });
        """
    )
    browser_page.reload(wait_until="networkidle")
    browser_page.locator("#voiceRecordButton").click()
    browser_page.locator("#sendMessage").click()
    browser_page.get_by_text("E2E assistant reply").wait_for(timeout=15000)
    assert len(calls) == 1
    assert "تم تفريغ التسجيل محلياً" in calls[0]["message"]
    assert browser_page.evaluate("window.__localStt.size > 0") is True
    assert browser_page.evaluate("window.__localStt.language") == "ar-SA"


def test_selected_audio_file_can_be_transcribed_locally(browser_page):
    browser_page.route(
        "**/static/js/local-transcriber.js",
        lambda route: route.fulfill(
            status=200,
            content_type="application/javascript",
            body="export async function transcribeAudioBlob(blob, language) { return 'نص الملف الصوتي'; }",
        ),
    )
    browser_page.locator("#voiceFileInput").set_input_files(
        {"name": "sample.webm", "mimeType": "audio/webm", "buffer": b"fake-audio"}
    )
    browser_page.locator("#voiceTranscribeButton").click()
    browser_page.get_by_text("نص الملف الصوتي").wait_for(timeout=5000)
    assert browser_page.locator("#voiceInsertTranscript").is_enabled()


def test_mixed_arabic_and_ltr_content_uses_direction_isolation(browser_page):
    answer = "## ملخص\\nاستخدم API مع `fetch()` وافتح https://example.com\\n```js\\nconst value = 1;\\n```"
    browser_page.route(
        "**/api/chat",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({"reply": answer, "sources": [], "usage": {"daily_limit": 8}}),
        ),
    )
    browser_page.locator("#message").fill("نسّق النص المختلط")
    browser_page.locator("#sendMessage").click()
    content = browser_page.locator(".message.assistant .message-content").last
    content.get_by_text("ملخص").wait_for(timeout=15000)

    assert content.get_attribute("dir") == "auto"
    assert content.locator("h3.msg-heading").get_attribute("dir") == "auto"
    assert content.locator("bdi[dir='ltr'] code.msg-inline-code").inner_text() == "fetch()"
    assert content.locator("a.msg-link").get_attribute("dir") == "ltr"
    assert content.locator("pre.msg-code").get_attribute("dir") == "ltr"


def test_markdown_table_renders_safely_and_scrolls_on_mobile(browser_page):
    answer = (
        "| الاسم | القيمة |\n"
        "| --- | ---: |\n"
        "| أ | 2 |\n"
        "| <img src=x onerror=alert(1)> | 3 |"
    )
    browser_page.route(
        "**/api/chat",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({"reply": answer, "sources": [], "usage": {"daily_limit": 8}}),
        ),
    )
    browser_page.locator("#message").fill("اعرض نتيجة التحليل في جدول")
    browser_page.locator("#sendMessage").click()

    content = browser_page.locator(".message.assistant .message-content").last
    table = content.locator("table.msg-table")
    table.wait_for(timeout=15000)

    assert table.locator("thead th").all_inner_texts() == ["الاسم", "القيمة"]
    assert table.locator("tbody tr").count() == 2
    assert "<img src=x onerror=alert(1)>" in table.locator("tbody tr").nth(1).inner_text()
    assert content.locator("img").count() == 0

    browser_page.set_viewport_size({"width": 320, "height": 844})
    wrapper = content.locator(".msg-table-wrap")
    assert wrapper.evaluate("(node) => node.scrollWidth > node.clientWidth")


def test_requested_chart_from_active_csv_is_rendered_inside_chat(browser_page):
    browser_page.on("console", lambda message: print("BROWSER CONSOLE:", message.text))
    browser_page.on("pageerror", lambda error: print("BROWSER PAGE ERROR:", error))
    browser_page.evaluate("document.body.dataset.authenticated = 'true'")
    browser_page.route(
        "**/api/chat/documents",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({"filename": "sales.csv", "pages": 1, "chunks": 1}),
        ),
    )
    browser_page.route(
        "**/api/tools/analyze-file",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {
                    "rows": 2,
                    "columns": ["month", "sales"],
                    "numeric_statistics": {"sales": {"mean": 15, "median": 15}},
                    "numeric_summary": {},
                    "missing_values": {"month": 0, "sales": 0},
                    "duplicate_rows": 0,
                    "outlier_summary": {"sales": {"count": 0}},
                }
            ),
        ),
    )

    chart_calls = []

    def chart_route(route):
        chart_calls.append(route.request.post_data or "")
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {
                    "chart": {
                        "data": [{"type": "bar", "x": ["يناير", "فبراير"], "y": [10, 20]}],
                        "layout": {"title": "Sales"},
                    },
                    "rows": 2,
                }
            ),
        )

    browser_page.route("**/api/tools/chart-file", chart_route)
    browser_page.route(
        "**/api/tools/plotly.js",
        lambda route: route.fulfill(
            status=200,
            content_type="application/javascript",
            body="window.Plotly={newPlot:(node)=>{node.dataset.plotRendered='true';return Promise.resolve();}};",
        ),
    )

    browser_page.locator("#fileUpload").set_input_files(
        {"name": "sales.csv", "mimeType": "text/csv", "buffer": b"month,sales\nJan,10\nFeb,20"}
    )
    browser_page.locator("#activeDoc").filter(has_text="sales.csv").wait_for(timeout=15000)
    browser_page.locator("#message").fill("ارسم مخططاً بيانياً للمبيعات")
    browser_page.locator("#sendMessage").click()
    browser_page.get_by_text("سأعرض الرسم من بيانات الملف.", exact=False).wait_for(timeout=15000)

    assert len(chart_calls) == 1, browser_page.locator("body").inner_text()
    plot = browser_page.locator(".message-chart-plot")
    plot.wait_for(timeout=15000)
    assert plot.get_attribute("data-plot-rendered") == "true"
    assert "sales.csv" in browser_page.locator(".message-chart-title").inner_text()
    assert len(chart_calls) == 1
    assert "month" in chart_calls[0]
    assert "sales" in chart_calls[0]
    assert "bar" in chart_calls[0]
