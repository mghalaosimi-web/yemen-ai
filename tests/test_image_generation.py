from __future__ import annotations

import base64
from pathlib import Path

from fastapi.testclient import TestClient

from app.data import database
from app.main import app
from app.services.auth_service import create_token
from backend.services import image_generation, media_and_maps


_TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _setup_env(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "img_gen.db")
    database.initialize_database()
    gen_dir = tmp_path / "generated"
    monkeypatch.setattr(image_generation, "_GENERATED_DIR", gen_dir)
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "0123456789abcdef0123456789abcdef")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "cf-test-token")
    monkeypatch.setenv("IMAGE_GEN_DAILY_LIMIT", "3")
    return gen_dir


def test_detect_image_generation_intent_arabic_and_english():
    assert image_generation.detect_image_generation_intent("صمم لي صورة قطة على القمر") == "قطة على القمر"
    assert image_generation.detect_image_generation_intent("أنشئ صورة لصنعاء القديمة وقت الغروب") == "صنعاء القديمة وقت الغروب"
    assert image_generation.detect_image_generation_intent("ولّد شعار لمتجر قهوة يمنية") == "متجر قهوة يمنية"
    assert image_generation.detect_image_generation_intent("ارسم لي جبل في سقطرى") == "جبل في سقطرى"
    assert image_generation.detect_image_generation_intent("generate an image of a Yemeni coffee cup") == "a Yemeni coffee cup"
    # Non-image prompts must not trigger generation
    assert image_generation.detect_image_generation_intent("صمم لي موقع ويب بسيط") is None
    assert image_generation.detect_image_generation_intent("اعطيني صورة صنعاء") is None
    assert image_generation.detect_image_generation_intent("ارسم لي جدول مقارنة") is None


def test_daily_quota_enforces_3_per_user_and_refunds_on_failure(monkeypatch, tmp_path: Path):
    _setup_env(monkeypatch, tmp_path)

    class _OkResp:
        headers = {"content-type": "application/json"}

        def raise_for_status(self):
            return None

        def json(self):
            return {"success": True, "result": {"image": base64.b64encode(_TINY_PNG).decode()}}

    monkeypatch.setattr(image_generation.httpx, "post", lambda *a, **kw: _OkResp())

    # User A generates 3 images (allowed) and 4th is blocked
    for idx in range(1, 4):
        res = image_generation.handle_chat_image_generation(f"صمم لي صورة رقم {idx}", "user_a")
        assert res is not None
        assert res["tool"] == "image_generation"
        assert res["result"]["used_today"] == idx
        assert res["result"]["remaining_today"] == 3 - idx
        assert res["result"]["url"].startswith("/api/tools/generated/")

    blocked = image_generation.handle_chat_image_generation("صمم لي صورة رابعة", "user_a")
    assert blocked is not None
    assert blocked["tool"] == "image_generation_limit"
    assert "3 من 3" in blocked["answer"]

    # User B has their own separate 3/day quota
    def _fail(*a, **kw):
        raise RuntimeError("boom")

    monkeypatch.setattr(image_generation.httpx, "post", _fail)
    err = image_generation.handle_chat_image_generation("draw me a star", "user_b")
    assert err is not None and err["tool"] == "image_generation_error"
    assert image_generation.get_quota_status("user_b")["used"] == 0


def test_unconfigured_falls_back_to_wikimedia_photos(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "img_unconf.db")
    database.initialize_database()
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    monkeypatch.setattr(
        media_and_maps,
        "search_images",
        lambda q, limit=2: {
            "query": q,
            "count": 1,
            "images": [{
                "title": "Sanaa",
                "thumb_url": "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/a1/Sanaa.jpg/800px-Sanaa.jpg",
                "source_url": "https://ar.wikipedia.org/wiki/Sanaa",
            }],
        },
    )
    res = image_generation.handle_chat_image_generation("أنشئ صورة لصنعاء", "guest_1")
    assert res is not None
    assert res["tool"] == "image_generation_unconfigured"
    assert "CLOUDFLARE_ACCOUNT_ID" in res["answer"]
    assert "https://thumb.wikimedia.org/" in res["answer"]


def test_generated_image_serving_and_status_endpoint(monkeypatch, tmp_path: Path):
    _setup_env(monkeypatch, tmp_path)

    class _BinResp:
        headers = {"content-type": "image/png"}
        content = _TINY_PNG

        def raise_for_status(self):
            return None

    monkeypatch.setattr(image_generation.httpx, "post", lambda *a, **kw: _BinResp())
    gen = image_generation.generate_cloudflare_image("sunset over Sanaa")

    client = TestClient(app)
    img_res = client.get(gen["url"])
    assert img_res.status_code == 200
    assert img_res.headers["content-type"] == "image/png"
    assert img_res.headers["x-content-type-options"] == "nosniff"
    assert img_res.content == _TINY_PNG

    assert client.get("/api/tools/generated/../secrets").status_code in (400, 404)
    assert client.get("/api/tools/generated/not-a-valid-id").status_code == 404

    assert client.get("/api/tools/image-gen/status").status_code == 401
    client.cookies.set("yemen_ai_token", create_token("quota_user", "user"))
    st = client.get("/api/tools/image-gen/status")
    assert st.status_code == 200
    assert st.json()["limit"] == 3
    assert st.json()["configured"] is True
