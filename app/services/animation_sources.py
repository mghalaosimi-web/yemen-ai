"""Open-source & official animation knowledge sources and self-training connector."""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import re
from typing import Any

import httpx

logger = logging.getLogger(__name__)

ANIMATION_SOURCES: list[dict[str, Any]] = [
    {
        "id": "mdn_css_animations",
        "title": "MDN Web Docs — CSS Animations & Keyframes",
        "title_ar": "توثيق MDN — حركات CSS والإطارات المفتاحية",
        "category": "web_standards",
        "url": "https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_animations",
        "license": "CC-BY-SA 2.5 / Open",
        "topics": ["keyframes", "timing-function", "cubic-bezier", "animation-delay", "fill-mode"],
        "curated_lessons": [
            "استخدم `@keyframes` لتحديد حالات الحركة بين 0% و100% مع الحفاظ على ثبات `transform` و`opacity` لأفضل أداء (60fps).",
            "دوال التوقيت `cubic-bezier(x1, y1, x2, y2)` تمنح الحركة تسارعًا وتباطؤًا طبيعيًا بدل الحركة الخطية الجامدة.",
        ],
    },
    {
        "id": "mdn_waapi",
        "title": "MDN Web Docs — Web Animations API (WAAPI)",
        "title_ar": "توثيق MDN — واجهة برمجة رسوم الويب (WAAPI)",
        "category": "web_standards",
        "url": "https://developer.mozilla.org/en-US/docs/Web/API/Web_Animations_API",
        "license": "CC-BY-SA 2.5 / Open",
        "topics": ["Element.animate", "KeyframeEffect", "playbackRate", "timeline-scrubbing"],
        "curated_lessons": [
            "واجهة `element.animate(keyframes, options)` تتيح التحكم البرمجي الدقيق بالزمن (`currentTime`) والتشغيل العكسي.",
            "ربط عدة طبقات بجدول زمني موحد يمنع تشتت الإطارات أثناء التقديم أو الإرجاع.",
        ],
    },
    {
        "id": "mdn_svg_smil",
        "title": "MDN Web Docs — SVG Animation (SMIL)",
        "title_ar": "توثيق MDN — تحريك الرسوم المتجهة SVG (SMIL)",
        "category": "vector_animation",
        "url": "https://developer.mozilla.org/en-US/docs/Web/SVG/Guides/SVG_animation_with_SMIL",
        "license": "CC-BY-SA 2.5 / Open",
        "topics": ["animate", "animateTransform", "animateMotion", "keySplines", "viewBox"],
        "curated_lessons": [
            "عنصر `<animateTransform>` يحرك الإزاحة والدوران والحجم داخل ملف SVG مستقل دون الحاجة لـ JavaScript.",
            "استخدام `calcMode=\"spline\"` مع `keySplines` يطبّق منحنيات بيزييه داخل ملفات SVG القابلة للتصدير.",
        ],
    },
    {
        "id": "mdn_canvas_2d",
        "title": "MDN Web Docs — Canvas 2D Basic Animations",
        "title_ar": "توثيق MDN — التحريك ثنائي الأبعاد على Canvas",
        "category": "rendering",
        "url": "https://developer.mozilla.org/en-US/docs/Web/API/Canvas_API/Tutorial/Basic_animations",
        "license": "CC-BY-SA 2.5 / Open",
        "topics": ["requestAnimationFrame", "delta-time", "save-restore", "particles"],
        "curated_lessons": [
            "حلقة `requestAnimationFrame` المتزامنة مع الشاشة مع حساب `deltaTime` تضمن سرعة ثابتة على جميع الشاشات.",
            "استخدم `ctx.save()` و`ctx.restore()` لعزل تحويلات كل شخصية أو طبقة في المشهد.",
        ],
    },
    {
        "id": "w3c_web_animations",
        "title": "W3C Web Animations Level 1 Specification",
        "title_ar": "مواصفة W3C القياسية للرسوم المتحركة على الويب",
        "category": "specification",
        "url": "https://www.w3.org/TR/web-animations-1/",
        "license": "W3C Document License",
        "topics": ["timing-model", "animation-model", "composite-operations", "easing"],
        "curated_lessons": [
            "يفصل نموذج W3C بين نموذج التوقيت (Duration, Iterations, Delay) ونموذج القيم (Keyframes & Interpolation).",
        ],
    },
    {
        "id": "lottie_format_spec",
        "title": "Lottie Animation Format Specification (Open JSON)",
        "title_ar": "مواصفة Lottie المفتوحة للرسوم المتجهة (JSON)",
        "category": "vector_animation",
        "url": "https://lottiefiles.github.io/lottie-docs/",
        "license": "MIT / Open Spec",
        "topics": ["layers", "keyframes", "bezier-handles", "shapes", "frame-rate"],
        "curated_lessons": [
            "تنظيم المشهد في طبقات (`layers`) ومؤشرات إطارات (`ip`, `op`, `fr`) يسهل التصدير والدمج في تطبيقات الويب والموبايل.",
        ],
    },
    {
        "id": "blender_grease_pencil",
        "title": "Blender Open Manual — 2D Animation & Grease Pencil",
        "title_ar": "دليل Blender المفتوح — التحريك ثنائي الأبعاد وGrease Pencil",
        "category": "2d_3d_pipeline",
        "url": "https://docs.blender.org/manual/en/latest/grease_pencil/index.html",
        "license": "CC-BY-SA 4.0 / GPL",
        "topics": ["onion-skinning", "dope-sheet", "rigging", "interpolation"],
        "curated_lessons": [
            "ميزة Onion Skinning تعرض الإطارات السابقة واللاحقة بشفافية لضبط انسيابية الحركة.",
            "فصل الخلفيات عن الشخصيات والأطراف المتحركة يسرّع التعديل وإعادة الاستخدام.",
        ],
    },
    {
        "id": "opentoonz_docs",
        "title": "OpenToonz — Open-Source 2D Production Pipeline",
        "title_ar": "توثيق OpenToonz — خط إنتاج الرسوم المتحركة المفتوح",
        "category": "2d_3d_pipeline",
        "url": "https://opentoonz.readthedocs.io/en/latest/",
        "license": "BSD / Open Source",
        "topics": ["xsheet", "cleanup", "inbetweening", "fx-nodes"],
        "curated_lessons": [
            "استخدام جدول التوقيت (X-Sheet) يحدد بدقة الإطارات الرئيسية (Keyframes) والإطارات البينية (In-betweens).",
        ],
    },
    {
        "id": "synfig_docs",
        "title": "Synfig Studio — Vector Tweening & Bones",
        "title_ar": "توثيق Synfig Studio — التحريك المتجه والعظام",
        "category": "2d_3d_pipeline",
        "url": "https://wiki.synfig.org/Main_Page",
        "license": "CC-BY-SA / GPL",
        "topics": ["vector-tweening", "skeleton-bones", "morphing", "waypoints"],
        "curated_lessons": [
            "الاستيفاء التلقائي للمتجهات (Vector Tweening) يولد حركة سلسة بين وضعين رئيسيين دون رسم كل إطار يدويًا.",
        ],
    },
    {
        "id": "easings_net",
        "title": "Easings.net — Open Easing Functions Reference",
        "title_ar": "مرجع Easings.net لدوال التسارع والتباطؤ",
        "category": "motion_math",
        "url": "https://easings.net/",
        "license": "GPLv3 / Open Reference",
        "topics": ["easeInOutCubic", "easeOutBounce", "easeOutElastic", "easeOutBack"],
        "curated_lessons": [
            "منحنى `easeOutBounce` مثالي لسقوط الأجسام وارتدادها، بينما `easeOutBack` يعطي ارتدادًا خفيفًا أنيقًا لعناصر الواجهة.",
        ],
    },
    {
        "id": "twelve_principles",
        "title": "12 Basic Principles of Animation (Foundational Reference)",
        "title_ar": "المبادئ الاثنا عشر الأساسية للرسوم المتحركة",
        "category": "principles",
        "url": "https://en.wikipedia.org/wiki/Twelve_basic_principles_of_animation",
        "license": "CC-BY-SA",
        "topics": [
            "squash-and-stretch",
            "anticipation",
            "staging",
            "follow-through",
            "slow-in-slow-out",
            "arcs",
            "secondary-action",
            "timing",
            "exaggeration",
            "appeal",
        ],
        "curated_lessons": [
            "مبدأ Squash & Stretch يحافظ على حجم الجسم ثابتًا بصريًا عند اصطدامه أو قفزه.",
            "مبدأ Anticipation يمهد للحركة الرئيسية بحركة معاكسة قصيرة تجعل المشهد مقنعًا للمشاهد.",
        ],
    },
    {
        "id": "svgo_optimization",
        "title": "SVGO — Open SVG Optimization Guide",
        "title_ar": "دليل SVGO — تحسين وضغط الرسوم المتجهة SVG",
        "category": "vector_animation",
        "url": "https://svgo.dev/docs/introduction/",
        "license": "MIT / Open Source",
        "topics": ["path-precision", "viewBox", "cleanupIds", "lightweight-export"],
        "curated_lessons": [
            "توحيد `viewBox` وتنظيف المعرفات وتقليل نقاط المسار يضمن ملفات SVG متحركة خفيفة وسريعة التحميل.",
        ],
    },
]

_SOURCE_BY_ID = {item["id"]: item for item in ANIMATION_SOURCES}
_SYNC_CACHE: dict[str, dict[str, Any]] = {}


def list_animation_sources() -> list[dict[str, Any]]:
    results = []
    for src in ANIMATION_SOURCES:
        cached = _SYNC_CACHE.get(src["id"])
        results.append(
            {
                **src,
                "synced": bool(cached),
                "last_synced_at": cached.get("synced_at") if cached else None,
                "extracted_summary": cached.get("summary") if cached else src["curated_lessons"][0],
                "sync_mode": cached.get("mode") if cached else "curated_offline",
            }
        )
    return results


async def sync_animation_source(source_id: str, force: bool = False) -> dict[str, Any]:
    src = _SOURCE_BY_ID.get(source_id)
    if not src:
        raise KeyError(f"Unknown animation source: {source_id}")
    if not force and source_id in _SYNC_CACHE:
        return _SYNC_CACHE[source_id]

    now = dt.datetime.now(dt.UTC).isoformat()
    extracted_headings: list[str] = []
    summary = " ".join(src["curated_lessons"])
    mode = "curated_fallback"
    http_status: int | None = None

    try:
        async with httpx.AsyncClient(timeout=6.0, follow_redirects=True) as client:
            resp = await client.get(
                src["url"],
                headers={"User-Agent": "YemenAI-AnimationTrainer/1.0 (+https://github.com/mghalaosimi-web/yemen-ai)"},
            )
            http_status = resp.status_code
            if resp.status_code == 200 and resp.text:
                text = resp.text[:40000]
                title_match = re.search(r"<title[^>]*>(.*?)</title>", text, re.IGNORECASE | re.DOTALL)
                headings = re.findall(r"<h[1-3][^>]*>(.*?)</h[1-3]>", text, re.IGNORECASE | re.DOTALL)
                cleaned_headings = []
                for h in headings[:8]:
                    clean = re.sub(r"<[^>]+>", "", h)
                    clean = re.sub(r"\s+", " ", clean).strip()
                    if clean and len(clean) > 2:
                        cleaned_headings.append(clean[:120])
                extracted_headings = cleaned_headings
                if title_match:
                    page_title = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", title_match.group(1))).strip()
                    summary = f"{page_title} — " + (
                        " | ".join(cleaned_headings[:4]) if cleaned_headings else src["curated_lessons"][0]
                    )
                mode = "live_fetch"
    except (httpx.HTTPError, ValueError) as exc:
        logger.info("Animation source %s offline fallback used: %s", source_id, exc)

    record = {
        "source_id": source_id,
        "title": src["title"],
        "title_ar": src["title_ar"],
        "url": src["url"],
        "synced_at": now,
        "mode": mode,
        "http_status": http_status,
        "extracted_headings": extracted_headings,
        "curated_lessons": src["curated_lessons"],
        "summary": summary,
    }
    _SYNC_CACHE[source_id] = record
    return record


async def sync_all_animation_sources() -> dict[str, Any]:
    records = await asyncio.gather(*(sync_animation_source(src["id"]) for src in ANIMATION_SOURCES))
    return {
        "total": len(records),
        "live_fetched": sum(1 for r in records if r.get("mode") == "live_fetch"),
        "curated_fallback": sum(1 for r in records if r.get("mode") != "live_fetch"),
        "sources": list(records),
    }
