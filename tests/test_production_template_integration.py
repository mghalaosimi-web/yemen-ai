from fastapi.testclient import TestClient

from app.main import app


def test_canonical_uploaded_template_is_served_as_the_assistant_source() -> None:
    client = TestClient(app)
    assert client.get("/").status_code == 200
    res = client.get("/assistant")
    assert res.status_code == 200
    assert "window.__YAI_BRIDGE" in res.text
    assert "/static/js/yemen-ai-unified-runtime.js" in res.text
    assert 'id="viewChat"' in res.text
    assert 'id="viewProjects"' in res.text
    assert 'id="viewExtensions"' in res.text


def test_template_exposes_only_the_approved_yemen_ai_modes() -> None:
    client = TestClient(app)
    html = client.get("/assistant").text
    assert 'data-mode="FLASH"' in html
    assert 'data-mode="DEEP"' in html
    assert 'data-mode="AGENT"' in html
    assert "yemen-ai-unified-runtime.js" in html


def test_unified_ui_removes_dummy_data_and_wires_real_views() -> None:
    client = TestClient(app)
    html = client.get("/assistant").text
    assert "محمد العصيمي" not in html
    assert "yai_live_****94c2" not in html
    assert 'id="viewModule"' in html
    assert 'id="accountModal"' in html


def test_rich_markdown_and_safe_escaping_present() -> None:
    client = TestClient(app)
    html = client.get("/assistant").text
    assert "function escapeHtml(" in html
    assert "function formatRich(" in html


def test_mobile_and_rtl_layout_support_present() -> None:
    client = TestClient(app)
    html = client.get("/assistant").text
    assert 'dir="rtl"' in html
    assert 'id="mobileMenuBtn"' in html
    assert 'id="sbBackdrop"' in html
