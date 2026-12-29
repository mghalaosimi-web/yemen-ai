from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from backend.services import tool_runtime
from backend.services.automatic_tool_router import AutomaticToolRouter
from backend.services.conversation_orchestrator import _needs_external_research


def test_evaluate_math_arabic_and_safety():
    assert tool_runtime.evaluate_math("15% من 2400")["result"] == 360
    assert tool_runtime.evaluate_math("١٠ + ٢٠ × ٣")["result"] == 70
    assert tool_runtime.evaluate_math("sqrt(144) + 2^3")["result"] == 20

    with pytest.raises(ValueError):
        tool_runtime.evaluate_math("__import__('os').system('id')")
    with pytest.raises(ValueError):
        tool_runtime.evaluate_math("2 ** 5000")
    with pytest.raises(ValueError):
        tool_runtime.evaluate_math("10 / 0")


def test_convert_units_arabic_and_english():
    assert tool_runtime.convert_units(2.5, "km", "m")["result"] == 2500
    assert tool_runtime.convert_units(3, "كجم", "جم")["result"] == 3000
    assert tool_runtime.convert_units(100, "c", "f")["result"] == 212
    assert tool_runtime.convert_units(2, "gb", "mb")["result"] == 2048

    with pytest.raises(ValueError):
        tool_runtime.convert_units(10, "km", "kg")


def test_analyze_json_and_text():
    j = tool_runtime.analyze_json('{"name": "Yemen AI", "features": [1, 2, 3]}')
    assert j["valid"] is True
    assert j["root_type"] == "dict"
    assert j["item_count"] == 2
    assert j["max_depth"] == 2
    assert "name" in j["top_keys"]

    t = tool_runtime.analyze_text("الذكاء الاصطناعي في اليمن يتطور بسرعة.", strip_diacritics=True)
    assert t["words"] == 6
    assert t["arabic_characters"] > 10
    assert t["reading_time_seconds"] >= 1


def test_automatic_tool_router_new_intents():
    router = AutomaticToolRouter()

    math_res = router.execute("احسب 20% من 500")
    assert math_res is not None
    assert math_res["tool"] == "math_calculator"
    assert "100" in math_res["answer"]

    conv_res = router.execute("حول 5 كم إلى متر")
    assert conv_res is not None
    assert conv_res["tool"] == "unit_converter"
    assert "5000" in conv_res["answer"]

    json_res = router.execute('حلل JSON التالي:\n```json\n{"a": 1, "b": {"c": 2}}\n```')
    assert json_res is not None
    assert json_res["tool"] == "json_analyzer"

    text_res = router.execute("إحصائيات النص: مرحبا بكم في منصة يمن الذكاء الاصطناعي")
    assert text_res is not None
    assert text_res["tool"] == "text_analyzer"

    assert router.execute("مرحبا كيف حالك اليوم؟") is None


def test_external_research_url_and_freshness_markers():
    assert _needs_external_research("راجع https://example.com/docs") is True
    assert _needs_external_research("ما هو أحدث إصدار في 2026؟") is True
    assert _needs_external_research("مرحبا") is False


def test_security_headers_and_health_capabilities():
    client = TestClient(app)
    resp = client.get("/api/health", headers={"X-Request-ID": "test-req-12345"})
    assert resp.status_code == 200
    assert resp.headers.get("X-Request-ID") == "test-req-12345"
    assert "X-Process-Time-Ms" in resp.headers
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"

    body = resp.json()
    assert body["status"] == "ok"
    tools = body["capabilities"]["automatic_tools"]
    assert "math_calculator" in tools
    assert "unit_converter" in tools
    assert "json_analyzer" in tools
    assert "text_analyzer" in tools
    assert "datetime_utility" in tools
    assert "developer_encoder" in tools
    assert "providers_configured" in body["capabilities"]
    assert isinstance(body["capabilities"]["providers_configured"]["gemini"], bool)


def test_datetime_and_encoder_tools_and_routing():
    dt = tool_runtime.datetime_info("2026-01-01", "2026-01-31")
    assert dt["days_difference"] == 30
    assert "yemen_time" in dt

    enc = tool_runtime.hash_or_encode("Yemen AI", "base64_encode")
    assert enc["output"] == "WWVtZW4gQUk="
    assert tool_runtime.hash_or_encode(enc["output"], "base64_decode")["output"] == "Yemen AI"
    assert len(tool_runtime.hash_or_encode("Yemen AI", "sha256")["output"]) == 64

    router = AutomaticToolRouter()
    diff_res = router.execute("الفرق بين 2026-01-01 و 2026-02-01")
    assert diff_res is not None
    assert diff_res["tool"] == "datetime_utility"
    assert "31" in diff_res["answer"]

    now_res = router.execute("كم الساعة الآن؟")
    assert now_res is not None
    assert now_res["tool"] == "datetime_utility"

    b64_res = router.execute("شفر base64: مرحبا")
    assert b64_res is not None
    assert b64_res["tool"] == "developer_encoder"


def test_expired_token_recovery_via_logout():
    client = TestClient(app)
    client.cookies.set("yemen_ai_token", "invalid.expired.token")
    res = client.post("/api/chat", json={"message": "احسب 2 + 2", "ai_mode": "fast"})
    assert res.status_code == 401

    logout_res = client.post("/api/auth/logout")
    assert logout_res.status_code == 200
    client.cookies.delete("yemen_ai_token")

    recovered = client.post("/api/chat", json={"message": "احسب 2 + 2", "ai_mode": "fast"})
    assert recovered.status_code == 200
    assert recovered.json().get("reply")


def test_agent_provider_synthesis_uses_real_newlines():
    from backend.ai.provider import AgentProvider

    captured = {}

    class _FakeProvider:
        def __init__(self, name, answer):
            self.name = name
            self.answer = answer

        def status(self):
            return {"provider": self.name, "configured": True, "api_key_configured": True}

        def generate(self, prompt, system=""):
            captured[self.name] = prompt
            return self.answer

    agent = AgentProvider(
        _FakeProvider("openrouter", "first assessment"),
        _FakeProvider("gemini", "second assessment"),
    )
    out = agent.generate("hello")
    assert out == "second assessment"
    assert "\\n" not in captured["gemini"]
    assert "\n\nAssessment (OpenRouter):\nfirst assessment" in captured["gemini"]


def test_logout_cookie_attributes_and_portal_request_id():
    client = TestClient(app)
    logout_res = client.post("/api/auth/logout")
    assert logout_res.status_code == 200
    set_cookie = logout_res.headers.get("set-cookie", "").lower()
    assert "yemen_ai_token=" in set_cookie
    assert "path=/" in set_cookie
    assert "samesite=lax" in set_cookie
    assert "httponly" in set_cookie

    redir = client.get("/training", headers={"X-Request-ID": "bad id!@#"}, follow_redirects=False)
    assert redir.status_code == 303
    req_id = redir.headers.get("x-request-id", "")
    assert req_id and req_id != "bad id!@#"


def test_auth_entry_clears_deleted_user_cookie(monkeypatch):
    from app.data import database
    from app.services.auth_service import create_token

    client = TestClient(app)
    ghost_token = create_token("ghost_deleted_user_999", "user")
    monkeypatch.setattr(database, "get_user", lambda _u: None)
    client.cookies.set("yemen_ai_token", ghost_token)
    res = client.get("/", follow_redirects=False)
    assert res.status_code == 200
    assert 'id="loginForm"' in res.text
    assert "auth-step-indicator" in res.text
    assert "yemen_ai_token=" in res.headers.get("set-cookie", "").lower()


def test_voice_call_settings_logo_and_fast_timeout():
    from backend.ai.provider import _provider_timeout

    assert _provider_timeout() == 30.0

    client = TestClient(app)
    assistant_html = client.get("/assistant").text
    assert "yemenSettingsBrandCard" in assistant_html
    assert "renderYemenAILogo(200, 'full')" in assistant_html
    assert "liveVoiceCallBtn" in assistant_html
    assert "yemenVoiceCallOverlay" in assistant_html
    assert "popstate" in assistant_html


def test_admin_access_logs_audit_and_rbac():
    from app.data.database import create_user, get_user
    from app.services.auth_service import create_token, hash_password

    client = TestClient(app)
    assert client.get("/api/admin/access-logs").status_code == 401

    user_tok = create_token("access_log_regular_user", "user")
    client.cookies.set("yemen_ai_token", user_tok)
    assert client.get("/api/admin/access-logs").status_code == 403
    assert client.get("/api/admin/access-logs.csv").status_code == 403
    client.cookies.clear()

    if not get_user("audit_test_user"):
        create_user("audit_test_user", hash_password("StrongPass!2026"), "user")

    bad_login = client.post("/api/auth/login", json={"username": "audit_test_user", "password": "wrong"})
    assert bad_login.status_code == 401

    good_login = client.post("/api/auth/login", json={"username": "audit_test_user", "password": "StrongPass!2026"})
    assert good_login.status_code == 200
    assert client.post("/api/auth/logout").status_code == 200

    admin_tok = create_token("access_log_admin", "admin")
    client.cookies.set("yemen_ai_token", admin_tok)

    res = client.get("/api/admin/access-logs?event=all&limit=50")
    assert res.status_code == 200
    data = res.json()
    actions = [row["action"] for row in data["logs"]]
    assert "login" in actions
    assert "logout" in actions
    assert "login_failed" in actions
    assert data["summary"]["logins_today"] >= 1
    assert data["summary"]["logouts_today"] >= 1
    assert data["summary"]["failed_today"] >= 1

    csv_res = client.get("/api/admin/access-logs.csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers.get("content-type", "")
    assert "audit_test_user" in csv_res.text

    admin_html = client.get("/administration")
    assert admin_html.status_code == 200
    assert 'id="access-log-section"' in admin_html.text
    assert 'id="kpiLoginsToday"' in admin_html.text
    assert 'id="kpiLogoutsToday"' in admin_html.text






