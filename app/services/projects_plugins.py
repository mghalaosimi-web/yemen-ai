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


CATEGORIZED_PLUGINS_DATA: list[tuple[str, str, str, str, str, str, str, str]] = [
    # (id, category, category_ar, name_ar, name_en, desc_ar, icon_slug, auth_url)
    # ── 1. البرمجة والتطوير (programming) ──
    ("gitlab", "programming", "البرمجة", "GitLab", "GitLab", "فحص وإدارة مستودعات GitLab وطلبات الدمج.", "gitlab", "https://gitlab.com/-/user_settings/personal_access_tokens"),
    ("bitbucket", "programming", "البرمجة", "Bitbucket", "Bitbucket", "ربط مستودعات Bitbucket ومتابعة الفروع.", "bitbucket", "https://bitbucket.org/account/settings/app-passwords/"),
    ("dockerhub", "programming", "البرمجة", "Docker Hub", "Docker Hub", "إدارة صور الحاويات والنشر.", "docker", "https://hub.docker.com/settings/security"),
    ("postman", "programming", "البرمجة", "Postman", "Postman", "مجموعات واختبارات واجهات API.", "postman", "https://web.postman.co/settings/me/api-keys"),
    ("linear", "programming", "البرمجة", "Linear", "Linear", "إدارة المهام وتتبع الأعطال البرمجية.", "linear", "https://linear.app/settings/api"),
    ("jira", "programming", "البرمجة", "Jira", "Jira", "متابعة مهام الفرق البرمجية.", "jira", "https://id.atlassian.com/manage-profile/security/api-tokens"),
    ("npm", "programming", "البرمجة", "npm Registry", "npm", "إدارة حزم JavaScript وNode.js.", "npm", "https://www.npmjs.com/settings/tokens"),
    ("pypi", "programming", "البرمجة", "PyPI", "PyPI", "إدارة ونشر حزم بايثون.", "pypi", "https://pypi.org/manage/account/token/"),
    ("github_actions", "programming", "البرمجة", "GitHub Actions", "GitHub Actions", "مراقبة خطوط CI/CD والتشغيل التلقائي.", "githubactions", "https://github.com/settings/tokens"),
    ("circleci", "programming", "البرمجة", "CircleCI", "CircleCI", "أتمتة الاختبارات والبناء المستمر.", "circleci", "https://app.circleci.com/settings/user/tokens"),
    ("jenkins", "programming", "البرمجة", "Jenkins", "Jenkins", "ربط خوادم البناء والأتمتة.", "jenkins", "https://www.jenkins.io/doc/"),
    ("kubernetes", "programming", "البرمجة", "Kubernetes", "Kubernetes", "إدارة العناقيد والحاويات.", "kubernetes", "https://kubernetes.io/docs/reference/access-authn-authz/"),
    ("terraform", "programming", "البرمجة", "Terraform Cloud", "Terraform", "البنية التحتية ككود (IaC).", "terraform", "https://app.terraform.io/app/settings/tokens"),
    ("sonarqube", "programming", "البرمجة", "SonarQube", "SonarQube", "فحص جودة الكود واكتشاف الأخطاء.", "sonarqube", "https://docs.sonarsource.com/"),
    ("replit", "programming", "البرمجة", "Replit", "Replit", "بيئات التطوير السحابية السريعة.", "replit", "https://replit.com/account"),
    ("codesandbox", "programming", "البرمجة", "CodeSandbox", "CodeSandbox", "بيئات معاينة وتطوير الويب.", "codesandbox", "https://codesandbox.io/dashboard"),
    ("stackblitz", "programming", "البرمجة", "StackBlitz", "StackBlitz", "تشغيل مشاريع الويب في المتصفح.", "stackblitz", "https://stackblitz.com/"),
    ("graphql", "programming", "البرمجة", "Apollo GraphQL", "GraphQL", "استعلامات ومخططات GraphQL.", "apollographql", "https://studio.apollographql.com/user-settings/api-keys"),
    ("swagger", "programming", "البرمجة", "Swagger / OpenAPI", "Swagger", "توثيق واختبار واجهات REST.", "swagger", "https://app.swaggerhub.com/settings/apiKey"),
    ("gitkraken", "programming", "البرمجة", "GitKraken", "GitKraken", "إدارة تدفقات Git والفرق.", "gitkraken", "https://app.gitkraken.com/"),
    ("ansible", "programming", "البرمجة", "Ansible", "Ansible", "أتمتة إعداد الخوادم.", "ansible", "https://docs.ansible.com/"),
    ("helm", "programming", "البرمجة", "Helm", "Helm", "حزم ونشر تطبيقات Kubernetes.", "helm", "https://helm.sh/"),

    # ── 2. التصميم والوسائط (design) ──
    ("figma", "design", "التصميم", "Figma", "Figma", "الوصول إلى ملفات التصميم والواجهات.", "figma", "https://www.figma.com/developers/api#access-tokens"),
    ("canva", "design", "التصميم", "Canva", "Canva", "ربط التصاميم والقوالب الإبداعية.", "canva", "https://www.canva.com/developers/"),
    ("framer", "design", "التصميم", "Framer", "Framer", "تصميم ونشر المواقع التفاعلية.", "framer", "https://www.framer.com/developers/"),
    ("webflow", "design", "التصميم", "Webflow", "Webflow", "ربط مواقع ومجموعات Webflow.", "webflow", "https://developers.webflow.com/"),
    ("dribbble", "design", "التصميم", "Dribbble", "Dribbble", "استعراض ونشر الأعمال التصميمية.", "dribbble", "https://dribbble.com/account/applications"),
    ("behance", "design", "التصميم", "Behance", "Behance", "معرض أعمال التصميم والإبداع.", "behance", "https://www.behance.net/"),
    ("unsplash", "design", "التصميم", "Unsplash", "Unsplash", "مكتبة الصور عالية الدقة للمشاريع.", "unsplash", "https://unsplash.com/oauth/applications"),
    ("pexels", "design", "التصميم", "Pexels", "Pexels", "صور وفيديوهات مجانية للمحتوى.", "pexels", "https://www.pexels.com/api/"),
    ("lottiefiles", "design", "التصميم", "LottieFiles", "LottieFiles", "رسوم متحركة خفيفة JSON/Lottie.", "lottiefiles", "https://lottiefiles.com/"),
    ("rive", "design", "التصميم", "Rive", "Rive", "رسوم متحركة تفاعلية للواجهات.", "rive", "https://rive.app/"),
    ("blender", "design", "التصميم", "Blender Studio", "Blender", "النمذجة ثلاثية الأبعاد والرسوم.", "blender", "https://www.blender.org/"),
    ("cloudinary", "design", "التصميم", "Cloudinary", "Cloudinary", "تحسين واستضافة الصور والفيديو.", "cloudinary", "https://console.cloudinary.com/settings/api-keys"),
    ("storybook", "design", "التصميم", "Storybook", "Storybook", "توثيق ومعاينة مكونات الواجهة.", "storybook", "https://storybook.js.org/"),
    ("tailwindcss", "design", "التصميم", "Tailwind UI", "Tailwind CSS", "أنظمة التصميم السريعة.", "tailwindcss", "https://tailwindcss.com/"),
    ("sketch", "design", "التصميم", "Sketch", "Sketch", "تصميم واجهات المستخدم.", "sketch", "https://www.sketch.com/"),
    ("adobe", "design", "التصميم", "Adobe Creative Cloud", "Adobe CC", "أدوات التصميم والمونتاج.", "adobe", "https://developer.adobe.com/console"),
    ("youtube", "design", "التصميم", "YouTube Data API", "YouTube", "إدارة القنوات وتحليل الفيديو.", "youtube", "https://console.cloud.google.com/apis/library/youtube.googleapis.com"),
    ("vimeo", "design", "التصميم", "Vimeo", "Vimeo", "استضافة وبث الفيديو الاحترافي.", "vimeo", "https://developer.vimeo.com/apps"),

    # ── 3. الذكاء الاصطناعي والنماذج (ai) ──
    ("openai", "ai", "الذكاء الاصطناعي", "OpenAI", "OpenAI", "ربط مفتاح OpenAI الخاص بك.", "openai", "https://platform.openai.com/api-keys"),
    ("anthropic", "ai", "الذكاء الاصطناعي", "Anthropic Claude", "Anthropic", "ربط مفتاح Anthropic الخاص بك.", "anthropic", "https://console.anthropic.com/settings/keys"),
    ("gemini_api", "ai", "الذكاء الاصطناعي", "Google Gemini API", "Gemini", "ربط نماذج Gemini متعددة الوسائط.", "googlegemini", "https://aistudio.google.com/app/apikey"),
    ("huggingface", "ai", "الذكاء الاصطناعي", "Hugging Face", "Hugging Face", "النماذج المفتوحة ومجموعات البيانات.", "huggingface", "https://huggingface.co/settings/tokens"),
    ("openrouter", "ai", "الذكاء الاصطناعي", "OpenRouter", "OpenRouter", "بوابة النماذج المجانية والمتعددة.", "openrouter", "https://openrouter.ai/keys"),
    ("groq", "ai", "الذكاء الاصطناعي", "Groq", "Groq", "استدلال فائق السرعة للنماذج المفتوحة.", "groq", "https://console.groq.com/keys"),
    ("mistral", "ai", "الذكاء الاصطناعي", "Mistral AI", "Mistral", "ربط نماذج Mistral.", "mistralai", "https://console.mistral.ai/api-keys/"),
    ("perplexity", "ai", "الذكاء الاصطناعي", "Perplexity AI", "Perplexity", "محرك بحث واستدلال مدعوم بالمصادر.", "perplexity", "https://www.perplexity.ai/settings/api"),
    ("replicate", "ai", "الذكاء الاصطناعي", "Replicate", "Replicate", "تشغيل النماذج المفتوحة عبر API.", "replicate", "https://replicate.com/account/api-tokens"),
    ("ollama", "ai", "الذكاء الاصطناعي", "Ollama Local", "Ollama", "تشغيل النماذج محلياً على جهازك.", "ollama", "https://ollama.com/"),
    ("langchain", "ai", "الذكاء الاصطناعي", "LangSmith", "LangChain", "تتبع وتقييم سلاسل الوكلاء.", "langchain", "https://smith.langchain.com/settings"),
    ("wandb", "ai", "الذكاء الاصطناعي", "Weights & Biases", "W&B", "مراقبة تجارب وتدريب النماذج.", "weightsandbiases", "https://wandb.ai/authorize"),
    ("elevenlabs", "ai", "الذكاء الاصطناعي", "ElevenLabs", "ElevenLabs", "توليد الأصوات الطبيعية والنطق.", "elevenlabs", "https://elevenlabs.io/app/settings/api-keys"),
    ("nvidia", "ai", "الذكاء الاصطناعي", "NVIDIA NIM", "NVIDIA", "واجهات استدلال NVIDIA السريعة.", "nvidia", "https://build.nvidia.com/"),
    ("kaggle", "ai", "الذكاء الاصطناعي", "Kaggle", "Kaggle", "مجموعات البيانات والمسابقات.", "kaggle", "https://www.kaggle.com/settings/account"),

    # ── 4. الاستضافة والنشر (deploy) ──
    ("netlify", "deploy", "الاستضافة والنشر", "Netlify", "Netlify", "نشر المواقع الساكنة وتطبيقات الويب.", "netlify", "https://app.netlify.com/user/applications"),
    ("railway", "deploy", "الاستضافة والنشر", "Railway", "Railway", "نشر الخدمات وقواعد البيانات بسهولة.", "railway", "https://railway.app/account/tokens"),
    ("flyio", "deploy", "الاستضافة والنشر", "Fly.io", "Fly.io", "تشغيل الحاويات بالقرب من المستخدمين.", "flydotio", "https://fly.io/user/personal_access_tokens"),
    ("aws", "deploy", "الاستضافة والنشر", "AWS", "AWS", "إدارة خدمات أمازون السحابية.", "amazonwebservices", "https://console.aws.amazon.com/iam/"),
    ("gcp", "deploy", "الاستضافة والنشر", "Google Cloud", "Google Cloud", "إدارة مشاريع وخدمات GCP.", "googlecloud", "https://console.cloud.google.com/apis/credentials"),
    ("azure", "deploy", "الاستضافة والنشر", "Microsoft Azure", "Azure", "إدارة موارد وخدمات Azure.", "microsoftazure", "https://portal.azure.com/"),
    ("digitalocean", "deploy", "الاستضافة والنشر", "DigitalOcean", "DigitalOcean", "إدارة الخوادم والتطبيقات السحابية.", "digitalocean", "https://cloud.digitalocean.com/account/api/tokens"),
    ("heroku", "deploy", "الاستضافة والنشر", "Heroku", "Heroku", "نشر تطبيقات الويب والخدمات.", "heroku", "https://dashboard.heroku.com/account"),
    ("hetzner", "deploy", "الاستضافة والنشر", "Hetzner Cloud", "Hetzner", "خوادم سحابية عالية الكفاءة.", "hetzner", "https://console.hetzner.cloud/"),
    ("linode", "deploy", "الاستضافة والنشر", "Akamai / Linode", "Linode", "بنية سحابية واستضافة خوادم.", "linode", "https://cloud.linode.com/profile/tokens"),

    # ── 5. التخزين وقواعد البيانات (storage) ──
    ("neon", "storage", "التخزين والبيانات", "Neon PostgreSQL", "Neon", "قاعدة بيانات Serverless PostgreSQL.", "neon", "https://console.neon.tech/app/settings/api-keys"),
    ("turso", "storage", "التخزين والبيانات", "Turso (libSQL)", "Turso", "قاعدة بيانات الحافة للمستخدمين.", "turso", "https://app.turso.tech/"),
    ("firebase", "storage", "التخزين والبيانات", "Firebase", "Firebase", "مصادقة، Firestore، وHosting.", "firebase", "https://console.firebase.google.com/"),
    ("mongodb", "storage", "التخزين والبيانات", "MongoDB Atlas", "MongoDB", "قاعدة بيانات مستندات سحابية.", "mongodb", "https://cloud.mongodb.com/"),
    ("planetscale", "storage", "التخزين والبيانات", "PlanetScale", "PlanetScale", "قاعدة بيانات MySQL سحابية.", "planetscale", "https://app.planetscale.com/"),
    ("upstash", "storage", "التخزين والبيانات", "Upstash Redis", "Upstash", "ذاكرة Redis سريعة بلا خادم.", "upstash", "https://console.upstash.com/"),
    ("cockroachdb", "storage", "التخزين والبيانات", "CockroachDB", "CockroachDB", "قاعدة بيانات SQL موزعة.", "cockroachlabs", "https://cockroachlabs.cloud/"),
    ("dropbox", "storage", "التخزين والبيانات", "Dropbox", "Dropbox", "استيراد ومزامنة الملفات السحابية.", "dropbox", "https://www.dropbox.com/developers/apps"),
    ("box", "storage", "التخزين والبيانات", "Box", "Box", "تخزين ومشاركة ملفات المؤسسات.", "box", "https://app.box.com/developers/console"),
    ("backblaze", "storage", "التخزين والبيانات", "Backblaze B2", "Backblaze", "تخزين كائنات منخفض التكلفة.", "backblaze", "https://secure.backblaze.com/app_keys.htm"),
    ("elasticsearch", "storage", "التخزين والبيانات", "Elasticsearch", "Elasticsearch", "محرك بحث وفهرسة النصوص.", "elasticsearch", "https://cloud.elastic.co/"),
    ("snowflake", "storage", "التخزين والبيانات", "Snowflake", "Snowflake", "مستودع بيانات تحليلي.", "snowflake", "https://app.snowflake.com/"),

    # ── 6. الأمن السيبراني (security) ──
    ("snyk", "security", "الأمن السيبراني", "Snyk", "Snyk", "فحص ثغرات الاعتماديات والحاويات.", "snyk", "https://app.snyk.io/account"),
    ("virustotal", "security", "الأمن السيبراني", "VirusTotal", "VirusTotal", "فحص الروابط والملفات المشبوهة.", "virustotal", "https://www.virustotal.com/gui/my-apikey"),
    ("shodan", "security", "الأمن السيبراني", "Shodan", "Shodan", "استخبارات الأصول والمنافذ المكشوفة.", "shodan", "https://account.shodan.io/"),
    ("auth0", "security", "الأمن السيبراني", "Auth0", "Auth0", "إدارة الهوية والمصادقة.", "auth0", "https://manage.auth0.com/"),
    ("okta", "security", "الأمن السيبراني", "Okta", "Okta", "تسجيل الدخول الموحد للمؤسسات.", "okta", "https://developer.okta.com/"),
    ("vault", "security", "الأمن السيبراني", "HashiCorp Vault", "Vault", "إدارة الأسرار والمفاتيح.", "vault", "https://developer.hashicorp.com/vault"),
    ("1password", "security", "الأمن السيبراني", "1Password Connect", "1Password", "خزنة الأسرار والوصول الآمن.", "1password", "https://1password.com/"),
    ("owasp", "security", "الأمن السيبراني", "OWASP ZAP", "OWASP", "اختبار أمان تطبيقات الويب.", "owasp", "https://www.zaproxy.org/"),

    # ── 7. الإنتاجية والتجارة (productivity) ──
    ("slack", "productivity", "الإنتاجية والتجارة", "Slack", "Slack", "إرسال التنبيهات والتقارير لقنوات Slack.", "slack", "https://api.slack.com/apps"),
    ("discord", "productivity", "الإنتاجية والتجارة", "Discord", "Discord", "ربط بوت أو Webhook في Discord.", "discord", "https://discord.com/developers/applications"),
    ("telegram", "productivity", "الإنتاجية والتجارة", "Telegram Bot", "Telegram", "إشعارات وتفاعل عبر بوت تيليجرام.", "telegram", "https://t.me/BotFather"),
    ("notion", "productivity", "الإنتاجية والتجارة", "Notion", "Notion", "مزامنة الملاحظات وصفحات العمل.", "notion", "https://www.notion.so/profile/integrations"),
    ("trello", "productivity", "الإنتاجية والتجارة", "Trello", "Trello", "إدارة اللوحات والمهام اليومية.", "trello", "https://trello.com/power-ups/admin"),
    ("asana", "productivity", "الإنتاجية والتجارة", "Asana", "Asana", "متابعة المشاريع والفرق.", "asana", "https://app.asana.com/0/my-apps"),
    ("clickup", "productivity", "الإنتاجية والتجارة", "ClickUp", "ClickUp", "إدارة المهام والوثائق.", "clickup", "https://app.clickup.com/settings/apps"),
    ("airtable", "productivity", "الإنتاجية والتجارة", "Airtable", "Airtable", "جداول بيانات ذكية للمشاريع.", "airtable", "https://airtable.com/create/tokens"),
    ("coda", "productivity", "الإنتاجية والتجارة", "Coda", "Coda", "مستندات وتطبيقات عمل تفاعلية.", "coda", "https://coda.io/account"),
    ("confluence", "productivity", "الإنتاجية والتجارة", "Confluence", "Confluence", "قواعد المعرفة والوثائق الهندسية.", "confluence", "https://id.atlassian.com/manage-profile/security/api-tokens"),
    ("stripe", "productivity", "الإنتاجية والتجارة", "Stripe", "Stripe", "متابعة المدفوعات والاشتراكات.", "stripe", "https://dashboard.stripe.com/apikeys"),
    ("paypal", "productivity", "الإنتاجية والتجارة", "PayPal", "PayPal", "ربط بوابة الدفع والفواتير.", "paypal", "https://developer.paypal.com/dashboard/"),
    ("shopify", "productivity", "الإنتاجية والتجارة", "Shopify", "Shopify", "إدارة المتاجر والطلبات.", "shopify", "https://partners.shopify.com/"),
    ("twilio", "productivity", "الإنتاجية والتجارة", "Twilio", "Twilio", "رسائل SMS والتحقق الهاتفي.", "twilio", "https://console.twilio.com/"),
    ("resend", "productivity", "الإنتاجية والتجارة", "Resend", "Resend", "إرسال البريد الإلكتروني للمطورين.", "resend", "https://resend.com/api-keys"),
    ("hubspot", "productivity", "الإنتاجية والتجارة", "HubSpot", "HubSpot", "إدارة العملاء والمبيعات.", "hubspot", "https://app.hubspot.com/"),
    ("zendesk", "productivity", "الإنتاجية والتجارة", "Zendesk", "Zendesk", "إدارة تذاكر الدعم الفني.", "zendesk", "https://developer.zendesk.com/"),

    # ── 8. التحليلات والمراقبة (analytics) ──
    ("sentry", "analytics", "التحليلات والمراقبة", "Sentry", "Sentry", "رصد الأخطاء وتتبع الأعطال البرمجية.", "sentry", "https://sentry.io/settings/account/api/auth-tokens/"),
    ("datadog", "analytics", "التحليلات والمراقبة", "Datadog", "Datadog", "مراقبة الأداء والسجلات الحية.", "datadog", "https://app.datadoghq.com/organization-settings/api-keys"),
    ("posthog", "analytics", "التحليلات والمراقبة", "PostHog", "PostHog", "تحليلات المنتج واستخدام الميزات.", "posthog", "https://app.posthog.com/settings/user-api-keys"),
    ("grafana", "analytics", "التحليلات والمراقبة", "Grafana", "Grafana", "لوحات المراقبة والرسوم الحية.", "grafana", "https://grafana.com/"),
    ("prometheus", "analytics", "التحليلات والمراقبة", "Prometheus", "Prometheus", "جمع مقاييس الخوادم.", "prometheus", "https://prometheus.io/"),
    ("mixpanel", "analytics", "التحليلات والمراقبة", "Mixpanel", "Mixpanel", "تحليل سلوك المستخدمين.", "mixpanel", "https://mixpanel.com/"),
    ("googleanalytics", "analytics", "التحليلات والمراقبة", "Google Analytics", "Google Analytics", "إحصائيات الزيارات والتحويل.", "googleanalytics", "https://analytics.google.com/"),
    ("newrelic", "analytics", "التحليلات والمراقبة", "New Relic", "New Relic", "تتبع أداء التطبيقات APM.", "newrelic", "https://one.newrelic.com/api-keys"),
]

EXTERNAL_CONNECTOR_IDS = {
    "vercel", "render", "cloudflare", "supabase", "custom_webhook",
    *[item[0] for item in CATEGORIZED_PLUGINS_DATA],
}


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
            "category_ar": "التخزين والبيانات",
            "name_ar": "Google Drive (جوجل درايف)",
            "name_en": "Google Drive",
            "desc_ar": "حفظ ومزامنة المحادثات والمشاريع والملفات في حسابك الخاص على Google Drive.",
            "desc_en": "Sync chats, projects, and files directly to your personal Google Drive.",
            "icon_url": "https://cdn.simpleicons.org/googledrive",
            "connected": gdrive_connected,
            "kind": "oauth",
            "action_label_ar": "مزامنة الآن" if gdrive_connected else "ربط جوجل درايف",
            "action_label_en": "Sync Now" if gdrive_connected else "Connect Google Drive",
        },
        {
            "id": "github",
            "category": "programming",
            "category_ar": "البرمجة",
            "name_ar": "GitHub (مستودعات الكود)",
            "name_en": "GitHub Repositories",
            "desc_ar": "تصفح المستودعات، قراءة الملفات، التطوير بالذكاء الاصطناعي، وإنشاء ودمج PRs.",
            "desc_en": "Browse repos, edit code with AI, push branches, and merge pull requests.",
            "icon_url": "https://cdn.simpleicons.org/github",
            "connected": github_connected,
            "kind": "workspace",
            "action_label_ar": "فتح مدير GitHub",
            "action_label_en": "Open GitHub Hub",
        },
        {
            "id": "vercel",
            "category": "deploy",
            "category_ar": "الاستضافة والنشر",
            "name_ar": "Vercel (النشر السحابي)",
            "name_en": "Vercel",
            "desc_ar": "ربط مشاريع Vercel لمعاينة الروابط ومتابعة النشر التلقائي للواجهات.",
            "desc_en": "Connect Vercel projects for preview URLs and frontend deployments.",
            "icon_url": "https://cdn.simpleicons.org/vercel",
            "kind": "token_form",
            "fields": ["project_name", "endpoint", "token"],
            **_ext_status("vercel"),
        },
        {
            "id": "render",
            "category": "deploy",
            "category_ar": "الاستضافة والنشر",
            "name_ar": "Render (استضافة الخوادم)",
            "name_en": "Render",
            "desc_ar": "ربط خدمات Render API لمتابعة حالة النشر والخدمات الخلفية.",
            "desc_en": "Connect Render services to monitor backend deployments and health.",
            "icon_url": "https://cdn.simpleicons.org/render",
            "kind": "token_form",
            "fields": ["project_name", "endpoint", "token"],
            **_ext_status("render"),
        },
        {
            "id": "cloudflare",
            "category": "deploy",
            "category_ar": "الاستضافة والنشر",
            "name_ar": "Cloudflare Workers & Pages",
            "name_en": "Cloudflare",
            "desc_ar": "ربط بيئة Cloudflare لنشر Workers وPages وإدارة الحافة.",
            "desc_en": "Connect Cloudflare account for Workers, Pages, and edge deployments.",
            "icon_url": "https://cdn.simpleicons.org/cloudflare",
            "kind": "token_form",
            "fields": ["project_name", "endpoint", "token"],
            **_ext_status("cloudflare"),
        },
        {
            "id": "supabase",
            "category": "storage",
            "category_ar": "التخزين والبيانات",
            "name_ar": "Supabase / PostgreSQL",
            "name_en": "Supabase",
            "desc_ar": "ربط قاعدة بيانات Supabase ومصادقة المشاريع الخارجية.",
            "desc_en": "Connect Supabase project URL and API key for external DB workflows.",
            "icon_url": "https://cdn.simpleicons.org/supabase",
            "kind": "token_form",
            "fields": ["project_name", "endpoint", "token"],
            **_ext_status("supabase"),
        },
        {
            "id": "cyber_defense",
            "category": "builtin",
            "category_ar": "أدوات المنصة",
            "name_ar": "Yemen AI Cyber Defense",
            "name_en": "Cyber Defense",
            "desc_ar": "فحص الثغرات، تحليل السجلات، مختبرات OWASP، ومركز استخبارات التهديدات.",
            "desc_en": "SAST, SOC log analysis, OWASP labs, and CVE/MITRE threat intelligence.",
            "icon_url": "https://cdn.simpleicons.org/owasp",
            "connected": True,
            "kind": "launcher",
            "action_label_ar": "فتح مركز الأمن",
            "action_label_en": "Open Cyber Center",
        },
        {
            "id": "animation_studio",
            "category": "builtin",
            "category_ar": "أدوات المنصة",
            "name_ar": "استوديو الرسوم المتحركة",
            "name_en": "Animation Studio",
            "desc_ar": "إنشاء مشاهد SVG وLottie وقصص مصورة من المحادثة مجاناً.",
            "desc_en": "Generate SVG scenes, Lottie JSON, and storyboards at zero cost.",
            "icon_url": "https://cdn.simpleicons.org/lottiefiles",
            "connected": True,
            "kind": "launcher",
            "action_label_ar": "فتح الاستوديو",
            "action_label_en": "Open Studio",
        },
        {
            "id": "code_sandbox",
            "category": "builtin",
            "category_ar": "أدوات المنصة",
            "name_ar": "صندوق بايثون المعزول (/run)",
            "name_en": "Safe Python Sandbox",
            "desc_ar": "تنفيذ أكواد Python بأمان داخل بيئة معزولة بمهلة زمنية.",
            "desc_en": "Run Python snippets safely in an AST-checked isolated sandbox.",
            "icon_url": "https://cdn.simpleicons.org/python",
            "connected": True,
            "kind": "command",
            "command": "/run print('Hello from Yemen AI!')",
            "action_label_ar": "تجربة /run",
            "action_label_en": "Try /run",
        },
        {
            "id": "data_explorer",
            "category": "builtin",
            "category_ar": "أدوات المنصة",
            "name_ar": "محلل البيانات والرسوم (/data)",
            "name_en": "Data Explorer",
            "desc_ar": "تحليل بيانات CSV/JSON وتوليد مخططات SVG إحصائية فورية.",
            "desc_en": "Analyze CSV/JSON datasets and generate instant SVG charts.",
            "icon_url": "https://cdn.simpleicons.org/plotly",
            "connected": True,
            "kind": "command",
            "command": "/data city,users\nSanaa,120\nAden,95\nTaiz,80",
            "action_label_ar": "تجربة /data",
            "action_label_en": "Try /data",
        },
        {
            "id": "mini_app_builder",
            "category": "builtin",
            "category_ar": "أدوات المنصة",
            "name_ar": "منشئ التطبيقات الفوري (/build)",
            "name_en": "Mini App Builder",
            "desc_ar": "بناء صفحة ويب أو أداة HTML5 متجاوبة وجاهزة للمعاينة فوراً.",
            "desc_en": "Generate a responsive HTML5 mini-app or landing page instantly.",
            "icon_url": "https://cdn.simpleicons.org/html5",
            "connected": True,
            "kind": "command",
            "command": "/build لوحة متابعة مهام ذكية",
            "action_label_ar": "تجربة /build",
            "action_label_en": "Try /build",
        },
        *[
            {
                "id": bid,
                "category": "builtin",
                "category_ar": "أدوات المنصة",
                "name_ar": bname_ar,
                "name_en": bname_en,
                "desc_ar": bdesc,
                "desc_en": bdesc_en,
                "icon_url": f"https://cdn.simpleicons.org/{bicon}",
                "connected": True,
                "kind": "command",
                "command": bcmd,
                "action_label_ar": "تشغيل الآن",
                "action_label_en": "Run Now",
            }
            for bid, bname_ar, bname_en, bdesc, bdesc_en, bcmd, bicon in [
                ("deep_research", "البحث العميق (/research)", "Deep Research", "بحث ومقارنة مع استشهادات ومصادر.", "Grounded multi-source research.", "/research أساسيات أمان FastAPI", "arxiv"),
                ("cyber_headers", "فحص ترويسات HTTP", "HTTP Security Headers", "تحليل CSP وHSTS وX-Frame-Options.", "Inspect HTTP security headers.", "/tool headers https://example.com", "cloudflare"),
                ("cyber_tls", "فحص شهادة TLS/SSL", "TLS/SSL Inspector", "التحقق من صلاحية الشهادة وإعدادات TLS.", "Inspect TLS certificate.", "/tool ssl example.com", "letsencrypt"),
                ("cyber_dns", "فحص DNS وSPF/DMARC", "DNS & Email Auth", "فحص سجلات DNS وحماية البريد.", "Inspect DNS records.", "/tool dns example.com", "cloudflare"),
                ("cyber_sast", "فحص كود Python (SAST)", "Python SAST", "تحليل أمني ثابت للكود عبر Ruff + AST.", "Static analysis for Python.", "/cyber", "python"),
                ("cyber_osv", "فحص ثغرات الحزم (OSV/CVE)", "Dependency CVE Audit", "كشف الثغرات المعروفة في الاعتماديات.", "Scan dependencies via OSV.", "/cyber", "dependabot"),
                ("cyber_logs", "محلل سجلات SOC", "SOC Log Analyzer", "كشف محاولات الاختراق وبناء الخط الزمني.", "Analyze auth/system logs.", "/cyber", "elastic"),
                ("cyber_ioc", "فاحص مؤشرات الاختراق (IOC)", "IOC & Hash Checker", "تحليل IP / Domain / URL / Hash.", "Analyze IOC indicators.", "/cyber", "virustotal"),
                ("cyber_jwt", "محلل رموز JWT", "JWT Inspector", "فك وفحص بنية JWT وصلاحيتها محلياً.", "Decode and audit JWT tokens.", "/cyber", "jsonwebtokens"),
                ("cyber_password", "فاحص قوة كلمة المرور", "Password Strength", "تقييم محلي لقوة كلمات المرور دون إرسالها.", "Local password audit.", "/cyber", "bitwarden"),
                ("cyber_iac", "مدقق إعدادات السحابة (IaC)", "IaC / Cloud Auditor", "مراجعة Dockerfile وYAML وCI/CD.", "Audit IaC configs.", "/cyber", "terraform"),
                ("doc_ocr", "قارئ المستندات والـ OCR", "Document OCR", "استخراج النصوص العربية والإنجليزية من PDF/صور.", "Extract text from PDFs/images.", "لخص المستند المرفق", "adobeacrobatreader"),
                ("math_calc", "الحاسبة الرياضية العلمية", "Scientific Calculator", "حساب المعادلات والتحويلات بدقة.", "Exact math calculations.", "احسب (125 * 48) / 12", "wolframmathematica"),
                ("json_tool", "محلل ومنسق JSON", "JSON Formatter", "تنسيق وفحص بنية JSON.", "Validate & format JSON.", "نسق JSON التالي", "json"),
                ("regex_tool", "مختبر التعبيرات النمطية Regex", "Regex Tester", "كتابة واختبار أنماط Regex.", "Build and test regex.", "اكتب Regex للتحقق من البريد الإلكتروني", "regex"),
                ("encoder_tool", "أداة الترميز (Base64/URL/Hex)", "Encoder / Decoder", "تحويل Base64 وURL وHex بأمان.", "Encode/decode safely.", "حوّل النص إلى Base64", "binary"),
                ("seo_tool", "مدقق SEO وMeta Tags", "SEO & Meta Audit", "فحص العناوين والوصف وOpenGraph.", "Audit page SEO metadata.", "/tool seo https://example.com", "googlesearchconsole"),
                ("watcher_tool", "المراقبات الذكية (Watchers)", "Smart Watchers", "مراقبة الصفحات والتنبيه عند التغيير.", "Track page/URL changes.", "اعرض المراقبات الحالية", "prometheus"),
            ]
        ],
        *[
            {
                "id": eid,
                "category": ecat,
                "category_ar": ecat_ar,
                "name_ar": ename_ar,
                "name_en": ename_en,
                "desc_ar": edesc,
                "desc_en": edesc,
                "icon_slug": eicon,
                "icon_url": f"https://cdn.simpleicons.org/{eicon}",
                "connected": bool(saved.get(eid, {}).get("connected")),
                "kind": "oauth_or_token",
                "auth_url": eurl,
                "token_masked": saved.get(eid, {}).get("token_masked", ""),
                "endpoint": saved.get(eid, {}).get("endpoint", ""),
            }
            for eid, ecat, ecat_ar, ename_ar, ename_en, edesc, eicon, eurl in CATEGORIZED_PLUGINS_DATA
        ],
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
