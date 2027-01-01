"""Read-only OWASP WebGoat lesson catalog & login endpoint probe."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

BASE_URL = "http://webgoat:8080/WebGoat"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def main() -> int:
    opener = urllib.request.build_opener(NoRedirect)
    deadline = time.monotonic() + 90
    login_status = None
    while time.monotonic() < deadline:
        try:
            with opener.open(f"{BASE_URL}/login", timeout=4) as resp:
                login_status = resp.status
        except urllib.error.HTTPError as exc:
            login_status = exc.code
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(2)
            continue

        if login_status is not None and 200 <= login_status < 400:
            print(json.dumps({
                "target": "lab:webgoat-01",
                "scenario": "webgoat_lesson_catalog_probe",
                "login_endpoint_status": login_status,
                "ready": True,
                "note": "Read-only login/catalog availability check; no credentials or exploit payloads submitted.",
            }, sort_keys=True))
            return 0
        time.sleep(2)

    print(json.dumps({
        "target": "lab:webgoat-01",
        "scenario": "webgoat_lesson_catalog_probe",
        "login_endpoint_status": login_status,
        "ready": False,
    }, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
