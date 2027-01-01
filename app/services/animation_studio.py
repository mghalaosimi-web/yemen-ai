"""Yemen AI Animation Studio: 16 animation skills, procedural/prompt scene generator, SVG compiler, and self-training."""

from __future__ import annotations

import datetime as dt
import html
import json
import logging
import os
import uuid
from pathlib import Path
from typing import Any

from app.services.animation_sources import list_animation_sources, sync_animation_source

logger = logging.getLogger(__name__)

_STATE_PATH = Path(os.getenv("YEMEN_AI_ANIMATION_STATE", "data/animation_studio_state.json"))

ANIMATION_SKILLS: list[dict[str, Any]] = [
    {
        "id": "squash_stretch",
        "name": "Squash & Stretch",
        "name_ar": "التمدد والانضغاط المرن",
        "category": "principles",
        "difficulty": "beginner",
        "sources": ["twelve_principles", "mdn_css_animations"],
        "description_ar": "محاكاة مرونة الأجسام والكتلة عند القفز والارتطام مع الحفاظ على ثبات الحجم.",
        "default_prompt": "كرة مرنة تقفز وترتد على الأرض بتأثير التمدد والانضغاط",
    },
    {
        "id": "anticipation_follow",
        "name": "Anticipation & Follow-Through",
        "name_ar": "التمهيد والمتابعة الحركية",
        "category": "principles",
        "difficulty": "beginner",
        "sources": ["twelve_principles", "easings_net"],
        "description_ar": "حركة تمهيدية معاكسة قبل الانطلاق ثم استقرار مرن بعد التوقف.",
        "default_prompt": "صاروخ يستعد للانطلاق بحركة تمهيدية ثم ينطلق نحو الفضاء",
    },
    {
        "id": "easing_curves",
        "name": "Slow In & Slow Out (Cubic-Bezier)",
        "name_ar": "منحنيات التسارع والتباطؤ",
        "category": "motion_math",
        "difficulty": "beginner",
        "sources": ["easings_net", "mdn_waapi", "w3c_web_animations"],
        "description_ar": "ضبط منحنيات السرعة (Ease In/Out/Bounce/Elastic) لجعل الحركة طبيعية.",
        "default_prompt": "مقارنة بصرية بين الحركة الخطية ومنحنيات التسارع المرنة",
    },
    {
        "id": "arc_motion",
        "name": "Natural Arc Trajectories",
        "name_ar": "الحركة القوسية الطبيعية",
        "category": "principles",
        "difficulty": "intermediate",
        "sources": ["twelve_principles", "mdn_svg_smil"],
        "description_ar": "تحريك الأجسام والكواكب والمقذوفات في مسارات قوسية ومنحنية واقعية.",
        "default_prompt": "قمر يدور في مسار قوسي مضيء فوق قمم جبال اليمن ليلاً",
    },
    {
        "id": "walk_cycle",
        "name": "Character Walk Cycle",
        "name_ar": "دورة المشي للشخصيات",
        "category": "character",
        "difficulty": "intermediate",
        "sources": ["blender_grease_pencil", "opentoonz_docs", "twelve_principles"],
        "description_ar": "تحريك شخصية ثنائية الأبعاد مع تناسق حركة الرأس والجسم والخطوات.",
        "default_prompt": "شخصية كرتونية تمشي بسلاسة في مشهد طبيعي متحرك",
    },
    {
        "id": "kinetic_typography",
        "name": "Arabic & English Kinetic Typography",
        "name_ar": "تحريك النصوص العربية والإنجليزية",
        "category": "motion_graphics",
        "difficulty": "beginner",
        "sources": ["mdn_css_animations", "mdn_waapi"],
        "description_ar": "عروض نصية حركية احترافية للعناوين والشعارات باللغتين العربية والإنجليزية.",
        "default_prompt": "عرض نصي حركي احترافي لشعار Yemen AI Studio",
    },
    {
        "id": "svg_morphing",
        "name": "Vector Shape Morphing",
        "name_ar": "تحول الأشكال المتجهة",
        "category": "vector",
        "difficulty": "advanced",
        "sources": ["mdn_svg_smil", "synfig_docs", "svgo_optimization"],
        "description_ar": "انتقال سلس بين الأشكال الهندسية والأيقونات المتجهة دون فقدان الدقة.",
        "default_prompt": "تحول هندسي متناغم بين درع وأيقونة نجمة متحركة",
    },
    {
        "id": "particle_fx",
        "name": "Particle Systems (Stars, Rain, Sparks)",
        "name_ar": "أنظمة الجزيئات والمؤثرات",
        "category": "fx",
        "difficulty": "intermediate",
        "sources": ["mdn_canvas_2d", "opentoonz_docs"],
        "description_ar": "توليد نجوم متلألئة، أمطار، أو شرارات ضوئية متعددة الطبقات.",
        "default_prompt": "سماء ليلية مليئة بالنجوم المتلألئة والجزيئات الضوئية",
    },
    {
        "id": "camera_parallax",
        "name": "Camera Pan, Zoom & Parallax",
        "name_ar": "حركة الكاميرا وتعدد الطبقات (Parallax)",
        "category": "cinematography",
        "difficulty": "intermediate",
        "sources": ["blender_grease_pencil", "mdn_css_animations"],
        "description_ar": "تحريك الخلفيات والطبقات بسرعات متدرجة لإحساس العمق السينمائي.",
        "default_prompt": "مشهد سينمائي بتحريك الكاميرا عبر طبقات الجبال والسحب",
    },
    {
        "id": "data_motion",
        "name": "Animated Infographics & Telemetry",
        "name_ar": "الرسوم البيانية والمؤشرات المتحركة",
        "category": "motion_graphics",
        "difficulty": "intermediate",
        "sources": ["mdn_svg_smil", "w3c_web_animations"],
        "description_ar": "تحريك الأعمدة البيانية والمؤشرات الدائرية لعرض البيانات بصريًا.",
        "default_prompt": "رسم بياني متحرك يوضح نمو المهارات والأداء",
    },
    {
        "id": "secondary_action",
        "name": "Secondary Action & Environment",
        "name_ar": "الحركة الثانوية وتفاصيل البيئة",
        "category": "principles",
        "difficulty": "intermediate",
        "sources": ["twelve_principles", "synfig_docs"],
        "description_ar": "إضافة حركات مساعدة مثل السحب والظلال والطيور لتعزيز حيوية المشهد.",
        "default_prompt": "طائرة ورقية تحلق مع سحب متحركة وظلال متفاعلة",
    },
    {
        "id": "timing_spacing",
        "name": "Timing & Frame Spacing (X-Sheet)",
        "name_ar": "التوقيت والتباعد الزمني للإطارات",
        "category": "motion_math",
        "difficulty": "intermediate",
        "sources": ["opentoonz_docs", "twelve_principles"],
        "description_ar": "توزيع الإطارات المفتاحية على خط الزمن لإبراز الوزن والسرعة.",
        "default_prompt": "توقيت دقيق لبندول ساعة يتحرك بانسيابية متزنة",
    },
    {
        "id": "staging_lighting",
        "name": "Staging & Atmospheric Lighting",
        "name_ar": "الإخراج وتكوين الإضاءة الجوية",
        "category": "cinematography",
        "difficulty": "advanced",
        "sources": ["twelve_principles", "blender_grease_pencil"],
        "description_ar": "توجيه انتباه المشاهد باستخدام التباين اللوني وتدرجات الإضاءة.",
        "default_prompt": "شروق شمس دافئ خلف مبانٍ تراثية بتدرجات ضوئية متحركة",
    },
    {
        "id": "lip_sync_expr",
        "name": "Facial Expressions & Lip-Sync",
        "name_ar": "تعابير الوجه ومزامنة النطق",
        "category": "character",
        "difficulty": "advanced",
        "sources": ["blender_grease_pencil", "opentoonz_docs"],
        "description_ar": "تحريك العينين والفم وتعابير الشخصية بالتزامن مع الحوار.",
        "default_prompt": "شخصية مرشد ذكي تتحدث وتومض بعينيها بوضوح",
    },
    {
        "id": "lottie_schema",
        "name": "Lottie JSON & Web Vector Export",
        "name_ar": "هيكلة وتصدير رسوم Lottie والويب",
        "category": "vector",
        "difficulty": "advanced",
        "sources": ["lottie_format_spec", "svgo_optimization"],
        "description_ar": "تنظيم الطبقات والمفاتيح وفق معايير Lottie وSVG خفيفة الوزن.",
        "default_prompt": "أيقونة نجاح وتوثيق متحركة متوافقة مع معايير الويب",
    },
    {
        "id": "cyber_story_motion",
        "name": "Cyber & Technical Storyboarding",
        "name_ar": "الرسوم التوضيحية التقنية والأمنية",
        "category": "storyboarding",
        "difficulty": "intermediate",
        "sources": ["mdn_svg_smil", "lottie_format_spec", "twelve_principles"],
        "description_ar": "تمثيل تدفق البيانات وحماية الشبكات والهجمات الدفاعية بصريًا.",
        "default_prompt": "تدفق حزم بيانات مشفرة عبر جدار حماية دفاعي",
    },
]

_SKILL_BY_ID = {s["id"]: s for s in ANIMATION_SKILLS}


def _load_state() -> dict[str, Any]:
    if _STATE_PATH.exists():
        try:
            data = json.loads(_STATE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("skills", {})
                data.setdefault("projects", [])
                data.setdefault("training_log", [])
                return data
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Failed to load animation state: %s", exc)
    return {"skills": {}, "projects": [], "training_log": []}


def _save_state(state: dict[str, Any]) -> None:
    _STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    _STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def list_animation_skills() -> list[dict[str, Any]]:
    state = _load_state()
    skill_stats = state.get("skills", {})
    out = []
    for sk in ANIMATION_SKILLS:
        st = skill_stats.get(sk["id"], {})
        practice_count = int(st.get("practice_count", 0))
        score = float(st.get("last_score", 0.0))
        if practice_count >= 3 and score >= 85.0:
            status = "MASTERED"
        elif practice_count >= 1 and score >= 70.0:
            status = "VALIDATED"
        elif practice_count >= 1:
            status = "LEARNING"
        else:
            status = "READY"
        out.append(
            {
                **sk,
                "status": status,
                "practice_count": practice_count,
                "last_score": score,
                "last_trained_at": st.get("last_trained_at"),
                "learned_from": st.get("learned_from", []),
            }
        )
    return out


def _detect_scene_theme(prompt: str, skill_id: str | None) -> str:
    p = (prompt or "").lower()
    if skill_id == "cyber_story_motion" or any(k in p for k in ["شبك", "حماي", "أمن", "cyber", "shield", "packet", "درع"]):
        return "cyber"
    if skill_id == "data_motion" or any(k in p for k in ["بيان", "مؤشر", "إحصائ", "chart", "data", "graph"]):
        return "data"
    if skill_id == "walk_cycle" or skill_id == "lip_sync_expr" or any(k in p for k in ["شخص", "يمشي", "character", "walk", "وجه"]):
        return "character"
    if skill_id == "anticipation_follow" or any(k in p for k in ["صاروخ", "فضاء", "rocket", "space", "نجوم", "قمر", "سماء"]):
        return "space"
    if skill_id == "kinetic_typography" or any(k in p for k in ["نص", "شعار", "عنوان", "title", "logo", "text"]):
        return "typography"
    if skill_id == "staging_lighting" or any(k in p for k in ["يمن", "شمس", "شروق", "جبال", "تراث", "yemen", "sun"]):
        return "heritage"
    return "bounce"


def generate_animation_scene(
    *,
    prompt: str = "",
    skill_id: str | None = None,
    style: str = "vibrant",
    duration_sec: float = 4.0,
    fps: int = 30,
    width: int = 800,
    height: int = 450,
) -> dict[str, Any]:
    skill = _SKILL_BY_ID.get(skill_id or "")
    effective_prompt = (prompt or "").strip() or (skill["default_prompt"] if skill else "مشهد رسوم متحركة تفاعلي")
    duration = max(1.5, min(20.0, float(duration_sec)))
    fps = max(12, min(60, int(fps)))
    theme = _detect_scene_theme(effective_prompt, skill_id)

    palettes = {
        "vibrant": {"bg1": "#070d1a", "bg2": "#13294b", "accent": "#22d3ee", "secondary": "#f59e0b", "emerald": "#10b981", "text": "#f8fafc"},
        "yemen_heritage": {"bg1": "#1a0f0a", "bg2": "#4a2511", "accent": "#f59e0b", "secondary": "#ef4444", "emerald": "#10b981", "text": "#fef3c7"},
        "tech": {"bg1": "#030712", "bg2": "#0f172a", "accent": "#38bdf8", "secondary": "#a855f7", "emerald": "#34d399", "text": "#e2e8f0"},
        "cartoon": {"bg1": "#1e3a8a", "bg2": "#0ea5e9", "accent": "#fde047", "secondary": "#fb7185", "emerald": "#4ade80", "text": "#ffffff"},
    }
    pal = palettes.get(style, palettes["vibrant"])

    layers: list[dict[str, Any]] = [
        {
            "id": "bg_sky",
            "name": "الخلفية المتدرجة",
            "type": "rect",
            "x": 0,
            "y": 0,
            "w": width,
            "h": height,
            "fill": pal["bg2"],
            "keyframes": [
                {"t": 0.0, "x": 0, "y": 0, "scaleX": 1, "scaleY": 1, "rotate": 0, "opacity": 1},
                {"t": 1.0, "x": 0, "y": 0, "scaleX": 1, "scaleY": 1, "rotate": 0, "opacity": 1},
            ],
            "easing": "linear",
        }
    ]

    # Ambient stars / particles
    for idx in range(6):
        sx = 90 + idx * 125
        sy = 55 + ((idx * 37) % 110)
        layers.append(
            {
                "id": f"particle_{idx + 1}",
                "name": f"جزيء ضوئي #{idx + 1}",
                "type": "circle",
                "x": sx,
                "y": sy,
                "r": 4 + (idx % 3) * 2,
                "fill": pal["accent"] if idx % 2 == 0 else pal["secondary"],
                "keyframes": [
                    {"t": 0.0, "x": sx, "y": sy, "scaleX": 0.7, "scaleY": 0.7, "rotate": 0, "opacity": 0.35},
                    {"t": 0.5, "x": sx + 12, "y": sy - 16, "scaleX": 1.35, "scaleY": 1.35, "rotate": 0, "opacity": 1.0},
                    {"t": 1.0, "x": sx, "y": sy, "scaleX": 0.7, "scaleY": 0.7, "rotate": 0, "opacity": 0.35},
                ],
                "easing": "ease-in-out",
            }
        )

    if theme == "space":
        layers.append(
            {
                "id": "planet_moon",
                "name": "القمر المضيء",
                "type": "circle",
                "x": 640,
                "y": 110,
                "r": 44,
                "fill": pal["secondary"],
                "keyframes": [
                    {"t": 0.0, "x": 640, "y": 120, "scaleX": 1, "scaleY": 1, "rotate": 0, "opacity": 0.9},
                    {"t": 0.5, "x": 632, "y": 96, "scaleX": 1.06, "scaleY": 1.06, "rotate": 0, "opacity": 1.0},
                    {"t": 1.0, "x": 640, "y": 120, "scaleX": 1, "scaleY": 1, "rotate": 0, "opacity": 0.9},
                ],
                "easing": "ease-in-out",
            }
        )
        layers.append(
            {
                "id": "rocket_main",
                "name": "الصاروخ المنطلق",
                "type": "polygon",
                "x": 220,
                "y": 330,
                "w": 64,
                "h": 92,
                "fill": pal["accent"],
                "keyframes": [
                    {"t": 0.0, "x": 220, "y": 330, "scaleX": 1.0, "scaleY": 1.0, "rotate": 0, "opacity": 1},
                    {"t": 0.18, "x": 220, "y": 352, "scaleX": 1.15, "scaleY": 0.84, "rotate": -4, "opacity": 1},
                    {"t": 0.72, "x": 420, "y": 110, "scaleX": 0.92, "scaleY": 1.12, "rotate": 18, "opacity": 1},
                    {"t": 1.0, "x": 220, "y": 330, "scaleX": 1.0, "scaleY": 1.0, "rotate": 0, "opacity": 1},
                ],
                "easing": "ease-in-out",
            }
        )
    elif theme == "cyber":
        layers.append(
            {
                "id": "shield_core",
                "name": "درع الحماية المركزي",
                "type": "polygon",
                "x": 400,
                "y": 215,
                "w": 110,
                "h": 120,
                "fill": pal["emerald"],
                "keyframes": [
                    {"t": 0.0, "x": 400, "y": 215, "scaleX": 0.95, "scaleY": 0.95, "rotate": 0, "opacity": 0.9},
                    {"t": 0.5, "x": 400, "y": 205, "scaleX": 1.08, "scaleY": 1.08, "rotate": 0, "opacity": 1.0},
                    {"t": 1.0, "x": 400, "y": 215, "scaleX": 0.95, "scaleY": 0.95, "rotate": 0, "opacity": 0.9},
                ],
                "easing": "ease-in-out",
            }
        )
        layers.append(
            {
                "id": "data_packet",
                "name": "حزمة بيانات مشفرة",
                "type": "rect",
                "x": 110,
                "y": 215,
                "w": 46,
                "h": 28,
                "fill": pal["accent"],
                "keyframes": [
                    {"t": 0.0, "x": 110, "y": 215, "scaleX": 1, "scaleY": 1, "rotate": 0, "opacity": 0.9},
                    {"t": 0.45, "x": 360, "y": 215, "scaleX": 1.1, "scaleY": 0.9, "rotate": 0, "opacity": 1.0},
                    {"t": 0.9, "x": 680, "y": 215, "scaleX": 1, "scaleY": 1, "rotate": 0, "opacity": 0.85},
                    {"t": 1.0, "x": 110, "y": 215, "scaleX": 1, "scaleY": 1, "rotate": 0, "opacity": 0.9},
                ],
                "easing": "ease-in-out",
            }
        )
    elif theme == "data":
        for i, h_val in enumerate([110, 180, 145, 220]):
            bx = 190 + i * 110
            layers.append(
                {
                    "id": f"bar_{i + 1}",
                    "name": f"عمود بياني #{i + 1}",
                    "type": "rect",
                    "x": bx,
                    "y": 360 - h_val,
                    "w": 54,
                    "h": h_val,
                    "fill": pal["accent"] if i % 2 == 0 else pal["emerald"],
                    "keyframes": [
                        {"t": 0.0, "x": bx, "y": 350, "scaleX": 1, "scaleY": 0.15, "rotate": 0, "opacity": 0.5},
                        {"t": 0.45 + i * 0.1, "x": bx, "y": 360 - h_val, "scaleX": 1, "scaleY": 1.0, "rotate": 0, "opacity": 1.0},
                        {"t": 1.0, "x": bx, "y": 360 - h_val, "scaleX": 1, "scaleY": 1.0, "rotate": 0, "opacity": 1.0},
                    ],
                    "easing": "ease-out",
                }
            )
    elif theme == "character":
        layers.append(
            {
                "id": "hero_character",
                "name": "الشخصية المتحركة",
                "type": "character",
                "x": 150,
                "y": 265,
                "w": 76,
                "h": 118,
                "fill": pal["accent"],
                "keyframes": [
                    {"t": 0.0, "x": 140, "y": 270, "scaleX": 1.0, "scaleY": 1.0, "rotate": -3, "opacity": 1},
                    {"t": 0.25, "x": 280, "y": 252, "scaleX": 0.96, "scaleY": 1.05, "rotate": 4, "opacity": 1},
                    {"t": 0.5, "x": 430, "y": 270, "scaleX": 1.04, "scaleY": 0.96, "rotate": -3, "opacity": 1},
                    {"t": 0.75, "x": 580, "y": 252, "scaleX": 0.96, "scaleY": 1.05, "rotate": 4, "opacity": 1},
                    {"t": 1.0, "x": 140, "y": 270, "scaleX": 1.0, "scaleY": 1.0, "rotate": -3, "opacity": 1},
                ],
                "easing": "ease-in-out",
            }
        )
    elif theme == "heritage":
        layers.append(
            {
                "id": "sun_rising",
                "name": "شمس الشروق",
                "type": "circle",
                "x": 400,
                "y": 290,
                "r": 58,
                "fill": pal["secondary"],
                "keyframes": [
                    {"t": 0.0, "x": 400, "y": 330, "scaleX": 0.85, "scaleY": 0.85, "rotate": 0, "opacity": 0.65},
                    {"t": 0.6, "x": 400, "y": 145, "scaleX": 1.12, "scaleY": 1.12, "rotate": 0, "opacity": 1.0},
                    {"t": 1.0, "x": 400, "y": 330, "scaleX": 0.85, "scaleY": 0.85, "rotate": 0, "opacity": 0.65},
                ],
                "easing": "ease-in-out",
            }
        )
        layers.append(
            {
                "id": "mountains",
                "name": "سلسلة الجبال",
                "type": "polygon",
                "x": 400,
                "y": 335,
                "w": 680,
                "h": 150,
                "fill": "#1e293b",
                "keyframes": [
                    {"t": 0.0, "x": 400, "y": 335, "scaleX": 1, "scaleY": 1, "rotate": 0, "opacity": 1},
                    {"t": 1.0, "x": 400, "y": 335, "scaleX": 1, "scaleY": 1, "rotate": 0, "opacity": 1},
                ],
                "easing": "linear",
            }
        )
    else:
        # Classic squash & stretch bouncing ball + ground shadow
        layers.append(
            {
                "id": "floor_shadow",
                "name": "ظل الأرضية",
                "type": "ellipse",
                "x": 400,
                "y": 376,
                "w": 110,
                "h": 20,
                "fill": "rgba(0,0,0,0.42)",
                "keyframes": [
                    {"t": 0.0, "x": 400, "y": 376, "scaleX": 0.55, "scaleY": 0.8, "rotate": 0, "opacity": 0.35},
                    {"t": 0.5, "x": 400, "y": 376, "scaleX": 1.35, "scaleY": 1.0, "rotate": 0, "opacity": 0.85},
                    {"t": 1.0, "x": 400, "y": 376, "scaleX": 0.55, "scaleY": 0.8, "rotate": 0, "opacity": 0.35},
                ],
                "easing": "ease-in-out",
            }
        )
        layers.append(
            {
                "id": "bouncing_orb",
                "name": "الكرة المرنة",
                "type": "circle",
                "x": 400,
                "y": 140,
                "r": 46,
                "fill": pal["accent"],
                "keyframes": [
                    {"t": 0.0, "x": 400, "y": 120, "scaleX": 0.95, "scaleY": 1.06, "rotate": 0, "opacity": 1},
                    {"t": 0.44, "x": 400, "y": 325, "scaleX": 0.9, "scaleY": 1.15, "rotate": 0, "opacity": 1},
                    {"t": 0.52, "x": 400, "y": 344, "scaleX": 1.28, "scaleY": 0.72, "rotate": 0, "opacity": 1},
                    {"t": 0.62, "x": 400, "y": 290, "scaleX": 0.9, "scaleY": 1.12, "rotate": 0, "opacity": 1},
                    {"t": 1.0, "x": 400, "y": 120, "scaleX": 0.95, "scaleY": 1.06, "rotate": 0, "opacity": 1},
                ],
                "easing": "ease-in-out",
            }
        )

    # Kinetic title caption layer
    caption = effective_prompt[:56]
    layers.append(
        {
            "id": "title_caption",
            "name": "العنوان المتحرك",
            "type": "text",
            "text": caption,
            "x": width // 2,
            "y": 54,
            "fontSize": 22,
            "fill": pal["text"],
            "keyframes": [
                {"t": 0.0, "x": width // 2, "y": 34, "scaleX": 0.92, "scaleY": 0.92, "rotate": 0, "opacity": 0.0},
                {"t": 0.18, "x": width // 2, "y": 54, "scaleX": 1.0, "scaleY": 1.0, "rotate": 0, "opacity": 1.0},
                {"t": 0.85, "x": width // 2, "y": 54, "scaleX": 1.0, "scaleY": 1.0, "rotate": 0, "opacity": 1.0},
                {"t": 1.0, "x": width // 2, "y": 46, "scaleX": 0.98, "scaleY": 0.98, "rotate": 0, "opacity": 0.85},
            ],
            "easing": "ease-out",
        }
    )

    scene = {
        "scene_id": f"anim-{uuid.uuid4().hex[:8]}",
        "title": effective_prompt[:64],
        "prompt": effective_prompt,
        "skill_id": skill_id or "squash_stretch",
        "style": style,
        "theme": theme,
        "width": width,
        "height": height,
        "duration_sec": duration,
        "fps": fps,
        "palette": pal,
        "layers": layers,
        "created_at": dt.datetime.now(dt.UTC).isoformat(),
    }
    scene["svg_markup"] = render_scene_to_svg(scene)
    return scene


def render_scene_to_svg(scene: dict[str, Any]) -> str:
    w = int(scene.get("width", 800))
    h = int(scene.get("height", 450))
    dur = max(0.5, float(scene.get("duration_sec", 4.0)))
    pal = scene.get("palette", {})
    bg1 = html.escape(str(pal.get("bg1", "#070d1a")))
    bg2 = html.escape(str(pal.get("bg2", "#13294b")))

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" style="max-width:100%;height:auto;border-radius:12px;">',
        f'<defs><linearGradient id="yaiBgGrad" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="{bg1}"/><stop offset="100%" stop-color="{bg2}"/></linearGradient></defs>',
    ]

    for layer in scene.get("layers", []):
        lid = html.escape(str(layer.get("id", "layer")))
        ltype = layer.get("type", "rect")
        fill = html.escape(str(layer.get("fill", "#22d3ee")))
        kfs = layer.get("keyframes") or []
        if not kfs:
            kfs = [{"t": 0.0, "x": layer.get("x", 0), "y": layer.get("y", 0), "scaleX": 1, "scaleY": 1, "rotate": 0, "opacity": 1}]

        key_times = ";".join(f"{max(0.0, min(1.0, float(k.get('t', 0)))):.3f}" for k in kfs)
        if not key_times.startswith("0.000"):
            key_times = "0.000;" + key_times
            kfs = [kfs[0], *kfs]
        if not key_times.endswith("1.000"):
            key_times = key_times + ";1.000"
            kfs = [*kfs, kfs[-1]]

        trans_vals = ";".join(f"{float(k.get('x', 0)):.1f} {float(k.get('y', 0)):.1f}" for k in kfs)
        scale_vals = ";".join(f"{float(k.get('scaleX', 1)):.2f} {float(k.get('scaleY', 1)):.2f}" for k in kfs)
        rot_vals = ";".join(f"{float(k.get('rotate', 0)):.1f}" for k in kfs)
        op_vals = ";".join(f"{float(k.get('opacity', 1)):.2f}" for k in kfs)

        if lid == "bg_sky":
            parts.append(f'<rect x="0" y="0" width="{w}" height="{h}" fill="url(#yaiBgGrad)" />')
            continue

        anim_tags = (
            f'<animateTransform attributeName="transform" type="translate" values="{trans_vals}" keyTimes="{key_times}" dur="{dur}s" repeatCount="indefinite" additive="replace"/>'
            f'<animateTransform attributeName="transform" type="rotate" values="{rot_vals}" keyTimes="{key_times}" dur="{dur}s" repeatCount="indefinite" additive="sum"/>'
            f'<animateTransform attributeName="transform" type="scale" values="{scale_vals}" keyTimes="{key_times}" dur="{dur}s" repeatCount="indefinite" additive="sum"/>'
            f'<animate attributeName="opacity" values="{op_vals}" keyTimes="{key_times}" dur="{dur}s" repeatCount="indefinite"/>'
        )

        if ltype == "circle":
            r = float(layer.get("r", 32))
            shape = f'<circle cx="0" cy="0" r="{r:.1f}" fill="{fill}" />'
        elif ltype == "ellipse":
            rx = float(layer.get("w", 80)) / 2.0
            ry = float(layer.get("h", 20)) / 2.0
            shape = f'<ellipse cx="0" cy="0" rx="{rx:.1f}" ry="{ry:.1f}" fill="{fill}" />'
        elif ltype == "polygon":
            pw = float(layer.get("w", 70)) / 2.0
            ph = float(layer.get("h", 80)) / 2.0
            shape = f'<polygon points="0,{-ph:.1f} {pw:.1f},{ph:.1f} {-pw:.1f},{ph:.1f}" fill="{fill}" />'
        elif ltype == "character":
            shape = (
                f'<g>'
                f'<circle cx="0" cy="-42" r="20" fill="{fill}"/>'
                f'<circle cx="-7" cy="-46" r="3" fill="#0f172a"/><circle cx="7" cy="-46" r="3" fill="#0f172a"/>'
                f'<rect x="-18" y="-20" width="36" height="46" rx="12" fill="{fill}"/>'
                f'<line x1="-10" y1="26" x2="-16" y2="54" stroke="{fill}" stroke-width="7" stroke-linecap="round"/>'
                f'<line x1="10" y1="26" x2="16" y2="54" stroke="{fill}" stroke-width="7" stroke-linecap="round"/>'
                f'</g>'
            )
        elif ltype == "text":
            txt = html.escape(str(layer.get("text", "Yemen AI")))
            fs = int(layer.get("fontSize", 22))
            shape = f'<text x="0" y="0" text-anchor="middle" fill="{fill}" font-size="{fs}" font-weight="700" font-family="sans-serif">{txt}</text>'
        else:
            rw = float(layer.get("w", 60))
            rh = float(layer.get("h", 40))
            shape = f'<rect x="{-rw / 2:.1f}" y="{-rh / 2:.1f}" width="{rw:.1f}" height="{rh:.1f}" rx="8" fill="{fill}" />'

        parts.append(f'<g id="{lid}">{shape}{anim_tags}</g>')

    parts.append("</svg>")
    return "".join(parts)


async def train_animation_skill(skill_id: str, source_id: str | None = None) -> dict[str, Any]:
    skill = _SKILL_BY_ID.get(skill_id)
    if not skill:
        raise KeyError(f"Unknown animation skill: {skill_id}")

    target_sources = [source_id] if source_id else list(skill.get("sources", []))[:2]
    synced_records = []
    for sid in target_sources:
        try:
            synced_records.append(await sync_animation_source(sid))
        except KeyError as exc:
            logger.warning("Skipping unknown animation source %s: %s", sid, exc)

    # Deterministic practice & validation test
    scene = generate_animation_scene(prompt=skill["default_prompt"], skill_id=skill_id, duration_sec=3.5, fps=30)
    svg = scene.get("svg_markup", "")
    checks = {
        "has_layers": len(scene.get("layers", [])) >= 3,
        "has_keyframes": all(len(l.get("keyframes", [])) >= 2 for l in scene.get("layers", [])),
        "valid_svg_root": svg.startswith("<svg") and svg.endswith("</svg>"),
        "has_animation_tags": "<animate" in svg,
        "fps_valid": 12 <= int(scene.get("fps", 0)) <= 60,
    }
    passed = sum(1 for v in checks.values() if v)
    score = round((passed / len(checks)) * 100.0, 1)

    state = _load_state()
    prev = state["skills"].get(skill_id, {})
    practice_count = int(prev.get("practice_count", 0)) + 1
    learned_from = sorted(set((prev.get("learned_from") or []) + [r["source_id"] for r in synced_records]))
    now = dt.datetime.now(dt.UTC).isoformat()
    state["skills"][skill_id] = {
        "practice_count": practice_count,
        "last_score": score,
        "last_trained_at": now,
        "learned_from": learned_from,
    }
    log_entry = {
        "id": f"train-{uuid.uuid4().hex[:8]}",
        "skill_id": skill_id,
        "skill_name": skill["name_ar"],
        "sources_used": learned_from,
        "score": score,
        "checks": checks,
        "trained_at": now,
    }
    state["training_log"] = ([log_entry] + state.get("training_log", []))[:30]
    _save_state(state)

    return {
        "skill_id": skill_id,
        "practice_count": practice_count,
        "score": score,
        "checks": checks,
        "sources_synced": synced_records,
        "sample_scene": scene,
        "trained_at": now,
    }


def list_projects() -> list[dict[str, Any]]:
    return list(_load_state().get("projects", []))


def save_project(scene: dict[str, Any]) -> dict[str, Any]:
    state = _load_state()
    proj = {
        **scene,
        "scene_id": scene.get("scene_id") or f"anim-{uuid.uuid4().hex[:8]}",
        "svg_markup": render_scene_to_svg(scene),
        "saved_at": dt.datetime.now(dt.UTC).isoformat(),
    }
    projects = [p for p in state.get("projects", []) if p.get("scene_id") != proj["scene_id"]]
    state["projects"] = ([proj] + projects)[:40]
    _save_state(state)
    return proj


def get_studio_overview() -> dict[str, Any]:
    skills = list_animation_skills()
    sources = list_animation_sources()
    state = _load_state()
    return {
        "skills_total": len(skills),
        "mastered_skills": sum(1 for s in skills if s["status"] == "MASTERED"),
        "validated_skills": sum(1 for s in skills if s["status"] in {"VALIDATED", "MASTERED"}),
        "sources_total": len(sources),
        "synced_sources": sum(1 for s in sources if s["synced"]),
        "projects_count": len(state.get("projects", [])),
        "recent_training": state.get("training_log", [])[:10],
    }


async def train_all_animation_skills() -> dict[str, Any]:
    results = []
    for sk in ANIMATION_SKILLS:
        results.append(await train_animation_skill(sk["id"]))
    avg_score = round(sum(r["score"] for r in results) / max(1, len(results)), 1)
    return {
        "trained_count": len(results),
        "average_score": avg_score,
        "overview": get_studio_overview(),
    }


def generate_storyboard(prompt: str, scenes_count: int = 3, style: str = "vibrant") -> dict[str, Any]:
    count = max(2, min(6, int(scenes_count)))
    base = (prompt or "قصة تقنية متحركة").strip()
    beats = [
        ("المشهد 1: البداية والتمهيد", "anticipation_follow"),
        ("المشهد 2: ذروة الحركة والتفاعل", "squash_stretch"),
        ("المشهد 3: النتيجة والختام البصري", "kinetic_typography"),
        ("المشهد 4: العرض البياني", "data_motion"),
        ("المشهد 5: التحول الهندسي", "svg_morphing"),
        ("المشهد 6: الإضاءة النهائية", "staging_lighting"),
    ]
    scenes = []
    for idx in range(count):
        label, skill_id = beats[idx]
        sc = generate_animation_scene(
            prompt=f"{base} — {label}",
            skill_id=skill_id,
            style=style,
            duration_sec=3.5,
            fps=30,
        )
        scenes.append(sc)
    return {
        "storyboard_id": f"sb-{uuid.uuid4().hex[:8]}",
        "title": base[:80],
        "style": style,
        "scenes_count": len(scenes),
        "total_duration_sec": round(sum(s["duration_sec"] for s in scenes), 1),
        "scenes": scenes,
    }


def export_scene_to_lottie(scene: dict[str, Any]) -> dict[str, Any]:
    fps = int(scene.get("fps", 30))
    dur = float(scene.get("duration_sec", 4.0))
    op = max(1, round(fps * dur))
    w = int(scene.get("width", 800))
    h = int(scene.get("height", 450))
    lottie_layers = []
    for idx, layer in enumerate(scene.get("layers", [])):
        kfs = layer.get("keyframes") or [{"t": 0.0, "x": layer.get("x", 0), "y": layer.get("y", 0), "scaleX": 1, "scaleY": 1, "rotate": 0, "opacity": 1}]
        pos_kfs = [
            {"t": round(float(k.get("t", 0)) * op), "s": [float(k.get("x", 0)), float(k.get("y", 0)), 0]}
            for k in kfs
        ]
        op_kfs = [
            {"t": round(float(k.get("t", 0)) * op), "s": [round(float(k.get("opacity", 1)) * 100, 1)]}
            for k in kfs
        ]
        lottie_layers.append(
            {
                "ddd": 0,
                "ind": idx + 1,
                "ty": 4,
                "nm": str(layer.get("name") or layer.get("id") or f"Layer {idx + 1}"),
                "sr": 1,
                "ks": {
                    "o": {"a": 1, "k": op_kfs},
                    "p": {"a": 1, "k": pos_kfs},
                    "a": {"a": 0, "k": [0, 0, 0]},
                    "s": {"a": 0, "k": [100, 100, 100]},
                },
                "ip": 0,
                "op": op,
                "st": 0,
            }
        )
    return {
        "v": "5.7.4",
        "fr": fps,
        "ip": 0,
        "op": op,
        "w": w,
        "h": h,
        "nm": str(scene.get("title") or "Yemen AI Animation"),
        "ddd": 0,
        "assets": [],
        "layers": lottie_layers,
    }
