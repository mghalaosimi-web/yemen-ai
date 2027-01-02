<p align="center">
  <img src="docs/brand/mghal-ecosystem-cover.svg" alt="Yemen AI — M.GH.AL Ecosystem" width="100%" />
</p>

<h1 align="center">Yemen AI</h1>
<p align="center"><strong>Bilingual Arabic/English AI, knowledge retrieval and document intelligence platform</strong></p>
<p align="center">
  <img src="https://img.shields.io/badge/Status-In%20Development-315A85?style=flat-square" alt="In Development" />
  <img src="https://img.shields.io/badge/Runtime%20version-10.2.0-172B4D?style=flat-square" alt="Runtime version 10.2.0" />
  <img src="https://img.shields.io/badge/Python-3.11-315A85?style=flat-square" alt="Python 3.11 Docker base" />
  <img src="https://img.shields.io/badge/FastAPI-%3E%3D0.115-315A85?style=flat-square" alt="FastAPI 0.115 or later" />
  <img src="https://img.shields.io/badge/License-MIT-B69A62?style=flat-square" alt="MIT License" />
</p>

> **Delivery target: 2027-10-10.** This is the target date set by the project owner, not a guarantee of completion or production release. Yemen AI remains in development.

## Owner's Declaration / إقرار المالك

**العربية:** أنا، محمد غالب العصيمي، أعددت هذا التوثيق واعتمدت ما ورد فيه بصفتي مالك هذه المشاريع. أتحمل المسؤولية عن المعلومات والأوصاف وحالات التنفيذ التي أقرّها هنا، وعن تصحيحها عند تغير واقع المشاريع. أميز في هذا المستند بين ما يظهر في ملفات المصدر، وما تم التحقق منه تشغيلياً، وما لا يزال بحاجة إلى اختبار؛ ولا أعدّ وجود الكود وحده دليلاً على نجاح التشغيل أو الجاهزية للإنتاج.

**English:** I, Mohammed Ghaleb Alaosimi, authored and approved this documentation as the owner of these projects. I take responsibility for the information, descriptions, and implementation statuses stated here, and for correcting them as the projects evolve. This document distinguishes source-level implementation from operationally verified behavior and items that still require testing; the presence of code alone is not presented as proof of successful operation or production readiness.



## Founder & Official Developer Profile

Yemen AI is a project in the **M.GH.AL** software ecosystem. Its owner and project creator is **Mohammed Ghaleb Alaosimi (محمد غالب العصيمي)**, who leads its software design and development. This ownership statement is consistent with the repository owner's declaration above; individual contributions remain attributable through the repository history.

- **Official personal website:** https://mghalaosimi-web.vercel.app/
- **Professional CV (English):** https://mghalaosimi-web.vercel.app/en/resume
- **السيرة الذاتية (العربية):** https://mghalaosimi-web.vercel.app/resume
- **GitHub:** https://github.com/mghalaosimi-web
- **LinkedIn:** https://www.linkedin.com/in/mohammed-alaosimi-038155443/

The CV is published as a web page with a print-to-PDF option; no unverified standalone PDF download URL is claimed.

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

The user-facing AI modes are `Fast` (OpenRouter Free), `Deep` (Gemini), and `Agent` (multi-model assessment with Gemini synthesis). The legacy configurable hybrid provider can use a cloud model with local Ollama fallback. The presence of an adapter or environment-variable declaration does not prove that a key is present, valid, or reachable; provider connectivity must be verified separately.

## Security and privacy

**Important:** The source review identified security findings that must be addressed before public production deployment. See [Technical Review](docs/MGHAL_ECOSYSTEM_REVIEW.md). This README intentionally does not publish demo passwords, secret values, or tokens.

Current source-level evidence and pending work:
- Demo-user seeding is limited to non-production startup. Production bootstrap requires explicitly configured credentials and does not overwrite an existing administrator; keep this behavior covered by regression tests.
- New passwords use per-password random salts. Legacy fixed-salt hashes remain verifiable and are being upgraded after successful login in PR #116 (CI passed; not yet merged).
- Production rejects the known development secret, while a minimum-length and diversity guard is proposed in PR #117 (CI pending).
- Intelligence chat and memory session IDs are scoped to the authenticated user; continue route-by-route checks for files, knowledge, and portal resources. Cyber lab writeup retrieval is being scoped in PR #119.
- External research URL fetching validates public DNS results and redirects; credential-bearing URL rejection is proposed in PR #120.
- Provider failure must remain explicit: PR #118 removes the legacy Echo response when all real models fail.
- Keep provider keys in protected server-side configuration; never publish values or treat configured keys as proof of connectivity.
- Confirm persistent production storage, backup and restore, access logging, incident response, and data-retention policies before release.

## Testing and quality assurance

The main-branch CI run `53221021872` completed successfully for commit `ef6f458e53db1a2ad1c98e332930308aa36b18e9`. This is evidence for that exact main commit only; it is not a claim that pending feature branches have passed, that optional providers are reachable, or that production is release-ready. Do not publish a passing-test total unless it is taken from the matching run artifact.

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

## منظومة المصادر الموحدة والبحث الذكي والتحقق من الأدلة (Unified Source Intelligence & Evidence System)

> **مرجع التنفيذ الرسمي:** [docs/UNIFIED_SOURCE_INTELLIGENCE_PLAN.md](docs/UNIFIED_SOURCE_INTELLIGENCE_PLAN.md)  
> **المخطط المعماري:** [docs/diagrams/yai-source-intelligence-architecture.svg](docs/diagrams/yai-source-intelligence-architecture.svg)  
> **Document ID:** `YAI-SOURCE-PLAN-001` · **Version:** `1.0.0` · **Baseline date:** 2026-12-25  
> **الحالة:** خطة هندسية موحدة معتمدة كخط أساس للتنفيذ؛ لا تعني اكتمال المنظومة أو اجتياز اختبارات الجودة.

![Yemen AI Source Intelligence Architecture](docs/diagrams/yai-source-intelligence-architecture.svg)

### الهدف

تطوير منظومة مصادر تجعل إجابات Yemen AI قابلة للفحص والتتبع، عبر تحديد استراتيجية البحث المناسبة، واسترجاع الأدلة من المصادر المصرح بها، وتوحيد بياناتها، والتحقق من علاقتها بادعاءات الإجابة، وإظهار المراجع والمقتطفات والصفحات وحالات التعارض للمستخدم.

المطلوب ليس إضافة روابط أسفل الإجابة فقط؛ بل بناء دورة متكاملة تشمل سجل المصادر، وموصلات البحث، والاسترجاع، وإدارة الصلاحيات، وإزالة التكرار، وحداثة المعلومات، وربط الادعاءات بالأدلة، والتحقق من الاستشهادات، وإدارة دورة حياة المصادر.

### أوضاع البحث

1. **المعرفة الداخلية:** البحث في المعرفة المحلية والمحتوى المعتمد وفق صلاحيات المستخدم.
2. **المستند المحدد:** الالتزام الصارم بالمستند أو المستندات التي اختارها المستخدم، وعدم استكمال النقص من الخارج دون تغيير صريح للوضع.
3. **البحث الشامل:** الجمع بين المعرفة الداخلية والموصلات الخارجية المصرح بها، مع تمييز الأدلة الداخلية والخارجية.

يختار النظام الوضع تلقائياً وفق طبيعة السؤال عندما لا يحدد المستخدم قيداً، مع احترام أي قيد صريح يضعه المستخدم وإظهار الوضع الفعلي في الواجهة.

### دورة عمل المصادر

1. فهم السؤال واللغة والنطاق الزمني والجغرافي.
2. تحديد استراتيجية البحث ومصادره المسموح بها.
3. تنفيذ الاسترجاع من المصادر الداخلية أو مستندات المستخدم أو الموصلات الخارجية.
4. توحيد بيانات النتائج وحفظ مصدرها وتاريخ استرجاعها.
5. تطبيق صلاحيات الوصول وإزالة التكرار والتحقق من هوية المصدر.
6. تقييم الصلة والحداثة وقوة الدليل وقابلية التحقق.
7. ربط الادعاءات بالمقاطع الداعمة أو المتعارضة.
8. صياغة إجابة موثقة والتحقق من سلامة الاستشهادات.
9. عرض المصادر والأدلة والقيود للمستخدم.
10. تسجيل عمليات البحث والتقييم والتغذية الراجعة دون كشف البيانات الحساسة.

### أنواع المصادر

- المصادر الرسمية والأولية: الجهات الحكومية والقوانين والمعايير والبيانات الرسمية.
- المصادر الأكاديمية: الأبحاث المحكمة والمسودات والمستودعات العلمية، مع تمييز حالتها.
- المصادر التقنية: التوثيق الرسمي وواجهات API وإصدارات البرمجيات.
- المعرفة الداخلية المعتمدة: حزم المعرفة والوثائق التي راجعها المخولون.
- مستندات المستخدم: ملفات خاصة معزولة حسب المالك والجلسة.
- الويب والمصادر الثانوية والمجتمعية: تصنف بوضوح ولا تعامل تلقائياً كمراجع رسمية.
- المحادثات ومخرجات النماذج: سياق مساعد، وليست مصادر مستقلة موثوقة بذاتها.

### واجهة المصادر والإدارة

تغطي الخطة لوحة مصادر وأدلة داخل المحادثة، وبطاقات مصدر تعرض العنوان والناشر والتاريخ والمقتطف والصفحة وحالة التحقق والادعاءات التي يدعمها المصدر. كما تغطي بوابة تشغيلية لإدارة سجل المصادر والموصلات وعمليات الفهرسة والمراجعة والتعارضات والمصادر القديمة وسجل التدقيق، وفق الصلاحيات.

### الموجود في الشيفرة والفجوات

توجد بالفعل مكونات مصدرية في المستودع، منها `ExternalResearchAgent` و`ConversationOrchestrator` و`KnowledgeRouter` وRAG المحلي، بالإضافة إلى مستندات المستخدم وعرض أولي للمصادر في الواجهة. وتشمل الموصلات الظاهرة في الشيفرة قارئ الروابط الصريحة وWikipedia وOpenAlex وarXiv وCrossref.

وجود هذه المكونات لا يثبت التغطية الشاملة للويب أو صحة النتائج أو صحة الاستشهادات. وتحدد الوثيقة فجوات مهمة لمعالجتها، من بينها توحيد الاستشهادات الخارجية مع التحقق من الادعاءات، وعدم اعتبار نتيجة البحث دليلاً نهائياً، والتحقق من إعادة توجيه الروابط ومخاطر SSRF، وإظهار فشل الموصلات، وفصل مخرجات المحادثات عن المعرفة الموثوقة، وتعزيز العزل والخصوصية.

### مسارات التنفيذ المتوازية

| المسار | المسؤولية |
|---|---|
| S0 — المعمارية والتكامل | العقود المشتركة، نموذج البيانات، الدمج والمراجعة |
| S1 — سجل المصادر والحوكمة | الهوية، البيانات الوصفية، دورة الحياة والصلاحيات |
| S2 — الاسترجاع والموصلات | البحث الداخلي والخارجي، التطبيع وتتبع العمليات |
| S3 — الأدلة والاستشهادات | ربط الادعاءات، التحقق، التعارض والامتناع |
| S4 — تجربة المستخدم | بطاقات المصادر ولوحة الأدلة وأوضاع البحث |
| S5 — الإدارة والمراجعة | إدارة المصادر والفهرسة والتحقق والمصادر القديمة |
| S6 — الأمن والخصوصية | SSRF وحقن التعليمات وعزل البيانات والاحتفاظ |
| S7 — التقييم وضمان الجودة | اختبارات عربية/إنجليزية ومقاييس الجودة وبوابات الإصدار |

يبدأ التنفيذ المتوازي بعد اعتماد نموذج المصدر/الدليل وعقد الموصلات وعقد استجابة الاستشهادات وتوزيع ملكية الملفات. لا يجوز أن يتعارض المساران على الملفات المشتركة أو أن يدمجا تغييرات غير مراجعة مباشرة إلى `main`.

### معايير الاعتماد

- كل استشهاد معروض مرتبط بمصدر جرى استرجاعه فعلياً.
- كل ادعاء جوهري موثق بدليل داعم أو موضح بصفته غير مدعوم.
- احترام وضع المستند المحدد دون تسرب إلى مصادر أخرى.
- عدم تسرب المستندات الخاصة بين المستخدمين.
- اكتشاف التعارضات وإظهار عدم اليقين.
- تسجيل فشل الموصلات وعدم عرضه كنجاح.
- اجتياز اختبارات SSRF وحقن التعليمات والصلاحيات.
- قياس جودة البحث والاستشهادات بالعربية والإنجليزية وتوثيق النتائج مع SHA الالتزام البرمجي.
- عدم تفعيل أي خدمة أو موفر مدفوع دون موافقة صريحة.

**الوثيقة التفصيلية الملزمة:** [Unified Source Intelligence & Evidence System](docs/UNIFIED_SOURCE_INTELLIGENCE_PLAN.md).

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


---

## Yemen AI — Master Engineering Plans

> **مرحلة التخطيط المعماري فقط (Planning Phase — Not Implemented):** يجمع هذا القسم فهرس الخطط الهندسية والمعمارية العشر لمنظومة **Yemen AI** وفق شرط إلزامي غير قابل للتفاوض: **صفر تكلفة (`0 USD — ZERO COST`)**، مع استهداف موعد تخطيطي **`2027-10-10`** (وهو هدف تخطيطي وليس ضمان إطلاق). وجود هذه الخطط يمثّل عقداً هندسياً للمراجعة والاعتماد ولا يعني اكتمال التنفيذ أو الجاهزية للإنتاج.



### 1. فهرس الخطط الهندسية العشر (Master Plans Index)

| # | Document ID | Version | Status | النطاق والوصف المختصر | الوثيقة (ملف ورابط GitHub) |
|---|---|---|---|---|---|
| 1 | `YAI-UI-PLAN-001` | `1.0.0` | Approved Baseline (Reference) | إعادة بناء الواجهات والبوابات حسب الدور، RTL/LTR، Light/Dark، الاستجابة، والوصول | [docs/UNIFIED\_UI\_UX\_REBUILD\_PLAN.md](https://www.google.com/search?q=docs%2FUNIFIED_UI_UX_REBUILD_PLAN.md) · [GitHub](https://github.com/mghalaosimi-web/yemen-ai/blob/main/docs/UNIFIED_UI_UX_REBUILD_PLAN.md) |
| 2 | `YAI-SOURCE-PLAN-001` | `1.0.0` | Approved Baseline (Reference) | منظومة المصادر الموحدة، البحث الذكي، الموصلات، ربط الادعاءات بالأدلة، والتحقق من الاستشهادات | [docs/UNIFIED\_SOURCE\_INTELLIGENCE\_PLAN.md](https://www.google.com/search?q=docs%2FUNIFIED_SOURCE_INTELLIGENCE_PLAN.md) · [GitHub](https://github.com/mghalaosimi-web/yemen-ai/blob/main/docs/UNIFIED_SOURCE_INTELLIGENCE_PLAN.md) |
| 3 | `YAI-CORE-PLAN-001` | `1.0.0` | Draft — Pending Review | نواة الذكاء الاصطناعي، الاستدلال، تنسيق المحادثات، السياسة اللغوية، وتوحيد التحقق من الادعاءات | [docs/UNIFIED\_AI\_CORE\_PLAN.md](https://www.google.com/search?q=docs%2FUNIFIED_AI_CORE_PLAN.md) · [GitHub](https://www.google.com/search?q=https://github.com/mghalaosimi-web/yemen-ai/blob/main/docs/UNIFIED_AI_CORE_PLAN.md) |
| 4 | `YAI-KNOWLEDGE-PLAN-001` | `1.0.0` | Draft — Pending Review | إدارة المعرفة، استيعاب الملفات وOCR العربي، الفهرسة الهجينة (SQLite/BM25)، الرسم البياني، والتدريب | [docs/UNIFIED\_KNOWLEDGE\_MANAGEMENT\_PLAN.md](https://www.google.com/search?q=docs%2FUNIFIED_KNOWLEDGE_MANAGEMENT_PLAN.md) · [GitHub](https://www.google.com/search?q=https://github.com/mghalaosimi-web/yemen-ai/blob/main/docs/UNIFIED_KNOWLEDGE_MANAGEMENT_PLAN.md) |
| 5 | `YAI-SECURITY-PLAN-001` | `1.0.0` | Draft — Pending Review | الأمن والهوية، PBKDF2/Tokens، RBAC، عزل المستخدمين، حماية SSRF، وإدارة الأسرار صفر التكلفة | [docs/UNIFIED\_SECURITY\_IDENTITY\_PLAN.md](https://www.google.com/search?q=docs%2FUNIFIED_SECURITY_IDENTITY_PLAN.md) · [GitHub](https://www.google.com/search?q=https://github.com/mghalaosimi-web/yemen-ai/blob/main/docs/UNIFIED_SECURITY_IDENTITY_PLAN.md) |
| 6 | `YAI-INFRA-PLAN-001` | `1.0.0` | Draft — Pending Review | البنية التحتية صفر التكلفة (محلي Docker/Ollama + سحابة مجانية)، النسخ الاحتياطي، CI/CD، ومعالجة القرص المؤقت | [docs/UNIFIED\_INFRASTRUCTURE\_OPERATIONS\_PLAN.md](https://www.google.com/search?q=docs%2FUNIFIED_INFRASTRUCTURE_OPERATIONS_PLAN.md) · [GitHub](https://www.google.com/search?q=https://github.com/mghalaosimi-web/yemen-ai/blob/main/docs/UNIFIED_INFRASTRUCTURE_OPERATIONS_PLAN.md) |
| 7 | `YAI-QA-PLAN-001` | `1.0.0` | Draft — Pending Review | هرم الاختبارات (Pytest، Playwright، الأمان)، التقييم المعياري العربي/الإنجليزي، وبوابات الإصدار في CI | [docs/UNIFIED\_QA\_TESTING\_PLAN.md](https://www.google.com/search?q=docs%2FUNIFIED_QA_TESTING_PLAN.md) · [GitHub](https://www.google.com/search?q=https://github.com/mghalaosimi-web/yemen-ai/blob/main/docs/UNIFIED_QA_TESTING_PLAN.md) |
| 8 | `YAI-MODELS-PLAN-001` | `1.0.0` | Draft — Pending Review | إدارة النماذج والمزودين (Ollama / Gemini Free / Groq Free / المحلي)، حارس الحصة، قاطع الدائرة، ومساعد Gemini للتطوير | [docs/UNIFIED\_MODEL\_MANAGEMENT\_PLAN.md](https://www.google.com/search?q=docs%2FUNIFIED_MODEL_MANAGEMENT_PLAN.md) · [GitHub](https://www.google.com/search?q=https://github.com/mghalaosimi-web/yemen-ai/blob/main/docs/UNIFIED_MODEL_MANAGEMENT_PLAN.md) |
| 9 | `YAI-DEVELOPER-PLAN-001` | `1.0.0` | Draft — Pending Review | منصة المطورين، إصدارات API وOpenAPI، غلاف الأخطاء، مفاتيح API المقيدة، وخدمة التصدير المتعدد | [docs/UNIFIED\_DEVELOPER\_PLATFORM\_PLAN.md](https://www.google.com/search?q=docs%2FUNIFIED_DEVELOPER_PLATFORM_PLAN.md) · [GitHub](https://www.google.com/search?q=https://github.com/mghalaosimi-web/yemen-ai/blob/main/docs/UNIFIED_DEVELOPER_PLATFORM_PLAN.md) |
| 10 | `YAI-NOTIFICATIONS-PLAN-001` | `1.0.0` | Draft — Pending Review | ناقل الأحداث الداخلي، صندوق الإشعارات داخل التطبيق، البث الخفيف SSE/Polling، وتنبيهات المهام والحصص | [docs/UNIFIED\_NOTIFICATIONS\_INTERACTION\_PLAN.md](https://www.google.com/search?q=docs%2FUNIFIED_NOTIFICATIONS_INTERACTION_PLAN.md) · [GitHub](https://www.google.com/search?q=https://github.com/mghalaosimi-web/yemen-ai/blob/main/docs/UNIFIED_NOTIFICATIONS_INTERACTION_PLAN.md) |

### 2. المخططات المعمارية (Architecture Diagrams)

- **المخطط الموحد للمنظومة (10 خطط):** [docs/diagrams/yai-unified-system-architecture.svg](https://www.google.com/search?q=docs%2Fdiagrams%2Fyai-unified-system-architecture.svg)
- **منظومة ذكاء المصادر (المرجعي):** [docs/diagrams/yai-source-intelligence-architecture.svg](https://www.google.com/search?q=docs%2Fdiagrams%2Fyai-source-intelligence-architecture.svg)
- **خط أنابيب نواة الذكاء الاصطناعي والاستدلال:** [docs/diagrams/yai-ai-core-pipeline.svg](https://www.google.com/search?q=docs%2Fdiagrams%2Fyai-ai-core-pipeline.svg)
- **معمارية الأمن وحدود الثقة:** [docs/diagrams/yai-security-trust-boundaries.svg](https://www.google.com/search?q=docs%2Fdiagrams%2Fyai-security-trust-boundaries.svg)
- **طوبولوجيا البنية التحتية والتشغيل صفر التكلفة:** [docs/diagrams/yai-zero-cost-infra-topology.svg](https://www.google.com/search?q=docs%2Fdiagrams%2Fyai-zero-cost-infra-topology.svg)

### 3. مصفوفة الملكية والتكامل بين الخطط العشر (Cross-Plan Ownership & Integration Matrix)

| المجال / المكون | الخطة المالكة (Owner) | الخطط المعتمدة عليه | العقود وواجهات API المشتركة | قرارات تحتاج توحيداً قبل التنفيذ |
|---|---|---|---|---|
| الواجهات والبوابات والتوطين | `YAI-UI-PLAN-001` | جميع الخطط | `ChatResponse`, `ErrorEnvelope`, `/api/auth/me` | سياسة وصول الزوار (`/`) مقابل بوابة الدخول (`/login`) |
| البحث الخارجي وسجل المصادر والاستشهادات | `YAI-SOURCE-PLAN-001` | `CORE`, `UI`, `QA`, `SECURITY` | `NormalizedEvidence`, `CitationValidator` | توحيد الاستشهاد الخارجي مع `ClaimGrounding` وإلغاء الدرجة الثابتة `1.0` |
| خط الاستدلال والتنسيق والسياسة اللغوية | `YAI-CORE-PLAN-001` | `UI`, `SOURCE`, `KNOWLEDGE`, `MODELS` | `POST /api/chat`, `POST /api/intelligence/chat` | منع ترقية مخرجات الدردشة تلقائياً إلى `KnowledgeGraph` |
| الاستيعاب وOCR وRAG والتدريب | `YAI-KNOWLEDGE-PLAN-001` | `CORE`, `SOURCE`, `INFRA`, `NOTIFICATIONS` | `/api/datasets/*`, `/api/chat/documents/*`, `/api/training/*` | مصير `backend/api/knowledge_v101.py` غير المركب + دمج `rank-bm25`/FTS5 + تثبيت `tesseract-ocr` |
| المصادقة وRBAC والعزل وSSRF والأسرار | `YAI-SECURITY-PLAN-001` | جميع الخطط (9 خطط) | `/api/auth/*`, `portal_gate`, `SafeEgressGuard` | إصلاح توجيه `portal_gate` إلى `/login`، طول كلمة مرور bootstrap (`6` مقابل `12`)، وحد معدل الزوار |
| الحاويات والتشغيل والنسخ الاحتياطي وCI | `YAI-INFRA-PLAN-001` | جميع الخطط | `Dockerfile`, `render.yaml`, `/api/health`, `ci.yml` | توحيد نسخة Python (`3.11` مقابل `3.13`) + خيار التخزين السحابي الدائم (Turso Free أم مؤقت) |
| الاختبارات وبوابات الجودة والتقييم الثنائي | `YAI-QA-PLAN-001` | جميع الخطط | `tests/*`, `Playwright`, `GitHub Actions CI` | نسبة التغطية الإلزامية (`75%`) وموعد تشغيل Playwright في CI |
| النماذج والمزودون وحارس الحصة | `YAI-MODELS-PLAN-001` | `CORE`, `INFRA`, `NOTIFICATIONS`, `SECURITY` | `/api/models/*`, `ZeroCostModelRouter`, `QuotaGuard` | ترتيب التوجيه السحابي (Gemini مقابل Groq) والحد اليومي الاحترازي |
| بوابة API ومفاتيح المطور والتصدير | `YAI-DEVELOPER-PLAN-001` | `UI`, `SECURITY`, `QA` | `/api/export/content`, `/api/v1/developer/keys`, OpenAPI | إتاحة التصدير للزوار من عدمه + حماية `/docs` في الإنتاج |
| ناقل الأحداث وصندوق الإشعارات وSSE | `YAI-NOTIFICATIONS-PLAN-001` | `UI`, `KNOWLEDGE`, `MODELS`, `SECURITY` | `/api/v1/notifications/*`, `InternalEventBus` | الاكتفاء بالإشعارات داخل التطبيق أم إضافة قناة خارجية مجانية للمدير لاحقاً |


## Gemini-led research orchestration

The source-intelligence implementation branch establishes Gemini as the intended primary reasoning model and research director. For retrieval-required questions outside strict selected-document mode, Gemini returns a bounded connector plan. The backend validates that plan and the helper Research Agent executes only the selected free connectors (URL Reader, Wikipedia, OpenAlex, arXiv, and Crossref). Gemini then synthesizes the returned material; source records remain marked unverified until a real review step is completed.

For Hybrid mode, the primary Gemini endpoint must use Google's OpenAI-compatible base URL:
`https://generativelanguage.googleapis.com/v1beta/openai/`.
The server reads `AI_API_KEY` (or `GEMINI_API_KEY` when the configured endpoint is Google), plus `AI_MODEL`. For explicit Gemini mode, the same endpoint and model are selected through `/api/models/config`. Never commit the key.

**Runtime boundary:** this architecture is implemented in the branch `feat/unified-source-intelligence-evidence`; it is not proof that Render's current environment has a valid Gemini key, model, or endpoint. Verify provider health after deployment before claiming Gemini-led research is live.


## Local-first intelligence and Gemini escalation

Yemen AI follows a sequential local-first response policy:

1. Local knowledge retrieval, access checks, ranking, and local reasoning run first for every request.
2. Greetings and simple conversation are handled locally.
3. Simple factual questions are answered from curated local knowledge when sufficient evidence is available.
4. Complex or insufficiently supported questions are escalated to the configured Gemini model with local evidence as context.
5. External source discovery is reserved for research/current-information requests or high-complexity tasks. Gemini chooses a bounded set of approved connectors; the research helper only executes that plan.
6. Local retrieval and Gemini are not run in parallel. If Gemini is unavailable, Yemen AI continues with a safe local answer or an explicit abstention.
7. Selected-document conversations remain strictly limited to the selected document.

The local-first routing code is in `backend/services/response_routing.py`; orchestration is in `backend/services/conversation_orchestrator.py`. This policy reduces unnecessary Gemini requests, but does not by itself certify a concurrency target. Production readiness for 30 concurrent users requires realistic load tests and a shared persistent knowledge store.


## Operations: local SQLite backup and worker controls

Create a consistent local SQLite backup (the command creates the output directory if needed):

```bash
python scripts/sqlite_backup.py
```

Choose an explicit destination:

```bash
python scripts/sqlite_backup.py --source data/yemen_ai.db --output backups/yemen_ai.sqlite3
```

Verify the backup checksum and SQLite integrity before relying on it:

```bash
python scripts/sqlite_backup.py --verify backups/yemen_ai.sqlite3
```

Restore to a new destination (existing targets are protected unless `--force` is explicitly supplied):

```bash
python scripts/sqlite_backup.py --restore backups/yemen_ai.sqlite3 --target data/restored_yemen_ai.db
```

The database and its `.sha256` sidecar are written with restrictive local permissions. Copy both files to an approved durable location. This utility does not make an ephemeral cloud filesystem persistent and does not upload backups anywhere.

Automatic public seed indexing is disabled by default. To opt in for a deployment that intentionally indexes only repository-managed `knowledge_seed/` content, set `YEMEN_AI_AUTO_TRAIN=true`. Uploaded course/user files are not included in the default public worker scope. The worker remains an in-process helper, not a durable background queue.

---

## Unified Language, Voice & Automatic Capabilities Master Plan

> **Document ID:** `YAI-LANGUAGE-VOICE-PLAN-001` · **Version:** `1.0.0` · **Baseline:** 2026-12-26  
> **Status:** Master engineering plan — planning baseline; it does not claim implementation or production readiness.  
> **Cost policy:** `0 USD — ZERO COST`; no paid services, subscriptions, card requirements, or automatic paid fallback.

Yemen AI must understand a user's natural-language goal and automatically select and execute the required registered capabilities. Users must not be required to choose models, libraries, OCR engines, speech engines, retrieval modes, or technical tools. The orchestrator decides based on intent, evidence needs, permissions, availability, resource limits, and zero-cost policy.

The full handover-ready plan covers automatic intent routing, bounded task planning, reasoning and evidence grounding, Arabic/English language quality, RTL/LTR and bidirectional typography, paragraph/line/list/table/code/math formatting, voice input and playback, local transcription, files and OCR, data analysis, charts, document exports, memory, privacy, capability contracts, free/open-source dependencies, testing, benchmarks, delivery phases, acceptance criteria, and mandatory instructions for future AI agents.

**Read the complete engineering plan:** [docs/UNIFIED_LANGUAGE_VOICE_CAPABILITIES_PLAN.md](docs/UNIFIED_LANGUAGE_VOICE_CAPABILITIES_PLAN.md) · [Open on GitHub](https://github.com/mghalaosimi-web/yemen-ai/blob/docs/yemen-ai-unified-language-voice-capabilities-plan-2026-12-26/docs/UNIFIED_LANGUAGE_VOICE_CAPABILITIES_PLAN.md)

**Mandatory rule:** the plan is a target, not proof that features work. Agents must inspect current source and tests, reuse existing components, implement on feature branches, and verify actual runtime behavior before claiming completion.## Engineering execution snapshot — 2026-12-26

This is an evidence snapshot, not a final completion declaration.

### Merged and deployed

- Authenticated chat upload supports PDF, DOCX, PPTX, XLSX, CSV, TXT, Markdown and supported image formats, with size/signature/MIME/package checks and ownership metadata.
- Arabic OCR is integrated for scanned PDFs and chat images; the container verifies Tesseract Arabic and English language packs.
- CSV/XLSX uploads are automatically analyzed from the chat workspace. Analysis includes row/column information, missing values, median, standard deviation, quartiles, duplicate counts, IQR outliers, categorical summaries, grouped summaries, date trends and numeric correlations.
- A live Tool Registry reports actual capability status, routes, permissions, dependencies and limits.
- Markdown tables render safely and responsively in chat; Playwright verifies hostile HTML-looking cells and 320px overflow.
- DOCX, XLSX and PPTX exports include Arabic RTL metadata; artifact tests reopen generated files and verify content.
- Private personal facts are filtered by exact subject; global private profile/training endpoints are admin-only.
- Feedback corrections are saved in the authenticated conversation session, not global knowledge/RAG.
- Document validation and OCR/parsing are offloaded from the event loop and bounded to two concurrent ingestion jobs.
- PDF Arabic font embedding and Pie Chart API support are integrated.

### Latest production evidence

At 2026-12-26T20:58:40Z, Render health returned status=ok, version=10.2.0, pipeline=canonical_v10_2 and build_id=build_v10_2_1798318699. The deployed main commit includes the data-analysis and capability registry integration.

### Active work

- PR #53 adds automatic in-chat chart generation from an active CSV/XLSX attachment, local Plotly rendering and a safe table fallback. Current head 8fc0715e contains fixes for CSV/XLSX automatic analysis, pending-analysis coordination and an exact Playwright chat-route mock; its fresh full CI run is pending. Earlier E2E runs exposed a chart flow/route-matching failure, so no chart integration is claimed yet.

### Remaining work

Full long-term per-user memory, chart restoration after reload, complete table/chart export formatting, broad security review, and sustained performance testing remain open. Yemen AI remains IN DEVELOPMENT until every mandatory acceptance criterion has direct evidence.


### Additional security validation

- PR #55 expands Ruff security lint to all application/backend/scripts Python code and adds a blocking pip-audit of runtime and E2E requirements. Its first broad scan surfaced 26 findings; the SQL-query, URL-fetch, XML parsing, secret-sentinel and smoke-test issues were reviewed and addressed. The latest scan is pending; dependency audit results are not yet available.


---

## Agent continuation handoff — 2026-12-27

A verified-history and evidence-labelled continuation guide for the recent cloud-provider, local-abstention escalation, Google OAuth, and Render work is maintained here:

**[docs/AGENT_ENGINEERING_HANDOFF_2026-12-27.md](docs/AGENT_ENGINEERING_HANDOFF_2026-12-27.md)**

The handoff separates GitHub-confirmed commits from prior-session test/deployment reports and outstanding live checks. It is not a production-readiness declaration.
