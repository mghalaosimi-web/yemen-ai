"""Readiness-only probe for the private OWASP WebGoat training container."""
from __future__ import annotations

import json
import urllib.error
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def main() -> int:
    url = "http://webgoat:8080/WebGoat"
    opener = urllib.request.build_opener(NoRedirect)
    try:
        response = opener.open(url, timeout=4)
        status = response.status
    except urllib.error.HTTPError as exc:
        status = exc.code
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        print(json.dumps({"target": "lab:webgoat-01", "ready": False, "error": type(exc).__name__}))
        return 1

    ready = 200 <= status < 400
    print(json.dumps({
        "target": "lab:webgoat-01",
        "endpoint": "/WebGoat",
        "http_status": status,
        "ready": ready,
        "note": "Readiness check only; no login, lesson submission, or vulnerability payload was sent.",
    }, sort_keys=True))
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
