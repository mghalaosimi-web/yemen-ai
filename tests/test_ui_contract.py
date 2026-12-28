from fastapi.testclient import TestClient
from app.main import app

def test_pages_load():
    c=TestClient(app)
    assert c.get('/').status_code==200
    assert c.get('/static/style.css').status_code==200

def test_demo_login():
    c=TestClient(app)
    r=c.post('/api/auth/login',json={'username':'admin','password':'YemenAI2026!'})
    assert r.status_code==200


def test_assistant_exposes_three_supported_ai_modes():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    html = (root / "app/static/03-ai-assistant.html").read_text(encoding="utf-8")
    js = (root / "app/static/js/portal-v2.js").read_text(encoding="utf-8")
    assert 'id="aiMode"' in html
    for mode in ("fast", "deep", "agent"):
        assert f'value="{mode}"' in html
    assert "aiMode: 'fast'" in js
    assert "allowedModes = ['fast', 'deep', 'agent']" in js
    mode_select = html.split('<select id="aiMode"', 1)[1].split("</select>", 1)[0]
    assert 'value="balanced"' not in mode_select
    assert 'value="balanced"' in html.split('<select id="responseDetail"', 1)[1].split("</select>", 1)[0]
    assert "ai_mode: aiMode" in js

def test_composer_menu_does_not_duplicate_primary_composer_actions():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    html = (root / "app/static/03-ai-assistant.html").read_text(encoding="utf-8")
    menu = html.split('id="composerMenu"', 1)[1].split("</div>", 1)[0]
    assert 'for="fileUpload"' not in menu
    assert 'id="composerAnalysisAction"' not in menu
    assert 'id="composerSettingsAction"' not in menu
    assert 'for="voiceFileInput"' in menu
    assert 'aria-haspopup="menu"' in html
    assert "الوكيل — تنسيق بين النماذج وصياغة إجابة موحدة" in html

def test_mode_availability_disables_unconfigured_options_and_falls_back():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    js = (root / "app/static/js/portal-v2.js").read_text(encoding="utf-8")
    assert "option.disabled = unavailable" in js
    assert "firstAvailableMode" in js
    assert "localStorage.setItem('yai_chat_aiMode', firstAvailableMode)" in js
    assert "No AI modes are currently available." in js
