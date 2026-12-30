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
    assert image_generation.detect_image_generation_intent("أنشئ صورة لصنعاء القديمة وقت الغروب") == "لصنعاء القديمة وقت الغروب"
    assert image_generation.detect_image_generation_intent("ولّد شعار لمتجر قهوة يمنية") == "لمتجر قهوة يمنية"
    assert image_generation.detect_image_generation_intent("صمم لي صورة ليمون") == "ليمون"
    assert image_generation.detect_image_generation_intent("صمم لي صورة لندن وقت الغروب") == "لندن وقت الغروب"
    assert image_generation.detect_image_generation_intent("ارسم لي جبل في سقطرى") == "جبل في سقطرى"
    assert image_generation.detect_image_generation_intent("generate an image of a Yemeni coffee cup") == "a Yemeni coffee cup"
    assert image_generation.detect_image_generation_intent("generate an image forest at sunrise") == "forest at sunrise"
    # Non-image prompts must not trigger generation
    assert image_generation.detect_image_generation_intent("صمم لي موقع ويب بسيط") is None
    assert image_generation.detect_image_generation_intent("اعطيني صورة صنعاء") is None
    assert image_generation.detect_image_generation_intent("ارسم لي جدول مقارنة") is None
    assert image_generation.detect_image_generation_intent("ارسم لي رسم بياني للمبيعات") is None
    assert image_generation.detect_image_generation_intent("create image processing code in Python") is None


def test_daily_quota_enforces_3_per_user_and_refunds_on_failure(monkeypatch, tmp_path: Path):
    _setup_env(monkeypatch, tmp_path)

    class _OkResp:
        headers = {"content-type": "application/json"}

        def raise_for_status(self):
            return None

        def json(self):
            return {"success": True, "result": {"image": base64.b64encode(_TINY_PNG).decode()}}

    monkeypatch.setattr(image_generation.httpx, "post", lambda *a, **kw: _OkResp())

    # Guests cannot consume or bypass the daily AI quota via cookie rotation
    guest_res = image_generation.handle_chat_image_generation("صمم لي صورة قطة", "guest_abcdef0123456789")
    assert guest_res is not None
    assert guest_res["tool"] == "image_generation_auth_required"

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

    # User B has their own separate 3/day quota and failed call refunds the reserved day
    def _fail(*a, **kw):
        raise RuntimeError("boom")

    monkeypatch.setattr(image_generation.httpx, "post", _fail)
    err = image_generation.handle_chat_image_generation("draw me a star", "user_b")
    assert err is not None and err["tool"] == "image_generation_error"
    assert "not charged" in err["answer"]
    assert image_generation.get_quota_status("user_b")["used"] == 0


def test_refund_uses_reserved_day_and_handles_refund_failure(monkeypatch, tmp_path: Path):
    _setup_env(monkeypatch, tmp_path)
    days = iter(["2026-12-29", "2026-12-30", "2026-12-30"])
    monkeypatch.setattr(image_generation, "_today_key", lambda: next(days))

    allowed, _, _, old_day = image_generation._reserve_quota("user_midnight")
    assert allowed and old_day == "2026-12-29"
    allowed2, _, _, new_day = image_generation._reserve_quota("user_midnight")
    assert allowed2 and new_day == "2026-12-30"

    image_generation._refund_quota("user_midnight", old_day)
    # New day count remains 1 (not decremented by old-day refund)
    assert image_generation.get_quota_status("user_midnight")["used"] == 1

    # Refund failure during error path returns image_generation_error without false claim
    monkeypatch.setattr(image_generation, "_today_key", lambda: "2026-12-30")
    monkeypatch.setattr(image_generation.httpx, "post", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("cf down")))
    monkeypatch.setattr(image_generation, "_refund_quota", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("db locked")))
    res = image_generation.handle_chat_image_generation("draw me a mountain", "user_refund_fail")
    assert res is not None and res["tool"] == "image_generation_error"
    assert "not charged" not in res["answer"]


def test_unconfigured_falls_back_to_bounded_wikimedia_photos(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "img_unconf.db")
    database.initialize_database()
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    seen_queries: list[str] = []

    def _fake_search(q: str, limit: int = 2):
        seen_queries.append(q)
        return {
            "query": q,
            "count": 1,
            "images": [{
                "title": "Sanaa",
                "thumb_url": "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/a1/Sanaa.jpg/800px-Sanaa.jpg",
                "source_url": "https://ar.wikipedia.org/wiki/Sanaa",
            }],
        }

    monkeypatch.setattr(media_and_maps, "search_images", _fake_search)
    long_prompt = "أنشئ صورة " + ("صنعاء القديمة " * 20)
    res = image_generation.handle_chat_image_generation(long_prompt, "guest_1")
    assert res is not None
    assert res["tool"] == "image_generation_unconfigured"
    assert "CLOUDFLARE_ACCOUNT_ID" in res["answer"]
    assert "https://thumb.wikimedia.org/" in res["answer"]
    assert seen_queries and len(seen_queries[0]) <= 160


def test_generated_image_serving_requires_auth_and_handles_missing_file(monkeypatch, tmp_path: Path):
    gen_dir = _setup_env(monkeypatch, tmp_path)

    class _BinResp:
        headers = {"content-type": "image/png"}
        content = _TINY_PNG

        def raise_for_status(self):
            return None

    monkeypatch.setattr(image_generation.httpx, "post", lambda *a, **kw: _BinResp())
    gen = image_generation.generate_cloudflare_image("sunset over Sanaa")

    client = TestClient(app)
    # Anonymous request is rejected
    assert client.get(gen["url"]).status_code == 401
    assert client.get("/api/tools/image-gen/status").status_code == 401

    client.cookies.set("yemen_ai_token", create_token("quota_user", "user"))
    img_res = client.get(gen["url"])
    assert img_res.status_code == 200
    assert img_res.headers["content-type"] == "image/png"
    assert img_res.headers["x-content-type-options"] == "nosniff"
    assert img_res.content == _TINY_PNG

    assert client.get("/api/tools/generated/../secrets").status_code in (400, 404)
    assert client.get("/api/tools/generated/not-a-valid-id").status_code == 404

    st = client.get("/api/tools/image-gen/status")
    assert st.status_code == 200
    assert st.json()["limit"] == 3
    assert st.json()["configured"] is True

    # Simulate pruning race between is_file() and read_bytes()
    orig_read = Path.read_bytes
    def _vanish(self: Path):
        if self.parent == gen_dir:
            raise FileNotFoundError(str(self))
        return orig_read(self)
    monkeypatch.setattr(Path, "read_bytes", _vanish)
    assert image_generation.load_generated_image(gen["image_id"]) is None


def test_uploaded_photo_without_ocr_and_iterative_image_editing(monkeypatch, tmp_path: Path):
    _setup_env(monkeypatch, tmp_path)
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(image_generation, "UPLOAD_DIR", upload_dir)
    monkeypatch.setattr("app.api.routes.UPLOAD_DIR", upload_dir)

    posted_calls: list[dict] = []

    class _EditResp:
        headers = {"content-type": "application/json"}

        def raise_for_status(self):
            return None

        def json(self):
            return {"success": True, "result": {"image": base64.b64encode(_TINY_PNG).decode()}}

    def _fake_post(url, **kw):
        posted_calls.append({"url": url, **kw})
        return _EditResp()

    monkeypatch.setattr(image_generation.httpx, "post", _fake_post)

    client = TestClient(app)
    client.cookies.set("yemen_ai_token", create_token("editor_user", "user"))
    up = client.post(
        "/api/chat/documents",
        files={"file": ("photo.png", _TINY_PNG, "image/png")},
    )
    assert up.status_code == 200
    up_json = up.json()
    assert up_json["is_image"] is True
    doc_id = up_json["document_id"]

    # Step 1: Edit uploaded photo directly
    res1 = image_generation.handle_chat_image_generation(
        "عدّل الصورة واجعلني في جبال صنعاء",
        "editor_user",
        session_id="editor_user:chat1",
        document_id=doc_id,
        document_owner="editor_user",
    )
    assert res1 is not None
    assert res1["tool"] == "image_edit"
    assert res1["result"]["used_today"] == 1
    assert "flux-2-klein-4b" in posted_calls[-1]["url"]
    assert "input_image_0" in (posted_calls[-1].get("files") or {})

    # Step 2: Iterative follow-up edit without re-uploading
    res2 = image_generation.handle_chat_image_generation(
        "عدّلها وأضف نجوماً في السماء",
        "editor_user",
        session_id="editor_user:chat1",
    )
    assert res2 is not None
    assert res2["tool"] == "image_edit"
    assert res2["result"]["used_today"] == 2
    assert res2["result"]["image_id"] != res1["result"]["image_id"]


def test_uploaded_document_is_grounded_in_chat_prompt(monkeypatch, tmp_path: Path):
    _setup_env(monkeypatch, tmp_path)
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr("app.api.routes.UPLOAD_DIR", upload_dir)

    client = TestClient(app)
    client.cookies.set("yemen_ai_token", create_token("doc_user", "user"))
    import uuid
    unique_tag = uuid.uuid4().hex[:8]
    up = client.post(
        "/api/chat/documents",
        files={"file": ("lecture1.txt", f"ملزمة الشبكات ({unique_tag}): البروتوكول TCP يضمن موثوقية نقل البيانات عبر الشبكة.".encode("utf-8"), "text/plain")},
    )
    assert up.status_code == 200
    doc_id = up.json()["document_id"]

    seen_prompts: list[str] = []

    class _FakeProvider:
        def generate(self, prompt: str, system: str = "") -> str:
            seen_prompts.append(prompt)
            return "بناءً على الملزمة المرفقة، يضمن بروتوكول TCP موثوقية نقل البيانات [ص 1]."

    from app.services.ai_service import ai_service
    from backend.services.conversation_orchestrator import ConversationOrchestrator

    out = ConversationOrchestrator().process_turn(
        ai_service.intelligence,
        "لخص هذه الملزمة",
        session_id="doc_user:lecture",
        document_id=doc_id,
        document_owner="doc_user",
        user_id="doc_user",
        user_role="user",
        ai_mode="fast",
        provider_client=_FakeProvider(),
    )
    assert out["status"] == "ok"
    assert seen_prompts and "TCP" in seen_prompts[0]
    assert "lecture1.txt" in seen_prompts[0]


