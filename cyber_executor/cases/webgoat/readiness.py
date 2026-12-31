"""Readiness-only probe for the private OWASP WebGoat training container."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def main() -> int:
    url = "http://webgoat:8080/WebGoat"
    opener = urllib.request.build_opener(NoRedirect)
    deadline = time.monotonic() + 120
    last_status = None
    last_error = None
    while time.monotonic() < deadline:
        try:
            response = opener.open(url, timeout=4)
            last_status = response.status
        except urllib.error.HTTPError as exc:
            last_status = exc.code
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = type(exc).__name__
            time.sleep(2)
            continue

        ready = last_status is not None and 200 <= last_status < 400
        if ready:
            print(json.dumps({
                "target": "lab:webgoat-01",
                "endpoint": "/WebGoat",
                "http_status": last_status,
                "ready": True,
                "note": "Readiness check only; no login, lesson submission, or vulnerability payload was sent.",
            }, sort_keys=True))
            return 0
        time.sleep(2)

    print(json.dumps({
        "target": "lab:webgoat-01",
        "endpoint": "/WebGoat",
        "http_status": last_status,
        "ready": False,
        "last_error": last_error,
        "note": "Readiness deadline expired; no lesson or vulnerability request was sent.",
    }, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
