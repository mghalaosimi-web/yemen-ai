"""Portal role authorization and WCAG 2.2 AA browser checks.

The role matrix uses signed test tokens in an isolated test server. It does not
rely on demo accounts or on UI-only hiding of navigation links.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

os.environ["YEMEN_AI_SECRET_KEY"] = "e2e-verification-secret-key-at-least-32-characters"
os.environ["YEMEN_AI_ENV"] = "development"
playwright = pytest.importorskip("playwright.sync_api")
from app.services.auth_service import create_token  # noqa: E402

PORTAL_ACCESS = {
    "admin": {
        "/training", "/developer", "/user", "/dashboard", "/student",
        "/knowledge", "/administration", "/operations",
    },
    "developer": {
        "/training", "/developer", "/user", "/dashboard", "/student",
        "/knowledge", "/operations",
    },
    "trainer": {"/training", "/user", "/student", "/knowledge"},
    "user": {"/user", "/student"},
}
PROTECTED_PORTALS = sorted(set().union(*PORTAL_ACCESS.values()))


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_health(base_url: str, proc: subprocess.Popen[str], timeout: float = 45.0) -> None:
    deadline = time.monotonic() + timeout
    last_error = "health endpoint did not return HTTP 200"
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            output = proc.communicate(timeout=2)[0] or ""
            raise RuntimeError(
                "Yemen AI test server exited before becoming healthy "
                f"(exit={proc.returncode}). Startup output:\n{output[-12000:]}"
            )
        try:
            with urllib.request.urlopen(f"{base_url}/api/health", timeout=2) as response:
                if response.status == 200:
                    return
                last_error = f"health endpoint returned HTTP {response.status}"
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            time.sleep(0.3)

    proc.terminate()
    try:
        output = proc.communicate(timeout=8)[0] or ""
    except subprocess.TimeoutExpired:
        proc.kill()
        output = proc.communicate(timeout=5)[0] or ""
    raise RuntimeError(
        "Yemen AI test server did not become healthy "
        f"({last_error}; exit={proc.returncode}). Startup output:\n{output[-12000:]}"
    )


@pytest.fixture(scope="module")
def live_server(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("yemen_ai_portals")
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env.update({
        "YEMEN_AI_ENV": "development",
        "YEMEN_AI_DATA_DIR": str(data_dir),
        "YEMEN_AI_SECRET_KEY": "e2e-verification-secret-key-at-least-32-characters",
        "AI_PROVIDER": "echo",
        "YEMEN_AI_AUTO_TRAIN": "false",
    })
    # Seed synthetic identities in the same disposable SQLite database used by
    # the server. Live JWT validation now requires every token subject to exist.
    subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from app.data import database; "
                "database.initialize_database(); "
                "[database.create_user(f'e2e_{role}', 'test-only-unusable-password-hash', role) "
                "for role in ('admin', 'developer', 'trainer', 'user') "
                "if database.get_user(f'e2e_{role}') is None]"
            ),
        ],
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        _wait_health(base_url, proc)
        yield base_url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)


def _authenticated_page(browser, base_url: str, role: str):
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    token = create_token(f"e2e_{role}", role)
    context.add_cookies([{
        "name": "yemen_ai_token",
        "value": token,
        "url": base_url,
        "httpOnly": True,
        "sameSite": "Lax",
    }])
    return context, context.new_page()


@pytest.mark.parametrize("role", ["admin", "developer", "trainer", "user"])
def test_each_role_can_access_only_authorized_portals(live_server, role):
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        context, page = _authenticated_page(browser, live_server, role)
        try:
            allowed = PORTAL_ACCESS[role]
            for path in PROTECTED_PORTALS:
                response = page.request.get(
                    f"{live_server}{path}",
                    max_redirects=0,
                )
                if path in allowed:
                    assert response.status == 200, f"{role} should access {path}"
                else:
                    assert response.status == 303, f"{role} must be redirected away from {path}"
                    assert response.headers.get("location", "").startswith("/?denied=1")
        finally:
            context.close()
            browser.close()


def test_portal_api_role_boundaries(live_server):
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            for role in PORTAL_ACCESS:
                context, page = _authenticated_page(browser, live_server, role)
                try:
                    dashboard = page.request.get(f"{live_server}/api/dashboard")
                    knowledge = page.request.get(f"{live_server}/api/knowledge")
                    assert dashboard.status == (200 if role in {"admin", "developer"} else 403)
                    assert knowledge.status == (200 if role in {"admin", "developer", "trainer"} else 403)
                finally:
                    context.close()
        finally:
            browser.close()


@pytest.mark.parametrize("width", [320, 360, 390, 430, 768, 1024, 1280, 1440])
def test_public_and_login_responsive_without_horizontal_overflow(live_server, width):
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 800})
        for path in ["/", "/login"]:
            page.goto(f"{live_server}{path}", wait_until="domcontentloaded")
            overflow = page.evaluate(
                "document.documentElement.scrollWidth - document.documentElement.clientWidth"
            )
            assert overflow <= 2, f"{path} overflows by {overflow}px at {width}px"
        browser.close()



def test_keyboard_focus_and_text_spacing_reflow(live_server):
    """Exercise keyboard focus and WCAG text-spacing/reflow conditions."""
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        try:
            for path in ["/", "/login"]:
                page.goto(f"{live_server}{path}", wait_until="domcontentloaded")

                # Keyboard navigation must move focus to a visible, real control.
                focused_controls = 0
                for _ in range(12):
                    page.keyboard.press("Tab")
                    state = page.evaluate("""() => {
                        const el = document.activeElement;
                        if (!el || el === document.body || el === document.documentElement) {
                            return { end: true };
                        }
                        const rect = el.getBoundingClientRect();
                        const style = getComputedStyle(el);
                        return {
                            end: false,
                            visible: rect.width > 0 && rect.height > 0 &&
                                     style.visibility !== "hidden" && style.display !== "none" &&
                                     Number(style.opacity) > 0,
                            focusVisible: el.matches(":focus-visible"),
                            tag: el.tagName,
                            id: el.id,
                            className: String(el.className),
                            html: el.outerHTML.slice(0, 500),
                            visibility: style.visibility,
                            display: style.display,
                            opacity: style.opacity,
                            rect: { x: rect.x, y: rect.y, width: rect.width, height: rect.height }
                        };
                    }""")
                    if state["end"]:
                        break
                    assert state["visible"], f"{path}: keyboard focus landed on a non-visible element: {state}"
                    assert state["focusVisible"], f"{path}: keyboard focus is not exposed as focus-visible: {state}"
                    focused_controls += 1
                assert focused_controls >= 3, f"{path}: only {focused_controls} keyboard-focusable controls found"

                # WCAG 1.4.12 text-spacing stress values, followed by 200%/400%
                # equivalent viewport widths from a 1280 CSS-pixel baseline.
                page.add_style_tag(content="""
                    * {
                        line-height: 1.5 !important;
                        letter-spacing: 0.12em !important;
                        word-spacing: 0.16em !important;
                    }
                    p { margin-block-end: 2em !important; }
                """)
                for width in [640, 320]:
                    page.set_viewport_size({"width": width, "height": 900})
                    overflow = page.evaluate(
                        "document.documentElement.scrollWidth - document.documentElement.clientWidth"
                    )
                    assert overflow <= 2, (
                        f"{path} overflows by {overflow}px at {width}px "
                        "with WCAG text-spacing overrides"
                    )
        finally:
            browser.close()



def test_authenticated_portals_keyboard_rtl_ltr_and_reflow(live_server):
    """Check keyboard access, language direction and text reflow in role portals."""
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        context, page = _authenticated_page(browser, live_server, "admin")
        try:
            for path in ["/student", "/training", "/administration", "/developer"]:
                page.goto(f"{live_server}{path}", wait_until="domcontentloaded")
                focused = 0
                for _ in range(20):
                    page.keyboard.press("Tab")
                    state = page.evaluate("""() => {
                        const el = document.activeElement;
                        if (!el || el === document.body || el === document.documentElement) {
                            return { end: true };
                        }
                        const rect = el.getBoundingClientRect();
                        const style = getComputedStyle(el);
                        return {
                            end: false,
                            visible: rect.width > 0 && rect.height > 0 &&
                                     style.visibility !== "hidden" && style.display !== "none" &&
                                     Number(style.opacity) > 0,
                            focusVisible: el.matches(":focus-visible"),
                            tag: el.tagName, id: el.id, className: String(el.className)
                        };
                    }""")
                    if state["end"]:
                        break
                    assert state["visible"], f"{path}: hidden keyboard target: {state}"
                    assert state["focusVisible"], f"{path}: focus indicator state missing: {state}"
                    focused += 1
                assert focused >= 3, f"{path}: only {focused} keyboard targets"
                # Clear the final focus ring so its outline is not miscounted as reflow overflow.
                page.evaluate("document.activeElement && document.activeElement.blur()")

                page.add_style_tag(content="""
                    * {
                        line-height: 1.5 !important;
                        letter-spacing: 0.12em !important;
                        word-spacing: 0.16em !important;
                    }
                    p { margin-block-end: 2em !important; }
                """)
                for width in [640, 320]:
                    page.set_viewport_size({"width": width, "height": 900})
                    overflow = page.evaluate(
                        "document.documentElement.scrollWidth - document.documentElement.clientWidth"
                    )
                    offenders = page.evaluate("""() => [...document.querySelectorAll('body *')]
                        .map(el => {
                            const r = el.getBoundingClientRect();
                            const s = getComputedStyle(el);
                            return {tag: el.tagName, id: el.id, className: String(el.className),
                                right: Math.round(r.right), width: Math.round(r.width),
                                scrollWidth: el.scrollWidth, clientWidth: el.clientWidth,
                                scrollExcess: el.scrollWidth - el.clientWidth,
                                position: s.position, whiteSpace: s.whiteSpace,
                                text: (el.innerText || '').slice(0, 80)};
                        })
                        .filter(x => x.right > innerWidth + 1 || x.scrollExcess > 100)
                        .sort((a, b) => Math.max(b.right - innerWidth, b.scrollExcess) -
                                        Math.max(a.right - innerWidth, a.scrollExcess))
                        .slice(0, 15).concat([{tag: 'DOCUMENT', right: document.documentElement.scrollWidth, width: innerWidth, bodyWidth: document.body.scrollWidth}])""")
                    assert overflow <= 2, (
                        f"{path} overflows by {overflow}px at {width}px with text-spacing overrides; "
                        f"offending elements: {offenders}"
                    )

            # Verify the first-entry sign-in portal switches language and direction directly.
            # This part must run anonymously; authenticated /login requests route by role.
            context.clear_cookies()
            page.evaluate("localStorage.clear()")
            page.set_viewport_size({"width": 1280, "height": 900})
            page.goto(f"{live_server}/login", wait_until="networkidle")
            assert page.locator("#loginForm").is_visible()
            assert page.locator("#registerForm").is_hidden()
            initial = page.evaluate("({lang: document.documentElement.lang, dir: document.documentElement.dir})")
            assert initial == {"lang": "ar", "dir": "rtl"}, f"Arabic entry direction mismatch: {initial}"
            page.locator("#langToggle").click()
            english = page.evaluate("({lang: document.documentElement.lang, dir: document.documentElement.dir})")
            assert english == {"lang": "en", "dir": "ltr"}, f"English direction mismatch: {english}"
            page.locator("#langToggle").click()
            arabic = page.evaluate("({lang: document.documentElement.lang, dir: document.documentElement.dir})")
            assert arabic == {"lang": "ar", "dir": "rtl"}, f"Arabic direction mismatch: {arabic}"
        finally:
            context.close()
            browser.close()


def test_wcag_22_aa_automated_axe_scan(live_server):
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        context, page = _authenticated_page(browser, live_server, "admin")
        try:
            for path in ["/student", "/training", "/administration", "/developer"]:
                page.goto(f"{live_server}{path}", wait_until="domcontentloaded")
                page.add_script_tag(
                    url="https://cdnjs.cloudflare.com/ajax/libs/axe-core/4.10.3/axe.min.js"
                )
                results = page.evaluate("""async () => {
                    return await axe.run(document, {
                        runOnly: {
                            type: 'tag',
                            values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa',
                                     'wcag22aa', 'best-practice']
                        }
                    });
                }""")
                violations = [
                    {
                        "id": item["id"],
                        "impact": item["impact"],
                        "help": item["help"],
                        "nodes": [
                            {
                                "target": node.get("target"),
                                "html": node.get("html"),
                                "failureSummary": node.get("failureSummary"),
                            }
                            for node in item["nodes"]
                        ],
                    }
                    for item in results["violations"]
                ]
                assert not violations, f"Accessibility violations on {path}: {violations}"
        finally:
            context.close()
            browser.close()


def test_admin_providers_agent_panel_playwright(live_server):
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        context, page = _authenticated_page(browser, live_server, "admin")
        console_errors = []
        page_errors = []
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        try:
            page.set_viewport_size({"width": 320, "height": 800})
            page.goto(f"{live_server}/administration", wait_until="networkidle")
            panel = page.locator("#yaiProvidersAgentPanel")
            panel.wait_for(state="visible", timeout=10000)

            assert page.locator("#yaiCapabilityRegistryList").is_visible()
            assert page.locator("#yaiCapabilitiesList").is_visible()
            assert page.locator("#yaiCheckpointsList").is_visible()
            assert page.locator("#yaiApprovalsList").is_visible()
            assert "غير متاح حالياً" in page.locator("#yaiCapabilityRegistryList").inner_text()

            overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
            assert not overflow, "Horizontal overflow detected at 320px on /administration"
            assert not page_errors, f"Page errors: {page_errors}"
            assert not console_errors, f"Console errors: {console_errors}"
        finally:
            context.close()
            browser.close()

