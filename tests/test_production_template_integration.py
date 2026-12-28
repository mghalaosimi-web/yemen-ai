from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
REFERENCE = ROOT / "reference" / "yemen-ai.html"
ADAPTER = APP / "static" / "js" / "yemen-ai-production-integration.js"
AUTH_PATCH = APP / "templates" / "yemen-ai-production-auth.js"


def test_canonical_uploaded_template_is_served_as_the_assistant_source() -> None:
    html = REFERENCE.read_text(encoding="utf-8")
    main_source = (APP / "main.py").read_text(encoding="utf-8")
    assert html.startswith("<!DOCTYPE html>")
    assert 'id="authModal"' in html
    assert 'id="voiceBar"' in html
    assert 'id="settingsView"' in html
    assert "YEMEN AI" in html
    assert "M.GH.AL" in html
    assert "BASE.parent / 'reference' / 'yemen-ai.html'" in main_source


def test_template_exposes_only_the_approved_yemen_ai_modes() -> None:
    html = REFERENCE.read_text(encoding="utf-8")
    for label in ("Yemen AI · Flash", "Yemen AI · Deep", "Yemen AI · Agent"):
        assert label in html
    for provider in ("OpenAI", "Gemini", "OpenRouter", "Groq", "Mistral"):
        assert provider not in html


def test_live_adapter_replaces_simulated_responses_with_backend_calls() -> None:
    adapter = ADAPTER.read_text(encoding="utf-8")
    for endpoint in ("/api/chat", "/api/chat/documents", "/api/ai/modes", "/api/auth/me", "/api/conversations", "/api/chat/feedback"):
        assert endpoint in adapter
    assert "runSimulation = async function" in adapter
    assert "credentials: 'same-origin'" in adapter
    assert "document_id: documentId" in adapter
    assert "ai_mode: modeMap[chosenMode]" in adapter
    assert "loadServerHistory" in adapter
    assert "loadServerConversations" in adapter
    assert "/api/auth/google/status" in adapter
    assert "option.disabled = unavailable" in adapter
    assert "option.setAttribute('aria-disabled', String(unavailable))" in adapter


def test_real_auth_patch_is_present_and_replaces_prototype_auth() -> None:
    main_source = (APP / "main.py").read_text(encoding="utf-8")
    auth_patch = AUTH_PATCH.read_text(encoding="utf-8")
    assert "auth_patch = template_dir / 'yemen-ai-production-auth.js'" in main_source
    assert "function renderAuthView(view)" in auth_patch
    assert "/api/auth/login" in auth_patch
    assert "/api/auth/register" in auth_patch
    assert "/api/auth/logout" in auth_patch
    assert "482910" not in auth_patch


def test_uploaded_file_object_is_preserved_for_real_document_ingestion() -> None:
    main_source = (APP / "main.py").read_text(encoding="utf-8")
    adapter = ADAPTER.read_text(encoding="utf-8")
    assert "rawFile: f" in main_source
    assert "form.append('file', file.rawFile, file.name)" in adapter


def test_chat_contract_keeps_existing_backend_modes_and_payload_fields() -> None:
    routes = (APP / "api" / "routes.py").read_text(encoding="utf-8")
    assert "ai_mode: str = Field(default=\"fast\", pattern=\"^(fast|deep|agent)$\")" in routes
    assert "retrieval_mode:str=Field(default='automatic'" in routes
    assert "@router.post('/chat')" in routes
    assert "@router.post('/chat/documents')" in routes



def test_unavailable_lab_controls_remain_disabled_after_the_original_grid_renders() -> None:
    adapter = ADAPTER.read_text(encoding="utf-8")
    assert "const renderLabGridOriginal = renderLabGrid" in adapter
    assert "renderLabGrid = function ()" in adapter
    assert "button.setAttribute('aria-disabled', 'true')" in adapter


def test_voice_fallback_never_invents_transcribed_words() -> None:
    main_source = (APP / "main.py").read_text(encoding="utf-8")
    assert "Speech recognition is not supported in this browser." in main_source
    assert "Could not start speech recognition." in main_source
    assert "if (!SR) { startSimDictation(); return; }" in main_source



def test_sidebar_actions_use_server_contracts_or_are_disabled() -> None:
    adapter = ADAPTER.read_text(encoding="utf-8")
    routes = (APP / "api" / "routes.py").read_text(encoding="utf-8")
    assert "method: 'DELETE'" in adapter
    assert "renderSidebar = function ()" in adapter
    assert "[data-pin-chat], [data-rename-chat]" in adapter
    assert "el.voicePauseBtn.disabled = true" in adapter
    assert "@router.delete('/conversations/{session_id}')" in routes



def test_unavailable_auth_controls_are_disabled_instead_of_simulated() -> None:
    auth_patch = AUTH_PATCH.read_text(encoding="utf-8")
    assert "googleModeBtn.disabled=true" in auth_patch
    assert "fBtn.disabled=true" in auth_patch


def test_custom_logo_upload_controls_are_removed_and_official_logo_is_fixed() -> None:
    html = REFERENCE.read_text(encoding="utf-8")
    for removed_control in (
        'settingsLogoPreview',
        'uploadLogoBtn',
        'resetLogoBtn',
        'logoFileInput',
        'customLogo',
        'secLogo',
    ):
        assert removed_control not in html
    assert 'function renderYemenAILogo(size, variant)' in html
    assert 'YEMEN AI' in html


def test_rich_markdown_renderer_handles_arabic_labels_lists_tables_tasks_and_code() -> None:
    html = REFERENCE.read_text(encoding="utf-8")
    assert "function renderInlineMd(str)" in html
    assert "function renderMarkdown(md)" in html
    assert "const sourceLines = source.split('\\n')" in html
    assert "for (let lineIndex = 0; lineIndex < sourceLines.length; lineIndex++)" in html
    assert "const opening = sourceLines[lineIndex].match(" in html
    assert "const closingPattern = new RegExp(" in html
    assert "An unmatched opener is prose" in html
    assert "escHtml(code)" in html
    assert '<pre dir="ltr" style="text-align:left; direction:ltr;"><code>' in html
    assert "never rewrite source code" in html
    assert "const task = item.text.match(/^\\[([ xX])\\]\\s+(.+)$/)" in html
    assert "role=\"region\" tabindex=\"0\"" in html
    assert "data-copy-code=\"" in html
    assert ".msg-content .task-checkbox" in html
    assert "unicode-bidi: plaintext" in html


def test_markdown_renderer_keeps_custom_logo_controls_removed() -> None:
    html = REFERENCE.read_text(encoding="utf-8")
    for control in ("settingsLogoPreview", "uploadLogoBtn", "resetLogoBtn", "logoFileInput", "customLogo"):
        assert control not in html


def test_navigation_history_and_back_forward_restore_view_and_chat() -> None:
    html = REFERENCE.read_text(encoding="utf-8")
    assert "function currentNavigationState()" in html
    assert "function renderNavigationState(payload)" in html
    assert "window.addEventListener('popstate'" in html
    assert "history.pushState(payload" in html
    assert "navigateView('settings')" in html


def test_transient_ui_and_mobile_layout_have_safe_cleanup() -> None:
    html = REFERENCE.read_text(encoding="utf-8")
    assert "if (e.key !== 'Escape') return" in html
    assert "if (e.target === modal) modal.classList.remove('open')" in html
    assert "window.addEventListener('resize'" in html
    assert "window.addEventListener('pagehide'" in html
    assert "closeTransientUI()" in html


def test_navigation_hardening_preserves_fixed_branding() -> None:
    html = REFERENCE.read_text(encoding="utf-8")
    for control in ("settingsLogoPreview", "uploadLogoBtn", "resetLogoBtn", "logoFileInput", "customLogo"):
        assert control not in html
    assert "function renderYemenAILogo(size, variant)" in html

def test_rich_renderer_supports_nested_lists_and_mermaid_flowcharts() -> None:
    html = REFERENCE.read_text(encoding="utf-8")
    assert "function renderMermaidFlowchart(source)" in html
    assert "renderListAt(indent, ordered)" in html
    assert "md-flow-node" in html
    assert "md-flow-edge-label" in html
    assert "String(lang).toLowerCase() === 'mermaid'" in html


def test_flowchart_styles_are_responsive_and_direction_safe() -> None:
    html = REFERENCE.read_text(encoding="utf-8")
    assert ".md-diagram" in html
    assert ".md-flow-nodes" in html
    assert ".md-flow-node.decision" in html
    assert "unicode-bidi: plaintext" in html
    assert "@media (max-width: 600px)" in html



def test_registration_ui_matches_backend_rules_and_prevents_repeat_submit() -> None:
    auth_patch = (APP / "templates" / "yemen-ai-production-auth.js").read_text(encoding="utf-8")
    legacy_html = (APP / "static" / "03-ai-assistant.html").read_text(encoding="utf-8")
    legacy_js = (APP / "static" / "js" / "portal-v2.js").read_text(encoding="utf-8")
    assert 'pattern="[A-Za-z0-9_.-]+"' in auth_patch
    assert "authPassConfirm" in auth_patch
    assert "Passwords do not match." in auth_patch
    assert "button.disabled=true" in auth_patch
    assert "registerPasswordConfirm" in legacy_html
    assert "كلمتا المرور غير متطابقتين" in legacy_js
    assert "username.toLowerCase()" in legacy_js
