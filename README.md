<p align="center">
  <img src="docs/brand/mghal-ecosystem-cover.svg" alt="Yemen AI — M.GH.AL Ecosystem" width="100%" />
</p>

<h1 align="center">Yemen AI</h1>
<p align="center"><strong>Bilingual Arabic/English AI, knowledge retrieval and document intelligence platform</strong></p>
<p align="center">
  <img src="https://img.shields.io/badge/Status-In%20Development-315A85?style=flat-square" alt="In Development" />
  <img src="https://img.shields.io/badge/Runtime%20version-10.2.0-172B4D?style=flat-square" alt="Runtime version 10.2.0" />
  <img src="https://img.shields.io/badge/Python-3.13-315A85?style=flat-square" alt="Python 3.13 Docker base" />
  <img src="https://img.shields.io/badge/FastAPI-%3E%3D0.115-315A85?style=flat-square" alt="FastAPI 0.115 or later" />
  <img src="https://img.shields.io/badge/License-MIT-B69A62?style=flat-square" alt="MIT License" />
</p>

> **Delivery target: 2027-10-10.** This is the target date set by the project owner, not a guarantee of completion or production release. Yemen AI remains in development.

## Owner's Declaration / إقرار المالك

**العربية:** أنا، محمد غالب العصيمي، أعددت هذا التوثيق واعتمدت ما ورد فيه بصفتي مالك هذه المشاريع. أتحمل المسؤولية عن المعلومات والأوصاف وحالات التنفيذ التي أقرّها هنا، وعن تصحيحها عند تغير واقع المشاريع. أميز في هذا المستند بين ما يظهر في ملفات المصدر، وما تم التحقق منه تشغيلياً، وما لا يزال بحاجة إلى اختبار؛ ولا أعدّ وجود الكود وحده دليلاً على نجاح التشغيل أو الجاهزية للإنتاج.

**English:** I, Mohammed Ghaleb Alaosimi, authored and approved this documentation as the owner of these projects. I take responsibility for the information, descriptions, and implementation statuses stated here, and for correcting them as the projects evolve. This document distinguishes source-level implementation from operationally verified behavior and items that still require testing; the presence of code alone is not presented as proof of successful operation or production readiness.


## Project identity

| Field | Value |
|---|---|
| Product | Yemen AI |
| Category | Bilingual AI assistant, RAG and document knowledge platform |
| Status | IN DEVELOPMENT |
| Target delivery | 2027-10-10 (owner target) |
| Runtime version in source | 10.2.0 (`app/core/version.py`) |
| Default branch | `main` |
| License | MIT |
| Ecosystem | M.GH.AL |

## Overview

Yemen AI is a Python/FastAPI application intended to provide Arabic/English conversational assistance over locally managed knowledge and documents. The current repository combines a local AI-provider abstraction, document ingestion, retrieval and reranking, conversation memory, a knowledge graph, training/ingestion endpoints, model configuration, and role-gated portals.

I do not present Yemen AI as a finished product. I classify each capability below according to the implementation visible in the repository and the runtime evidence explicitly stated in this document.

## Purpose and target users

The platform aims to make local and organization-managed knowledge more accessible through bilingual natural-language interaction, document search, source-aware responses, and controlled knowledge administration.

Target roles defined in the application include platform administrators, developers, trainers, and end users. The actual deployment and access policies must be configured and tested before production use.

## Feature status

| Capability | Classification | Evidence / boundary |
|---|---|---|
| FastAPI application and REST routers | **Verified in source** | `app/main.py` and `backend/api/*` |
| Provider selection: echo, Ollama, OpenAI-compatible | **Implemented — Needs Verification** | Environment/config and model-control routes; provider credentials/runtime not exercised |
| Local document ingestion and seed knowledge | **Implemented — Needs Verification** | Startup importer and ingestion endpoint |
| Hybrid retrieval (local candidate store + lexical scoring + reranking) | **Verified in source** | `backend/rag/service.py` |
| Arabic normalization and query expansion | **Verified in source** | Intelligence service and RAG service imports |
| Conversation history and memory ranking/decay | **Verified in source** | SQLite data layer and memory service |
| Knowledge graph endpoints | **Verified in source** | `backend/api/graph.py` |
| Bilingual response policy and UI parity | **Implemented — Needs Verification** | Language-related modules exist; full Arabic/English UX needs end-to-end QA |
| Current passing-test total | **Not claimed** | No current test result is asserted in this document |
| Production security and multi-user isolation | **In Progress / Needs Remediation** | Confirmed credential-seeding and password-hashing concerns are recorded in the technical review |
| External vector database or managed embedding service | **Not established** | The inspected RAG store is a local JSON-backed store; do not imply a managed vector database |

## Architecture

```mermaid
flowchart TB
  UI[Web Portals / Browser Client] --> API[FastAPI Application]
  API --> AUTH[JWT and Role Checks]
  API --> INTEL[Intelligence Service Singleton]
  INTEL --> PROVIDER[AI Provider Factory]
  PROVIDER --> ECHO[Offline Echo]
  PROVIDER --> OLLAMA[Local Ollama]
  PROVIDER --> OPENAI[OpenAI-compatible Endpoint]
  INTEL --> RAG[Hybrid RAG Pipeline]
  RAG --> STORE[(Local JSON-backed Knowledge Store)]
  RAG --> RERANK[Candidate Reranking]
  INTEL --> MEM[Conversation and Memory Services]
  MEM --> SQLITE[(SQLite Database)]
  INTEL --> GRAPH[Knowledge Graph]
  GRAPH --> SQLITE
  API --> INGEST[Document Ingestion]
  INGEST --> STORE
```

The application imports routers for core portal/API functions, intelligence, training, model control, and graph operations. A process-wide intelligence singleton coordinates RAG, memory, graph, reasoning, language policy, and provider services.

## Technology stack

| Layer | Evidence from repository |
|---|---|
| Language/runtime | Python; Docker base image `python:3.13-slim` |
| API | FastAPI `>=0.115`, Uvicorn `>=0.30`, Pydantic `>=2.7` |
| Auth dependencies | Passlib/bcrypt and PyJWT listed; actual implementation requires hardening |
| Persistence | SQLite in `app/data/database.py` |
| Retrieval | Local JSON-backed store, hybrid lexical/semantic candidate scoring and reranking |
| Local model integration | Ollama configuration; default model configured as `llama3.2` |
| Remote model integration | OpenAI-compatible endpoint configuration |
| Document processing | pypdf, python-docx, PyMuPDF, pytesseract, Pillow |
| Containerization | Dockerfile and Docker Compose |

The requirements file uses lower-bound dependency ranges rather than a fully pinned lock set. Resolve and lock dependencies as part of release engineering.

## System workflow

1. The application initializes its SQLite schema and demo-user bootstrap.
2. Seed knowledge is imported and the intelligence service is initialized.
3. A user request reaches the FastAPI API layer and is checked against the configured authentication/role policy.
4. The intelligence service normalizes and expands the query.
5. The RAG service combines local-store candidates with lexical evidence, scores and deduplicates candidates, then reranks them.
6. Conversation history and ranked memories are made available to the response process.
7. The configured AI provider produces a response; feedback and knowledge operations are exposed through protected routes.

## Data model and storage

The inspected SQLite initialization creates tables for users, datasets, activities, knowledge, conversations, settings, API-key metadata, ingestion jobs, system events, memories, answer feedback, training runs, graph nodes/edges/sources, and versioned/personal knowledge records.

Uploaded files, exports, and the SQLite database are rooted under the configured local `data/` directory. The current implementation is therefore local-storage oriented; backup, concurrency, multi-instance sharing, and retention behavior need explicit deployment design.

## API and integrations

The application mounts routers for:
- Core portal and authentication routes.
- `/api/intelligence`: chat, memory, feedback, ingestion, audit and index operations.
- `/api/training`: training status and training execution.
- `/api/models`: provider configuration and runtime reload.
- `/api/graph`: knowledge graph overview, search and ingestion.

Provider modes exposed in configuration are `echo`, `ollama`, and `openai-compatible`. The presence of a provider adapter does not prove that a remote API key, local model, or external service is configured or reachable.

## Security and privacy

**Important:** The source review identified security findings that must be addressed before public production deployment. See [Technical Review](docs/MGHAL_ECOSYSTEM_REVIEW.md). This README intentionally does not publish demo passwords, secret values, or tokens.

At minimum:
- Remove hard-coded demo credentials and make bootstrap credentials unique and securely provisioned.
- Replace fixed-salt password hashing with a modern salted password-hashing scheme and migration plan.
- Require a strong production secret and secure cookie configuration.
- Review every API route for role enforcement and object/session ownership.
- Restrict upload types, size, storage paths, and document parsing resources.
- Keep provider keys in protected server-side configuration.
- Define backup, access logging, incident response, and data-retention policies.

## Testing and quality assurance

The repository lists `pytest` and `httpx` as dependencies. I do not claim a passing-test total because this document does not include a current test execution result or CI run tied to a specific commit.

Run the project test suite from a clean environment with:

```bash
python -m venv .venv
# Activate the environment for your shell
pip install -r requirements.txt
pytest -v
```

Record the actual test count, skipped tests, failures, coverage and commit SHA when a run is completed. Do not use a static badge as a substitute for a current run.

## Installation and local development

```bash
git clone https://github.com/mghalaosimi-web/yemen-ai.git
cd yemen-ai
python -m venv .venv
# Activate the environment for your shell
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Open `http://127.0.0.1:8000` for the local application. Docker-based execution is available through the checked-in Dockerfile and Compose file. Do not expose the local development configuration directly to the public internet.

## Deployment and operations

The repository provides a Python 3.13 Docker image and a Compose service exposing port 8000 with a local data volume. This is a deployment foundation, not evidence of a hardened production topology. Production readiness requires the security remediation, persistent protected storage, controlled network exposure, monitoring, backup/restore, dependency locking, and load testing listed in the roadmap.

## Known limitations

- SQLite and local JSON-backed retrieval are the current inspected storage approach; distributed multi-instance behavior is not established.
- RAG retrieval quality and answer grounding require a labelled evaluation dataset and repeatable benchmark.
- Model availability depends on a configured local or remote provider.
- No passing-test total is claimed without a current test result tied to a specific commit.
- Security findings in the technical review remain open until fixed in code and retested.
- The target date is a planning milestone, not a delivery guarantee.

## Roadmap to the owner target date

| Window | Focus | Exit criteria |
|---|---|---|
| Dec 2026 – Jan 2027 | Security and foundations | Secure bootstrap, password hashing, secret policy, role/ownership tests, dependency lock |
| Feb – Apr 2027 | RAG and document quality | Reproducible ingestion, retrieval evaluation set, citation/provenance checks, Arabic/English benchmark |
| May – Jun 2027 | Memory and bilingual behavior | Session isolation, memory lifecycle tests, language-policy acceptance, data export/delete controls |
| Jul – Aug 2027 | Integrations and deployment | Provider failure handling, Docker hardening, persistent storage, backup/restore and observability |
| Sep 2027 | Release candidate | Full automated suite, security review, load test, operational runbook and regression sign-off |
| By 2027-10-10 | Target delivery review | Owner acceptance against published release criteria; date remains a target, not a guarantee |

## License

MIT License. See [LICENSE](LICENSE).

---

## M.GH.AL Technology Ecosystem | منظومة M.GH.AL التقنية

**Part of the M.GH.AL Technology Ecosystem**  
**Developed and maintained by Mohammed Ghaleb Alaosimi (M.GH.AL).**

An independent project identity within the M.GH.AL technology ecosystem.

This repository represents its own product and retains its product name, purpose, and visual identity while being documented under the M.GH.AL parent identity.

### Official Developer & Contact Links | الروابط الرسمية للمطور

- **Official Portfolio:** https://mghalaosimi-web.vercel.app
- **GitHub:** https://github.com/mghalaosimi-web
- **LinkedIn:** https://www.linkedin.com/in/mohammed-alaosimi-038155443/
- **ORCID:** https://orcid.org/0009-0000-6007-3170
- **Credly:** https://www.credly.com/users/mohammed-ghaleb-al-aosimi
- **Instagram:** https://www.instagram.com/q_v94/
- **TikTok:** https://www.tiktok.com/@m.gh.al.2006

---

<p align="center"><strong>Part of the M.GH.AL Technology Ecosystem</strong></p>
<p align="center">Developed and maintained by <strong>Mohammed Ghaleb Alaosimi</strong>.</p>
<p align="center">جزء من منظومة M.GH.AL التقنية — تطوير وصيانة محمد غالب العصيمي.</p>


## Security Hardening & Verified Testing (v10.2 Hardened)

- **Environment Configuration**: Copy `.env.example` to `.env`. In production (`YEMEN_AI_ENV=production`), set a strong `YEMEN_AI_SECRET_KEY`, set `YEMEN_AI_COOKIE_SECURE=true`, and configure `YEMEN_AI_CORS_ORIGINS` if cross-origin access is required. Demo accounts are automatically disabled in production.
- **Authentication & Isolation**: Passwords use per-user 16-byte random salts (`PBKDF2-HMAC-SHA256`, 260,000 iterations), logout revokes active Bearer tokens immediately, `/api/intelligence/*` sessions are strictly scoped per user, and private chat documents are isolated from cross-user RAG and global graph retrieval.
- **Verification**: Run `pytest -q --tb=short` (verified baseline: `193 passed`). See `docs/COMPLETION_REPORT.md` for the full engineering and security audit.


---

## الخطة الموحدة لإعادة بناء الواجهات وتجربة المستخدم (Unified UI/UX Rebuild Plan)

> **مرجع التنفيذ الرسمي:** [docs/UNIFIED_UI_UX_REBUILD_PLAN.md](docs/UNIFIED_UI_UX_REBUILD_PLAN.md)  
> **Document ID:** `YAI-UI-PLAN-001` · **Version:** `1.0.0` · **Baseline date:** 2026-12-25  
> **الحالة:** خطة موحدة معتمدة كمرجع للتنفيذ؛ لا تعني أن إعادة البناء قد اكتملت.

### الهدف

إعادة هندسة واجهات Yemen AI وتجربة المستخدم بالكامل ضمن نظام موحد، مع بوابات مستقلة حسب دور المستخدم، وتغطية القدرات الموجودة في API بواجهات واضحة، ودعم حقيقي للعربية والإنجليزية وRTL/LTR، والمظهرين الفاتح والداكن، والهاتف وسطح المكتب، وإمكانية الوصول والاختبارات.

هذه ليست مهمة تجميل CSS فقط. المطلوب توحيد بنية التنقل، والصلاحيات الظاهرة في الواجهة، ونظام التصميم، وتجارب المستخدم، وربط كل شاشة بعقد API حقيقي وحالات تشغيل واضحة.

### نطاق البوابات المستهدف

1. **الدخول والحساب:** الدخول والخروج والجلسات والوصول العام وفق سياسة الخادم.
2. **بوابة الطالب والمستخدم:** الصفحة الشخصية، المحادثات، المستندات، المقررات، الدراسة والمحفوظات المدعومة.
3. **مساحة المساعد الذكي:** المحادثات، إدارة السياق والمستند النشط، المصادر الفعلية، رفع الملفات، والتصدير.
4. **بوابة التدريب والمعرفة:** مجموعات البيانات، الملفات، الفهرسة، المعرفة، التدريب، المزامنة والتقييم.
5. **بوابة الإدارة:** المستخدمون والأدوار والإعدادات والنشاطات والتدقيق والأحداث.
6. **بوابة المطور والتشغيل:** حالة الخدمات، النماذج، السجلات، التشخيص، الفهرس وشبكة المعرفة.

### طريقة التنفيذ: فريق واحد ومسارات متوازية

بعد اعتماد عقد مشترك قصير يشمل خريطة الصفحات والصلاحيات، رموز التصميم، مكونات الواجهة، استراتيجية الترجمة وملكية الملفات، تعمل المسارات التالية بالتوازي:

| المسار | المسؤولية |
|---|---|
| A — المعمارية والتكامل | خريطة الصفحات والصلاحيات، الهيكل المشترك، الدمج وضبط الاتساق |
| B — نظام التصميم وإمكانية الوصول | الألوان والخطوط والأيقونات والمكونات المشتركة |
| C — المستخدم والمساعد | بوابة المستخدم والمحادثات والمستندات وتجارب الدراسة |
| D — التدريب والمعرفة | البيانات والملفات والفهرسة والتدريب |
| E — الإدارة | الحسابات والأدوار والإعدادات والتدقيق |
| F — المطور والتشغيل | النماذج والخدمات والسجلات والتشخيص وشبكة المعرفة |
| G — ضمان الجودة | Playwright والاختبارات الوظيفية والبصرية والاستجابة والوصول |

يعمل كل مسار في فرع وملفات محددة، وتتم المراجعة والدمج عبر مسؤول التكامل. لا يجوز أن يحرر أكثر من مسار الملفات المشتركة نفسها بالتوازي أو أن يدمج مباشرة إلى `main` دون مراجعة. اكتمال المسارات منفصلة لا يعني اكتمال المشروع؛ الإنجاز هو منتج واحد متكامل.

### معايير إلزامية

- ترجمة كاملة لكل النصوص والرسائل والحالات إلى العربية والإنجليزية، وليس تغيير اتجاه الصفحة فقط.
- RTL/LTR صحيحان باستخدام خصائص CSS المنطقية.
- Light/Dark متناسقان ومحفوظان بين الصفحات.
- اختبار العرض من 320 إلى 1440 بكسل CSS.
- قوائم وأزرار مبنية وفق صلاحيات الخادم، مع بقاء الخادم مرجع التفويض النهائي.
- حالات تحميل وفراغ ونجاح وتحذير وفشل ومنع وصول واضحة.
- استهداف WCAG 2.2 AA واختبار لوحة المفاتيح والتركيز والتباين.
- استخدام Playwright لاختبار المسارات الحرجة، مع أدلة بصرية للغات والمظاهر والأحجام.
- الحفاظ على عقود API وسلامة البيانات والوظائف الحالية، وعدم حذف قدرة قبل التحقق من بديلها.
- عدم إضافة خدمات أو مكتبات أو موارد مدفوعة دون موافقة صريحة.

### حدود النطاق

تُؤجل في هذه المرحلة إضافة وربط مصادر المعرفة الخارجية ومزودي البحث أو النماذج أو أي تكاملات جديدة. كما لا تشمل الخطة تغيير منطق RAG أو التدريب أو قاعدة البيانات أو الصلاحيات الخلفية دون طلب منفصل ومراجعة موثقة. الأولوية هي إكمال الواجهات وتجربتها وربطها بالقدرات والعقود الموجودة حالياً.

### بوابات التسليم والاعتماد

1. تثبيت خط الأساس وجرد الصفحات والمسارات والصلاحيات.
2. إقرار الهيكل المشترك ونظام التصميم وعقود المكونات.
3. تنفيذ البوابات بالتوازي مع دمج مستمر.
4. ربط الشاشات بعقود API الفعلية وإغلاق فجوات التغطية.
5. اختبار وظيفي وبصري واستجابي وإمكانية الوصول وأمني وأداء.
6. تحديث README وتقرير التسليم بنتائج الاختبارات والفجوات الفعلية.

لا يُعلن اكتمال إعادة البناء حتى تنجح معايير القبول في الوثيقة المرجعية، وتُدمج جميع مسارات العمل وتُراجع. الخطة لا تفترض تاريخ إنجاز أو نسبة تقدم قبل معرفة سعة الفريق وتقدير المهام.

**الوثيقة التفصيلية الملزمة:** [Unified UI/UX Rebuild Plan](docs/UNIFIED_UI_UX_REBUILD_PLAN.md).

---

## حالة التنفيذ الحالية وخارطة الطريق (Handover Status — Dec 2026)

> هذا القسم مخصص لتوثيق الوضع الفعلي الحالي للمشروع لتسهيل استكمال العمل مع أي وكيل أو مطور لاحقاً.

### 1. النشر الحي والبنية (Production Status)
- **المنصة الحية:** `https://yemen-ai-platform.onrender.com` (Render Web Service: `yemen-ai-platform`، يعمل بـ Docker على الفرع `main` مع `autoDeploy: yes`).
- **المتغيرات الحساسة:** مخزنة في Render Environment Variables فقط (غير موجودة في Git):
  - `YEMEN_AI_ENV=production`, `YEMEN_AI_COOKIE_SECURE=true`, `YEMEN_AI_VECTOR_STORE=sqlite`
  - `AI_PROVIDER=hybrid`, `AI_API_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/`, `AI_MODEL=gemini-3.5-flash-lite`
  - `AI_API_KEY`, `YEMEN_AI_SECRET_KEY`, `YEMEN_AI_BOOTSTRAP_ADMIN_USER`, `YEMEN_AI_BOOTSTRAP_ADMIN_PASSWORD`

### 2. ما تم إنجازه ودمجه في `main`
- **الترقية الأساسية v10.2.0 (`PR #4`):** الواجهة الرسمية، إصلاحات الأمان P0/P1/P2، عزل RAG في SQLite، إبطال التوكنات، التدريب المستمر، وملفات النشر (`render.yaml`, `Dockerfile`, `.github/workflows/ci.yml`).
- **تفعيل المحرك الهجين السحابي (`5cc2069`, `b4336ea`):** إصلاح بناء مسار `/chat/completions` في `backend/ai/provider.py` وتمرير `prompt`/`system` في `HybridProvider` ليعمل بسلاسة مع Gemini/Groq.
- **وكيل البحث الخارجي المجاني (`562b64c`, `4d9c9ec`):** إضافة `backend/services/external_research.py` (`ExternalResearchAgent`) لدمج Wikipedia وOpenAlex وarXiv وCrossref وقارئ الروابط المحمي من SSRF، مع فتح الوضع الحر في `backend/services/conversation_orchestrator.py` عند عدم تفعيل مستند محدد (والالتزام الصارم بالمستند عند تفعيله).
- **المكتبات المجانية والتصدير المتعدد (`c30821f`, `31bdbe5`):** إضافة مكتبات Office/PDF/Arabic shaping/Data/BM25/Charts/QR في `requirements.txt`، وبناء `backend/services/export_service.py` مع نقطة `POST /api/export/content` لتصدير `docx`, `xlsx`, `pptx`, `pdf`, `qr`.
- **واجهة العملاء المفتوحة بنمط ChatGPT (`3d8243a`, `ad0a69e`):**
  - `GET /` يفتح مباشرة على `app/static/user.html` (واجهة محادثة متمركزة RTL مع روابط المصادر وأزرار التصدير أسفل كل رد).
  - `POST /api/chat` يدعم الزوار (`guest`) مباشرة، مع إتاحة تسجيل الدخول الاختياري عبر `GET /login` (`app/static/index.html`).

### 3. نقاط مقترحة للاستكمال مستقبلاً (Next Steps)
1. دمج `rank-bm25` و`scikit-learn` (المثبتتين في `requirements.txt`) داخل `backend/rag/service.py` لتعزيز دقة البحث المحلي.
2. إتاحة `POST /api/export/content` للزوار اختيارياً (عبر `_optional_claims`) إذا رغب المالك بتفعيل تنزيل الملفات قبل تسجيل الدخول.
3. إضافة توليد الرسوم البيانية (`matplotlib`) من المحادثات وخطط المذاكرة.
4. تشغيل حزمة الاختبارات الكاملة (`pytest -q --tb=short`) عند إضافة أي ميزات جديدة (تم تعديل `app/main.py` ليقبل كلمات مرور bootstrap من 6+ أحرف في `4520006`).
