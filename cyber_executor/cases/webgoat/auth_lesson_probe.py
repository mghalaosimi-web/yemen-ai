"""Read-only OWASP WebGoat actuator health and lesson menu availability probe."""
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
    health_status = None
    menu_status = None

    while time.monotonic() < deadline:
        try:
            with opener.open(f"{BASE_URL}/actuator/health", timeout=4) as resp:
                health_status = resp.status
        except urllib.error.HTTPError as exc:
            health_status = exc.code
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(2)
            continue

        if health_status is not None and 200 <= health_status < 400:
            try:
                with opener.open(f"{BASE_URL}/service/lessonmenu.mvc", timeout=4) as resp:
                    menu_status = resp.status
            except urllib.error.HTTPError as exc:
                menu_status = exc.code
            except (urllib.error.URLError, TimeoutError, OSError):
                menu_status = None

            print(json.dumps({
                "target": "lab:webgoat-01",
                "scenario": "webgoat_auth_lesson_probe",
                "health_status": health_status,
                "lesson_menu_status": menu_status,
                "ready": True,
                "note": "Read-only actuator health and lesson menu check; no credentials or exploit payloads submitted.",
            }, sort_keys=True))
            return 0
        time.sleep(2)

    print(json.dumps({
        "target": "lab:webgoat-01",
        "scenario": "webgoat_auth_lesson_probe",
        "health_status": health_status,
        "ready": False,
    }, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
