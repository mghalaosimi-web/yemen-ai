"""Fixed-scope OWASP Juice Shop reflected search & encoding probe."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "http://juice-shop:3000"
PROBE_MARKER = "yemenai_xss_probe_123"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main() -> int:
    opener = urllib.request.build_opener(NoRedirect)
    deadline = time.monotonic() + 60
    ready = False
    while time.monotonic() < deadline:
        try:
            with opener.open(f"{BASE_URL}/", timeout=2) as resp:
                if 200 <= resp.status < 400:
                    ready = True
                    break
        except urllib.error.HTTPError as exc:
            if 200 <= exc.code < 400:
                ready = True
                break
        except (OSError, urllib.error.URLError):
            pass
        time.sleep(0.5)

    if not ready:
        print(json.dumps({"target": "lab:juice-shop-01", "status": "unavailable"}))
        return 3

    url = f"{BASE_URL}/rest/products/search?q={urllib.parse.quote(PROBE_MARKER)}"
    try:
        with opener.open(url, timeout=6) as resp:
            status_code = resp.status
            body = resp.read(32_768).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        status_code = exc.code
        body = exc.read(32_768).decode("utf-8", "replace")
    except (OSError, urllib.error.URLError):
        print(json.dumps({"target": "lab:juice-shop-01", "status": "request_failed"}))
        return 4

    print(json.dumps({
        "target": "lab:juice-shop-01",
        "scenario": "juice_shop_guided_xss",
        "http_status": status_code,
        "marker_checked": PROBE_MARKER,
        "marker_reflected": PROBE_MARKER in body,
        "remediation": "Always encode untrusted search terms by context and enforce a strict Content-Security-Policy.",
    }, ensure_ascii=False, sort_keys=True))
    return 0 if status_code == 200 else 2


if __name__ == "__main__":
    raise SystemExit(main())
