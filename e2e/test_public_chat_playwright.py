from __future__ import annotations

import json
import os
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


def test_voice_send_finishes_recording_and_posts_final_transcript_once(browser_page):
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
          value: { getUserMedia: async () => ({ getTracks: () => [{ stop() {} }] }) }
        });
        """
    )
    browser_page.reload(wait_until="networkidle")
    browser_page.locator("#voiceRecordButton").click()
    browser_page.locator("#sendMessage").click()
    browser_page.get_by_text("E2E assistant reply").wait_for(timeout=15000)
    assert len(calls) == 1
    assert "مرحبا هذا اختبار صوتي" in calls[0]["message"]
    assert browser_page.locator("#voiceRecordButton").get_attribute("aria-pressed") == "false"


@pytest.mark.parametrize("width", [320, 360, 390, 430])
def test_mobile_composer_remains_available(browser_page, width):
    browser_page.set_viewport_size({"width": width, "height": 844})
    assert browser_page.locator("#message").is_visible()
    assert browser_page.locator("#sendMessage").is_visible()
    assert browser_page.locator("#voiceRecordButton").is_visible()
