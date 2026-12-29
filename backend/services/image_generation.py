"""Free AI image generation via Cloudflare Workers AI with a strict per-user daily quota.

Uses @cf/black-forest-labs/flux-1-schnell (included in Cloudflare Workers AI's free daily
Neuron allowance) and persists daily usage counts in SQLite (default: 3 images/user/day,
resetting at midnight Asia/Aden UTC+3). Never stores generated images in conversation text;
instead saves bounded files under DATA_DIR/generated_images and serves them from
GET /api/tools/generated/{image_id}.
"""
from __future__ import annotations

import base64
import logging
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx

from app.core.config import DATA_DIR
from app.data.database import connect

logger = logging.getLogger(__name__)

_DEFAULT_MODEL = "@cf/black-forest-labs/flux-1-schnell"
_YEMEN_TZ = timezone(timedelta(hours=3))
_GENERATED_DIR = Path(DATA_DIR) / "generated_images"
_MAX_IMAGE_BYTES = 6 * 1024 * 1024
_MAX_STORED_FILES = 100
_SAFE_ACCOUNT_RE = re.compile(r"^[A-Za-z0-9_-]{8,80}$")
_SAFE_ID_RE = re.compile(r"^[a-f0-9]{32}$")
_TIMEOUT_SEC = 45.0

_GEN_INTENT_AR = re.compile(
    r"^(?:(?:ممكن|لو\s+سمحت|من\s+فضلك|ابغا|ابغي|ابغى|اشتي|ابي|بدي|اريد|ارغب|هات|اعطيني|اعطني)\s+)?"
    r"(?:(?:صمم|انشئ|انشي|ولد|ولّد|ارسم|اخلق|اعمل|سوي|اصنع|كون|كوّن|انتج)\s+(?:لي\s+)?)"
    r"(?:صوره|صورة|صور|تصميم|شعار|لوجو|رسمه|رسمة|رسم|لوحه|لوحة|بوستر|خلفية|خلفيه|أيقونة|ايقونة|انفوجرافيك)"
    r"(?:\s+(?:(?:لـ|بـ)\s*|(?:عن|يظهر|تظهر|يمثل|تمثل|تصف)\s+|ل(?=ال))?\s*(.*))?$",
    re.IGNORECASE | re.DOTALL,
)
_DRAW_VERB_AR = re.compile(
    r"^(?:(?:ممكن|لو\s+سمحت|من\s+فضلك)\s+)?ارسم(?:\s+لي)?\s+(.+)$",
    re.IGNORECASE | re.DOTALL,
)
_GEN_INTENT_EN = re.compile(
    r"^(?:please\s+)?(?:generate|create|design|make|render|produce|paint|draw)\s+(?:me\s+)?(?:an?\s+)?"
    r"(?:ai\s+)?(?:image|picture|photo|illustration|artwork|poster|logo|wallpaper|drawing|sketch)\s+"
    r"(?:(?:of|for|about|showing)\s+)?(.+)$",
    re.IGNORECASE | re.DOTALL,
)
_NON_IMAGE_INTENT_RE = re.compile(
    r"(?:جدول|مخطط|خريطة\s+موقع|رسم\s+بياني|بياني|كود|برمج|سكربت|بايثون|جافاسكربت|"
    r"\b(?:table|chart|graph|diagram|flowchart|code|coding|script|python|javascript|typescript|html|css|sql)\b)",
    re.IGNORECASE,
)


def _daily_limit() -> int:
    try:
        val = int(os.getenv("IMAGE_GEN_DAILY_LIMIT", "3"))
    except ValueError:
        val = 3
    return max(1, min(10, val))


def _model_name() -> str:
    raw = os.getenv("CLOUDFLARE_IMAGE_MODEL", _DEFAULT_MODEL).strip()
    if raw and re.fullmatch(r"@[A-Za-z0-9_./-]+", raw):
        return raw
    return _DEFAULT_MODEL


def is_configured() -> bool:
    acct = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    return bool(_SAFE_ACCOUNT_RE.fullmatch(acct) and token)


def _today_key() -> str:
    return datetime.now(_YEMEN_TZ).strftime("%Y-%m-%d")


def _normalize_user_key(raw: str | None) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_@.:-]", "", str(raw or "").strip().lower())
    return (cleaned or "default")[:128]


def _ensure_quota_table() -> None:
    with connect() as c:
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS image_gen_usage(
                user_key TEXT NOT NULL,
                day TEXT NOT NULL,
                count INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (user_key, day)
            )
            """
        )


def get_quota_status(user_key: str) -> dict[str, Any]:
    _ensure_quota_table()
    key = _normalize_user_key(user_key)
    day = _today_key()
    limit = _daily_limit()
    with connect() as c:
        row = c.execute(
            "SELECT count FROM image_gen_usage WHERE user_key=? AND day=?",
            (key, day),
        ).fetchone()
    used = int(row["count"]) if row else 0
    return {
        "configured": is_configured(),
        "limit": limit,
        "used": used,
        "remaining": max(0, limit - used),
        "day": day,
        "provider": "cloudflare_workers_ai",
        "model": _model_name(),
    }


def _reserve_quota(user_key: str) -> tuple[bool, int, int, str]:
    """Atomically reserve one daily generation slot. Returns (allowed, used_after, limit, day)."""
    _ensure_quota_table()
    key = _normalize_user_key(user_key)
    day = _today_key()
    limit = _daily_limit()
    with connect() as c:
        c.execute("DELETE FROM image_gen_usage WHERE day < ?", ((datetime.now(_YEMEN_TZ) - timedelta(days=7)).strftime("%Y-%m-%d"),))
        row = c.execute(
            "SELECT count FROM image_gen_usage WHERE user_key=? AND day=?",
            (key, day),
        ).fetchone()
        used = int(row["count"]) if row else 0
        if used >= limit:
            return False, used, limit, day
        new_used = used + 1
        c.execute(
            "INSERT INTO image_gen_usage(user_key, day, count) VALUES (?, ?, ?) "
            "ON CONFLICT(user_key, day) DO UPDATE SET count=excluded.count",
            (key, day, new_used),
        )
        return True, new_used, limit, day


def _refund_quota(user_key: str, day: str) -> None:
    _ensure_quota_table()
    key = _normalize_user_key(user_key)
    with connect() as c:
        c.execute(
            "UPDATE image_gen_usage SET count=MAX(0, count - 1) WHERE user_key=? AND day=?",
            (key, day),
        )


def _safe_refund_quota(user_key: str, day: str, retries: int = 2) -> bool:
    for attempt in range(retries + 1):
        try:
            _refund_quota(user_key, day)
            return True
        except Exception as exc:
            logger.warning("Image quota refund attempt %d failed (%s)", attempt + 1, type(exc).__name__)
    return False


def _is_verified_user_key(user_key: str | None) -> bool:
    cleaned = str(user_key or "").strip().lower()
    return bool(cleaned and cleaned != "default" and not cleaned.startswith(("guest_", "guest:")))


def _bound_search_query(prompt: str, max_len: int = 160) -> str:
    compact = re.sub(r"\s+", " ", str(prompt or "")).strip()
    if len(compact) <= max_len:
        return compact
    trimmed = compact[:max_len].rsplit(" ", 1)[0].strip()
    return trimmed if trimmed else compact[:max_len]


def detect_image_generation_intent(message: str) -> str | None:
    """Return the extracted prompt if the user explicitly asked to generate/design/draw an image."""
    orig = str(message or "").strip()
    if not orig or len(orig) > 600 or "```" in orig:
        return None
    cleaned = re.sub(r"[؟?!.,،]+$", "", orig).strip()
    norm = re.sub(r"[أإآ]", "ا", cleaned)
    if _NON_IMAGE_INTENT_RE.search(norm):
        return None

    m = _GEN_INTENT_AR.match(norm)
    if m:
        prompt = (m.group(1) or "").strip()
        if prompt:
            return prompt[:400]
        return None

    m_draw = _DRAW_VERB_AR.match(norm)
    if m_draw:
        prompt = (m_draw.group(1) or "").strip()
        if prompt:
            return prompt[:400]

    m_en = _GEN_INTENT_EN.match(cleaned)
    if m_en:
        prompt = (m_en.group(1) or "").strip()
        if prompt:
            return prompt[:400]

    m_draw_en = re.match(r"^(?:please\s+)?(?:draw|sketch|paint)\s+(?:me\s+)?(.+)$", cleaned, re.IGNORECASE | re.DOTALL)
    if m_draw_en:
        prompt = (m_draw_en.group(1) or "").strip()
        if prompt:
            return prompt[:400]

    return None


def _sniff_image_format(data: bytes) -> tuple[str, str] | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg", "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", "image/webp"
    return None


def _prune_generated_dir() -> None:
    try:
        files = [p for p in _GENERATED_DIR.iterdir() if p.is_file()]
        if len(files) <= _MAX_STORED_FILES:
            return
        files.sort(key=lambda p: p.stat().st_mtime)
        for old in files[: len(files) - _MAX_STORED_FILES]:
            old.unlink(missing_ok=True)
    except OSError:
        pass


def _save_generated_image(image_bytes: bytes, ext: str) -> str:
    _GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    image_id = uuid.uuid4().hex
    target = _GENERATED_DIR / f"{image_id}.{ext}"
    target.write_bytes(image_bytes)
    _prune_generated_dir()
    return image_id


def load_generated_image(image_id: str) -> tuple[bytes, str] | None:
    """Safely load a previously generated image by 32-char hex UUID."""
    if not _SAFE_ID_RE.fullmatch(str(image_id or "")):
        return None
    for ext, mime in (("png", "image/png"), ("jpg", "image/jpeg"), ("webp", "image/webp")):
        candidate = _GENERATED_DIR / f"{image_id}.{ext}"
        try:
            if candidate.is_file():
                return candidate.read_bytes(), mime
        except FileNotFoundError:
            continue
    return None


def _translate_prompt_if_needed(prompt: str, provider_client: Any = None) -> str:
    if not provider_client or not re.search(r"[\u0600-\u06ff]", prompt):
        return prompt
    try:
        translated = provider_client.generate(
            f"Translate this image description into a concise English image-generation prompt only (no quotes, no explanation):\n{prompt}",
            system="You are a concise translator that outputs only an English visual prompt.",
        )
        text = str(translated or "").strip().strip('"\'')
        if text and len(text) <= 450 and not re.search(r"[\u0600-\u06ff]", text):
            return text
    except Exception:
        pass
    return prompt


def generate_cloudflare_image(prompt: str, provider_client: Any = None) -> dict[str, Any]:
    """Call Cloudflare Workers AI REST API to generate an image and store it locally."""
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    api_token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    if not _SAFE_ACCOUNT_RE.fullmatch(account_id) or not api_token:
        raise RuntimeError("Cloudflare Workers AI is not configured")

    model = _model_name()
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"
    cf_prompt = _translate_prompt_if_needed(prompt, provider_client=provider_client)

    resp = httpx.post(
        url,
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
        },
        json={"prompt": cf_prompt, "steps": 4},
        timeout=_TIMEOUT_SEC,
    )
    resp.raise_for_status()

    content_type = (resp.headers.get("content-type") or "").lower()
    raw_bytes: bytes
    if content_type.startswith("image/"):
        raw_bytes = resp.content
    else:
        payload = resp.json()
        b64_img = ((payload.get("result") or {}).get("image") or "") if isinstance(payload, dict) else ""
        if not b64_img:
            raise ValueError("No image data returned by Cloudflare Workers AI")
        raw_bytes = base64.b64decode(b64_img)

    if not raw_bytes or len(raw_bytes) > _MAX_IMAGE_BYTES:
        raise ValueError("Generated image size is invalid")
    fmt = _sniff_image_format(raw_bytes)
    if not fmt:
        raise ValueError("Unsupported generated image format")
    ext, mime = fmt
    image_id = _save_generated_image(raw_bytes, ext)
    return {
        "image_id": image_id,
        "url": f"/api/tools/generated/{image_id}",
        "mime": mime,
        "size_bytes": len(raw_bytes),
        "model": model,
        "prompt_used": cf_prompt,
    }


def _wikimedia_fallback_lines(prompt: str, is_arabic: bool) -> list[str]:
    from backend.services.media_and_maps import search_images

    query = _bound_search_query(prompt, max_len=160)
    if not query:
        return []
    try:
        search_res = search_images(query, limit=2)
        imgs = search_res.get("images") or []
    except Exception:
        imgs = []
    if not imgs:
        return []
    lines = [
        f"\nفي الوقت الحالي، هذه صور حقيقية مجانية قريبة من **{query}**:"
        if is_arabic
        else f"\nMeanwhile, here are free real photos related to **{query}**:"
    ]
    for img in imgs:
        lines.append(f"\n![{img['title']}]({img['thumb_url']})")
        lines.append(f"- [{img['title']}]({img['source_url']})")
    return lines


def handle_chat_image_generation(message: str, user_key: str, provider_client: Any = None) -> dict[str, Any] | None:
    """Handle image creation/design/draw prompts in chat with a 3-image/user/day limit."""
    prompt = detect_image_generation_intent(message)
    if not prompt:
        return None
    is_arabic = bool(re.search(r"[\u0600-\u06ff]", str(message or "")))

    if not is_configured():
        lines = [
            "توليد الصور بالذكاء الاصطناعي (**3 صور مجاناً لكل مستخدم يومياً**) جاهز في النظام، "
            "لكنه بانتظار إضافة متغيرَي **Cloudflare Workers AI** المجانيين (`CLOUDFLARE_ACCOUNT_ID` و`CLOUDFLARE_API_TOKEN`) في إعدادات Render."
            if is_arabic
            else "Free AI image generation (**3 images/user/day**) is ready in the codebase, "
            "waiting for `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` in Render environment settings."
        ]
        lines.extend(_wikimedia_fallback_lines(prompt, is_arabic))
        answer = "\n".join(lines)
        return {"tool": "image_generation_unconfigured", "answer": answer, "evidence_text": answer}

    if not _is_verified_user_key(user_key):
        lines = [
            "لتوليد صور بالذكاء الاصطناعي (**3 صور مجاناً يومياً لكل حساب**)، سجّل الدخول بحسابك أو عبر جوجل أولاً "
            "لحماية الحصة اليومية المجانية. يمكنك كزائر طلب صور حقيقية مجانية مثل: *اعطيني صورة صنعاء*."
            if is_arabic
            else "To generate AI images (**3 free images/day per account**), please sign in with your account or Google first. "
            "As a guest, you can still ask for free real photos like: *show me a photo of Sanaa*."
        ]
        lines.extend(_wikimedia_fallback_lines(prompt, is_arabic))
        answer = "\n".join(lines)
        return {"tool": "image_generation_auth_required", "answer": answer, "evidence_text": answer}

    allowed, used_after, limit, reserved_day = _reserve_quota(user_key)
    if not allowed:
        answer = (
            f"وصلت إلى حدك اليومي لتوليد الصور (**{limit} من {limit} صور اليوم**). "
            "يتجدد الحد تلقائياً الساعة 12:00 منتصف الليل بتوقيت اليمن (Asia/Aden). "
            "يمكنك في الأثناء طلب صور حقيقية مجانية مثل: *اعطيني صورة صنعاء*."
            if is_arabic
            else f"You have reached your daily AI image generation limit (**{limit}/{limit} images today**). "
            "Your quota resets daily at midnight Asia/Aden (UTC+3). "
            "Meanwhile, you can ask for free real photos like: *show me a photo of Sanaa*."
        )
        return {"tool": "image_generation_limit", "answer": answer, "evidence_text": answer}

    try:
        generated = generate_cloudflare_image(prompt, provider_client=provider_client)
    except Exception as exc:
        refunded = _safe_refund_quota(user_key, reserved_day)
        logger.warning("Image generation failed (%s, refunded=%s)", type(exc).__name__, refunded)
        if refunded:
            answer = (
                "تعذّر توليد الصورة حالياً من خدمة Cloudflare Workers AI (لم يُخصم شيء من حصتك اليومية). "
                "تحقق من صحة المفتاح أو حاول مجدداً بعد قليل."
                if is_arabic
                else "Could not generate the image right now via Cloudflare Workers AI (your daily quota was not charged). "
                "Please try again shortly."
            )
        else:
            answer = (
                "تعذّر توليد الصورة حالياً من خدمة Cloudflare Workers AI، وتعذّر إعادة الحصة اليومية تلقائياً مؤقتاً. "
                "يرجى المحاولة مجدداً بعد قليل."
                if is_arabic
                else "Could not generate the image right now via Cloudflare Workers AI, and automatic quota refund failed temporarily. "
                "Please try again shortly."
            )
        return {"tool": "image_generation_error", "answer": answer, "evidence_text": answer}

    remaining = max(0, limit - used_after)
    safe_alt = prompt.replace("[", "").replace("]", "")[:120]
    url = generated["url"]
    if is_arabic:
        answer = (
            f"تم تصميم الصورة بنجاح!\n\n"
            f"![{safe_alt}]({url})\n\n"
            f"- [فتح / تنزيل الصورة كاملة]({url})\n"
            f"- **الحصة اليومية:** تم استخدام {used_after} من {limit} — **المتبقي لك اليوم: {remaining} صور**."
        )
    else:
        answer = (
            f"Your image is ready!\n\n"
            f"![{safe_alt}]({url})\n\n"
            f"- [Open / download full image]({url})\n"
            f"- **Daily quota:** {used_after}/{limit} used — **{remaining} left today**."
        )
    return {
        "tool": "image_generation",
        "answer": answer,
        "evidence_text": answer,
        "result": {**generated, "used_today": used_after, "daily_limit": limit, "remaining_today": remaining},
    }
