"""Read-only OWASP Juice Shop REST security headers & challenge catalog audit."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

BASE_URL = "http://juice-shop:3000"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main() -> int:
    opener = urllib.request.build_opener(NoRedirect)
    deadline = time.monotonic() + 60
    ready = False
    headers_map: dict[str, str] = {}
    while time.monotonic() < deadline:
        try:
            with opener.open(f"{BASE_URL}/", timeout=2) as resp:
                if 200 <= resp.status < 400:
                    headers_map = {k.lower(): v for k, v in resp.headers.items()}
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

    challenges_count = 0
    try:
        with opener.open(f"{BASE_URL}/api/Challenges", timeout=5) as resp:
            data = json.loads(resp.read(65_536).decode("utf-8", "replace"))
            if isinstance(data, dict) and isinstance(data.get("data"), list):
                challenges_count = len(data["data"])
    except Exception:
        pass

    expected_headers = ("content-security-policy", "x-content-type-options", "x-frame-options", "strict-transport-security")
    present = [h for h in expected_headers if h in headers_map]
    missing = [h for h in expected_headers if h not in headers_map]

    print(json.dumps({
        "target": "lab:juice-shop-01",
        "scenario": "juice_shop_rest_security_audit",
        "challenges_discovered": challenges_count,
        "present_security_headers": present,
        "missing_security_headers": missing,
        "read_only": True,
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
