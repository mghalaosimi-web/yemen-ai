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
            getUserMedia: () => new Promise(resolve => setTimeout(() => resolve({
              getTracks: () => [{ stop() { window.__microphoneTrackStopped = true; } }]
            }), 120))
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
