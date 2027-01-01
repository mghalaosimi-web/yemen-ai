"""User-isolated Projects (with isolated chats) and Plugins/Connectors Hub service."""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
import uuid
from typing import Any

from app.data.database import connect

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS yai_projects (
    id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    system_prompt TEXT NOT NULL DEFAULT '',
    icon TEXT NOT NULL DEFAULT 'folder',
    color TEXT NOT NULL DEFAULT '#1E3A8A',
    linked_repo TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_yai_projects_owner ON yai_projects(owner);

CREATE TABLE IF NOT EXISTS yai_project_chats (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    owner TEXT NOT NULL,
    title TEXT NOT NULL,
    messages_json TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL,
    FOREIGN KEY(project_id) REFERENCES yai_projects(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_yai_pchats_proj_owner ON yai_project_chats(project_id, owner);

CREATE TABLE IF NOT EXISTS yai_user_plugins (
    owner TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    config_json TEXT NOT NULL DEFAULT '{}',
    connected INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (owner, plugin_id)
);
"""


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA_SQL)
    conn.commit()


def _now_iso() -> str:
    return dt.datetime.now(dt.UTC).isoformat()


def _mask_secret(val: str) -> str:
    v = (val or "").strip()
    if len(v) <= 6:
        return "***" if v else ""
    return f"{v[:3]}...{v[-3:]}"


# ── Projects & Isolated Chats ────────────────────────────────────────────────


def list_projects(owner: str) -> list[dict[str, Any]]:
    with connect() as conn:
        _ensure_schema(conn)
        rows = conn.execute(
            """
            SELECT p.id, p.name, p.description, p.system_prompt, p.icon, p.color,
                   p.linked_repo, p.created_at,
                   COUNT(c.id) AS chat_count
            FROM yai_projects p
            LEFT JOIN yai_project_chats c ON c.project_id = p.id AND c.owner = p.owner
            WHERE p.owner = ?
            GROUP BY p.id
            ORDER BY p.created_at DESC
            """,
            (owner,),
        ).fetchall()
    return [dict(r) for r in rows]


def create_project(
    owner: str,
    name: str,
    description: str = "",
    system_prompt: str = "",
    icon: str = "folder",
    color: str = "#1E3A8A",
    linked_repo: str = "",
) -> dict[str, Any]:
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Project name is required.")
    pid = f"proj-{uuid.uuid4().hex[:10]}"
    now = _now_iso()
    with connect() as conn:
        _ensure_schema(conn)
        conn.execute(
            """
            INSERT INTO yai_projects (id, owner, name, description, system_prompt, icon, color, linked_repo, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pid,
                owner,
                clean_name[:120],
                (description or "").strip()[:500],
                (system_prompt or "").strip()[:2000],
                (icon or "folder").strip()[:32],
                (color or "#1E3A8A").strip()[:24],
                (linked_repo or "").strip()[:200],
                now,
            ),
        )
        conn.commit()
    return {
        "id": pid,
        "name": clean_name[:120],
        "description": (description or "").strip()[:500],
        "system_prompt": (system_prompt or "").strip()[:2000],
        "icon": (icon or "folder").strip()[:32],
        "color": (color or "#1E3A8A").strip()[:24],
        "linked_repo": (linked_repo or "").strip()[:200],
        "created_at": now,
        "chat_count": 0,
    }


def delete_project(owner: str, project_id: str) -> bool:
    with connect() as conn:
        _ensure_schema(conn)
        conn.execute(
            "DELETE FROM yai_project_chats WHERE project_id = ? AND owner = ?",
            (project_id, owner),
        )
        cur = conn.execute(
            "DELETE FROM yai_projects WHERE id = ? AND owner = ?",
            (project_id, owner),
        )
        conn.commit()
        return cur.rowcount > 0


def list_project_chats(owner: str, project_id: str) -> list[dict[str, Any]]:
    with connect() as conn:
        _ensure_schema(conn)
        rows = conn.execute(
            """
            SELECT id, project_id, title, messages_json, updated_at
            FROM yai_project_chats
            WHERE project_id = ? AND owner = ?
            ORDER BY updated_at DESC
            """,
            (project_id, owner),
        ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        try:
            msgs = json.loads(r["messages_json"] or "[]")
        except json.JSONDecodeError:
            msgs = []
        out.append(
            {
                "id": r["id"],
                "project_id": r["project_id"],
                "title": r["title"],
                "messages": msgs if isinstance(msgs, list) else [],
                "updated_at": r["updated_at"],
            }
        )
    return out


def save_project_chat(
    owner: str,
    project_id: str,
    title: str,
    messages: list[dict[str, Any]],
    chat_id: str | None = None,
) -> dict[str, Any]:
    with connect() as conn:
        _ensure_schema(conn)
        proj = conn.execute(
            "SELECT id FROM yai_projects WHERE id = ? AND owner = ?",
            (project_id, owner),
        ).fetchone()
        if not proj:
            raise ValueError("Project not found.")
        cid = (chat_id or "").strip() or f"pchat-{uuid.uuid4().hex[:10]}"
        now = _now_iso()
        clean_title = (title or "محادثة مشروع").strip()[:160]
        payload = json.dumps(messages[-100:], ensure_ascii=False)
        conn.execute(
            """
            INSERT INTO yai_project_chats (id, project_id, owner, title, messages_json, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title = excluded.title,
                messages_json = excluded.messages_json,
                updated_at = excluded.updated_at
            WHERE yai_project_chats.owner = excluded.owner
              AND yai_project_chats.project_id = excluded.project_id
            """,
            (cid, project_id, owner, clean_title, payload, now),
        )
        conn.commit()
    return {
        "id": cid,
        "project_id": project_id,
        "title": clean_title,
        "messages": messages[-100:],
        "updated_at": now,
    }


def delete_project_chat(owner: str, project_id: str, chat_id: str) -> bool:
    with connect() as conn:
        _ensure_schema(conn)
        cur = conn.execute(
            "DELETE FROM yai_project_chats WHERE id = ? AND project_id = ? AND owner = ?",
            (chat_id, project_id, owner),
        )
        conn.commit()
        return cur.rowcount > 0


# ── Plugins & Connectors Hub ─────────────────────────────────────────────────


EXTERNAL_CONNECTOR_IDS = {"vercel", "render", "cloudflare", "supabase", "netlify", "custom_webhook"}


def get_plugins_hub(
    owner: str,
    *,
    gdrive_connected: bool = False,
    github_connected: bool = False,
) -> list[dict[str, Any]]:
    with connect() as conn:
        _ensure_schema(conn)
        rows = conn.execute(
            "SELECT plugin_id, config_json, connected, updated_at FROM yai_user_plugins WHERE owner = ?",
            (owner,),
        ).fetchall()

    saved: dict[str, dict[str, Any]] = {}
    for r in rows:
        try:
            cfg = json.loads(r["config_json"] or "{}")
        except json.JSONDecodeError:
            cfg = {}
        saved[r["plugin_id"]] = {
            "connected": bool(r["connected"]),
            "updated_at": r["updated_at"],
            "endpoint": cfg.get("endpoint", ""),
            "project_name": cfg.get("project_name", ""),
            "token_masked": cfg.get("token_masked", ""),
        }

    def _ext_status(pid: str) -> dict[str, Any]:
        return saved.get(pid, {"connected": False, "endpoint": "", "project_name": "", "token_masked": ""})

    return [
        {
            "id": "google_drive",
            "category": "storage",
            "name_ar": "Google Drive (جوجل درايف)",
            "name_en": "Google Drive",
            "desc_ar": "حفظ ومزامنة المحادثات والمشاريع والملفات في حسابك الخاص على Google Drive.",
            "desc_en": "Sync chats, projects, and files directly to your personal Google Drive.",
            "connected": gdrive_connected,
            "kind": "oauth",
            "action_label_ar": "مزامنة الآن" if gdrive_connected else "ربط جوجل درايف",
            "action_label_en": "Sync Now" if gdrive_connected else "Connect Google Drive",
        },
        {
            "id": "github",
            "category": "code",
            "name_ar": "GitHub (مستودعات الكود)",
            "name_en": "GitHub Repositories",
            "desc_ar": "تصفح المستودعات، قراءة الملفات، التطوير بالذكاء الاصطناعي، وإنشاء ودمج PRs.",
            "desc_en": "Browse repos, edit code with AI, push branches, and merge pull requests.",
            "connected": github_connected,
            "kind": "workspace",
            "action_label_ar": "فتح مدير GitHub",
            "action_label_en": "Open GitHub Hub",
        },
        {
            "id": "vercel",
            "category": "deploy",
            "name_ar": "Vercel (النشر السحابي)",
            "name_en": "Vercel",
            "desc_ar": "ربط مشاريع Vercel لمعاينة الروابط ومتابعة النشر التلقائي للواجهات.",
            "desc_en": "Connect Vercel projects for preview URLs and frontend deployments.",
            "kind": "token_form",
            "fields": ["project_name", "endpoint", "token"],
            **_ext_status("vercel"),
        },
        {
            "id": "render",
            "category": "deploy",
            "name_ar": "Render (استضافة الخوادم)",
            "name_en": "Render",
            "desc_ar": "ربط خدمات Render API لمتابعة حالة النشر والخدمات الخلفية.",
            "desc_en": "Connect Render services to monitor backend deployments and health.",
            "kind": "token_form",
            "fields": ["project_name", "endpoint", "token"],
            **_ext_status("render"),
        },
        {
            "id": "cloudflare",
            "category": "deploy",
            "name_ar": "Cloudflare Workers & Pages",
            "name_en": "Cloudflare",
            "desc_ar": "ربط بيئة Cloudflare لنشر Workers وPages وإدارة الحافة.",
            "desc_en": "Connect Cloudflare account for Workers, Pages, and edge deployments.",
            "kind": "token_form",
            "fields": ["project_name", "endpoint", "token"],
            **_ext_status("cloudflare"),
        },
        {
            "id": "supabase",
            "category": "storage",
            "name_ar": "Supabase / PostgreSQL",
            "name_en": "Supabase",
            "desc_ar": "ربط قاعدة بيانات Supabase ومصادقة المشاريع الخارجية.",
            "desc_en": "Connect Supabase project URL and API key for external DB workflows.",
            "kind": "token_form",
            "fields": ["project_name", "endpoint", "token"],
            **_ext_status("supabase"),
        },
        {
            "id": "cyber_defense",
            "category": "builtin",
            "name_ar": "Yemen AI Cyber Defense",
            "name_en": "Cyber Defense",
            "desc_ar": "فحص الثغرات، تحليل السجلات، مختبرات OWASP، ومركز استخبارات التهديدات.",
            "desc_en": "SAST, SOC log analysis, OWASP labs, and CVE/MITRE threat intelligence.",
            "connected": True,
            "kind": "launcher",
            "action_label_ar": "فتح مركز الأمن",
            "action_label_en": "Open Cyber Center",
        },
        {
            "id": "animation_studio",
            "category": "builtin",
            "name_ar": "استوديو الرسوم المتحركة",
            "name_en": "Animation Studio",
            "desc_ar": "إنشاء مشاهد SVG وLottie وقصص مصورة من المحادثة مجاناً.",
            "desc_en": "Generate SVG scenes, Lottie JSON, and storyboards at zero cost.",
            "connected": True,
            "kind": "launcher",
            "action_label_ar": "فتح الاستوديو",
            "action_label_en": "Open Studio",
        },
        {
            "id": "code_sandbox",
            "category": "builtin",
            "name_ar": "صندوق بايثون المعزول (/run)",
            "name_en": "Safe Python Sandbox",
            "desc_ar": "تنفيذ أكواد Python بأمان داخل بيئة معزولة بمهلة زمنية.",
            "desc_en": "Run Python snippets safely in an AST-checked isolated sandbox.",
            "connected": True,
            "kind": "command",
            "command": "/run print('Hello from Yemen AI!')",
            "action_label_ar": "تجربة /run",
            "action_label_en": "Try /run",
        },
        {
            "id": "data_explorer",
            "category": "builtin",
            "name_ar": "محلل البيانات والرسوم (/data)",
            "name_en": "Data Explorer",
            "desc_ar": "تحليل بيانات CSV/JSON وتوليد مخططات SVG إحصائية فورية.",
            "desc_en": "Analyze CSV/JSON datasets and generate instant SVG charts.",
            "connected": True,
            "kind": "command",
            "command": "/data city,users\nSanaa,120\nAden,95\nTaiz,80",
            "action_label_ar": "تجربة /data",
            "action_label_en": "Try /data",
        },
        {
            "id": "mini_app_builder",
            "category": "builtin",
            "name_ar": "منشئ التطبيقات الفوري (/build)",
            "name_en": "Mini App Builder",
            "desc_ar": "بناء صفحة ويب أو أداة HTML5 متجاوبة وجاهزة للمعاينة فوراً.",
            "desc_en": "Generate a responsive HTML5 mini-app or landing page instantly.",
            "connected": True,
            "kind": "command",
            "command": "/build لوحة متابعة مهام ذكية",
            "action_label_ar": "تجربة /build",
            "action_label_en": "Try /build",
        },
    ]


def connect_external_plugin(
    owner: str,
    plugin_id: str,
    *,
    project_name: str = "",
    endpoint: str = "",
    token: str = "",
) -> dict[str, Any]:
    pid = (plugin_id or "").strip().lower()
    if pid not in EXTERNAL_CONNECTOR_IDS:
        raise ValueError(f"Unsupported external plugin: {plugin_id}")
    clean_token = (token or "").strip()
    if len(clean_token) < 10:
        raise ValueError("A real provider authorization token (at least 10 characters) is required.")
    cfg = {
        "project_name": (project_name or "").strip()[:120],
        "endpoint": (endpoint or "").strip()[:300],
        "token_masked": _mask_secret(clean_token),
    }
    now = _now_iso()
    with connect() as conn:
        _ensure_schema(conn)
        conn.execute(
            """
            INSERT INTO yai_user_plugins (owner, plugin_id, config_json, connected, updated_at)
            VALUES (?, ?, ?, 1, ?)
            ON CONFLICT(owner, plugin_id) DO UPDATE SET
                config_json = excluded.config_json,
                connected = 1,
                updated_at = excluded.updated_at
            """,
            (owner, pid, json.dumps(cfg, ensure_ascii=False), now),
        )
        conn.commit()
    return {"plugin_id": pid, "connected": True, "updated_at": now, **cfg}


def disconnect_external_plugin(owner: str, plugin_id: str) -> bool:
    pid = (plugin_id or "").strip().lower()
    with connect() as conn:
        _ensure_schema(conn)
        cur = conn.execute(
            "DELETE FROM yai_user_plugins WHERE owner = ? AND plugin_id = ?",
            (owner, pid),
        )
        conn.commit()
        return cur.rowcount > 0
