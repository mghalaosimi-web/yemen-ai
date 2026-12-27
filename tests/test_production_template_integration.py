from __future__ import annotations

import base64
import gzip
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
TEMPLATE_DIR = APP / "templates"


def _production_template() -> str:
    parts = [
        TEMPLATE_DIR / f"yemen-ai-production.part{index:02d}.b64"
        for index in range(9)
    ]
    assert all(part.is_file() for part in parts)
    encoded = "".join(part.read_text(encoding="ascii").strip() for part in parts)
    return gzip.decompress(base64.b64decode(encoded, validate=True)).decode("utf-8")


def test_supplied_template_asset_is_complete_and_decodable() -> None:
    html = _production_template()
    assert "<!DOCTYPE html>" in html
    assert 'id="authModal"' in html
    assert 'id="voiceBar"' in html
    assert 'id="settingsView"' in html
    assert "YEMEN AI" in html
    assert "M.GH.AL" in html


def test_template_uses_only_the_three_yemen_ai_modes() -> None:
    html = _production_template()
    for label in ("Yemen AI · Flash", "Yemen AI · Deep", "Yemen AI · Agent"):
        assert label in html
    for provider in ("OpenAI", "Gemini", "OpenRouter", "Groq", "Mistral"):
        assert provider not in html


def test_prototype_responses_and_fake_auth_codes_are_removed() -> None:
    html = _production_template()
    for marker in ("DEMO_PDF_FILE", "482910", "runSimulation", "Simulated response"):
        assert marker not in html


def test_real_backend_contracts_are_wired_into_the_template() -> None:
    html = _production_template()
    for endpoint in (
        "/api/chat",
        "/api/chat/documents",
        "/api/ai/modes",
        "/api/conversations",
        "/api/auth/me",
        "/api/auth/login",
        "/api/auth/register",
        "/api/auth/logout",
        "/api/chat/feedback",
    ):
        assert endpoint in html


def test_auth_layout_patch_is_served_with_the_template() -> None:
    main_source = (APP / "main.py").read_text(encoding="utf-8")
    auth_patch = TEMPLATE_DIR / "yemen-ai-production-auth.js"
    assert auth_patch.is_file()
    assert "auth_patch = template_dir / 'yemen-ai-production-auth.js'" in main_source
    assert "function renderAuthView(view)" in auth_patch.read_text(encoding="utf-8")
    assert "api/auth/login" in auth_patch.read_text(encoding="utf-8")
