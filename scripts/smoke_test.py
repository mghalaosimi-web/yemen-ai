"""Authenticated production smoke test. Credentials must be supplied through environment variables."""

import os
import time
from urllib.parse import urlsplit

import httpx

BASE_URL = os.getenv("YEMEN_AI_SMOKE_BASE_URL", "http://127.0.0.1:8765").rstrip("/")
parsed_base_url = urlsplit(BASE_URL)
if parsed_base_url.scheme not in {"http", "https"} or not parsed_base_url.hostname:
    raise RuntimeError("YEMEN_AI_SMOKE_BASE_URL must be an absolute HTTP(S) URL")
if parsed_base_url.username or parsed_base_url.password:
    raise RuntimeError("Do not embed credentials in YEMEN_AI_SMOKE_BASE_URL")

USERNAME = os.getenv("YEMEN_AI_SMOKE_USERNAME")
PASSWORD = os.getenv("YEMEN_AI_SMOKE_PASSWORD")
if not USERNAME or not PASSWORD:
    raise RuntimeError("Set YEMEN_AI_SMOKE_USERNAME and YEMEN_AI_SMOKE_PASSWORD")

client = httpx.Client(base_url=BASE_URL, timeout=20, follow_redirects=False)


def check(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def request(method, path, data=None, headers=None):
    response = client.request(
        method,
        path,
        json=data if isinstance(data, dict) else None,
        content=data if isinstance(data, bytes) else None,
        headers=headers,
    )
    try:
        payload = response.json()
    except ValueError:
        payload = {"detail": response.text[:1000]}
    return response.status_code, payload


print("1. Health")
status, data = request("GET", "/api/health")
check(status == 200 and data.get("status") == "ok", f"Health failed: {status}")

print("2. Login")
status, data = request(
    "POST",
    "/api/auth/login",
    {"username": USERNAME, "password": PASSWORD},
)
check(status == 200 and data.get("access_token"), f"Login failed: {status}")
token = data["access_token"]
headers = {"Authorization": f"Bearer {token}"}

print("3. Protected API")
status, _ = request("GET", "/api/auth/me", headers=headers)
check(status == 200, f"Protected endpoint failed: {status}")

print("4. Public endpoint")
status, _ = request("GET", "/api/status")
check(status == 200, f"Public endpoint failed: {status}")

print("5. Tools catalog")
status, _ = request("GET", "/api/tools/catalog", headers=headers)
check(status == 200, f"Tools catalog failed: {status}")

print("6. Data analysis API")
status, _ = request("GET", "/api/tools/registry", headers=headers)
check(status == 200, f"Tool registry failed: {status}")

print("7. Chat")
status, data = request(
    "POST",
    "/api/chat",
    {
        "message": "ما اسم عاصمة اليمن؟",
        "session_id": f"smoke-{int(time.time())}",
    },
    headers=headers,
)
check(status == 200 and data.get("reply"), f"Chat failed: {status}")

print("8. Login rate limit")
locked = False
for _ in range(20):
    status, _ = request(
        "POST",
        "/api/auth/login",
        {"username": "__invalid_smoke_user__", "password": "__invalid_smoke_password__"},
        headers={"X-Forwarded-For": "198.51.100.44"},
    )
    if status == 429:
        locked = True
        break
check(locked, "Login rate limit did not activate after repeated invalid attempts")

client.close()
print("Smoke test passed.")
