from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
PWA = APP / "static" / "pwa"


def test_pwa_manifest_has_installable_app_metadata_and_local_icons() -> None:
    manifest = json.loads((PWA / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert manifest["name"] == "Yemen AI · M.GH.AL"
    assert manifest["short_name"] == "Yemen AI"
    assert manifest["start_url"] == "/"
    assert manifest["scope"] == "/"
    assert manifest["display"] == "standalone"
    assert manifest["dir"] == "rtl"
    assert manifest["theme_color"] == "#0F2958"
    assert manifest["background_color"] == "#0B1220"
    assert {icon["sizes"] for icon in manifest["icons"]} >= {"192x192", "512x512"}
    for icon in manifest["icons"]:
        assert (ROOT / "app" / "static" / icon["src"].removeprefix("/static/")).is_file()


def test_pwa_raster_icons_have_the_required_dimensions() -> None:
    for size in (192, 512):
        data = (PWA / "icons" / f"yemen-ai-{size}.png").read_bytes()
        assert data[:8].hex() == "89504e470d0a1a0a"
        assert int.from_bytes(data[16:20], "big") == size
        assert int.from_bytes(data[20:24], "big") == size


def test_pwa_icons_reuse_the_existing_yemen_ai_favicon_artwork() -> None:
    original = (APP / "static" / "favicon.svg").read_text(encoding="utf-8")
    assert 'stop-color="#0F2958"' in original
    assert 'fill="#F59E0B"' in original
    assert "YEMEN" in original
    for size in ("192", "512"):
        icon = (PWA / "icons" / f"yemen-ai-{size}.svg").read_text(encoding="utf-8")
        assert 'stop-color="#0F2958"' in icon
        assert 'fill="#F59E0B"' in icon
        assert 'viewBox="0 0 240 240"' in icon


def test_service_worker_never_caches_api_auth_or_non_get_requests() -> None:
    worker = (PWA / "sw.js").read_text(encoding="utf-8")
    assert "if (request.method !== 'GET') return;" in worker
    assert "url.pathname.startsWith('/api/')" in worker
    assert "url.pathname.startsWith('/auth/')" in worker
    assert "url.pathname === '/login'" in worker
    assert "url.pathname.startsWith('/static/')" in worker
    assert "STATIC_EXTENSIONS.test(url.pathname)" in worker
    assert "request.mode === 'navigate'" in worker
    assert "credentials: 'omit'" in worker
    assert "cache: 'no-store'" in worker
    assert "const ENTRY_SHELL_PATH = '/';" in worker
    assert "const ASSISTANT_SHELL_PATH = '/assistant';" in worker
    assert "await cache.put(ENTRY_SHELL_PATH, response)" in worker
    assert "await cache.put(url.pathname, response.clone())" in worker
    assert "await cache.match(url.pathname)" in worker
    assert "Cache-Control': 'no-store'" in worker


def test_service_worker_does_not_queue_or_replay_chat_requests_offline() -> None:
    worker = (PWA / "sw.js").read_text(encoding="utf-8")
    assert "request.clone()" not in worker
    assert "fetch(request)" in worker
    assert "background sync" not in worker.lower()
    assert "self.addEventListener('sync'" not in worker
    assert "registration.sync" not in worker


def test_fastapi_exposes_root_scoped_manifest_and_service_worker() -> None:
    main_source = (APP / "main.py").read_text(encoding="utf-8")
    assert "@app.get('/manifest.webmanifest')" in main_source
    assert "@app.get('/sw.js')" in main_source
    assert "'Service-Worker-Allowed': '/'" in main_source
    assert "'Cache-Control': 'no-cache'" in main_source


def test_assistant_shell_links_manifest_and_registers_service_worker() -> None:
    main_source = (APP / "main.py").read_text(encoding="utf-8")
    assert 'rel="manifest" href="/manifest.webmanifest"' in main_source
    assert 'rel="apple-touch-icon" href="/static/pwa/icons/yemen-ai-192.png"' in main_source
    assert 'sizes="192x192" href="/static/pwa/icons/yemen-ai-192.png"' in main_source
    assert 'navigator.serviceWorker.register("/sw.js", { scope: "/" })' in main_source
    assert 'window.isSecureContext' in main_source
    assert "headers={'Cache-Control': 'no-store'}" in main_source


def test_web_app_update_button_and_sw_message_handlers() -> None:
    worker = (PWA / "sw.js").read_text(encoding="utf-8")
    assert "self.addEventListener('message'" in worker
    assert "'SKIP_WAITING'" in worker
    assert "'CLEAR_PWA_CACHES'" in worker

    template = (ROOT / "reference" / "yemen-ai.html").read_text(encoding="utf-8")
    assert 'id="yemenAppUpdateBtn"' in template
    assert "app-update-btn" in template

    adapter = (APP / "static" / "js" / "yemen-ai-production-integration.js").read_text(encoding="utf-8")
    assert "installYemenAppUpdater" in adapter
    assert "/api/health?_=" in adapter
    assert "popover" in adapter
    assert "controllerchange" in adapter
    assert "updatefound" in adapter

