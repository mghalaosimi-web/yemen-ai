# Yemen AI — Unified Infrastructure, Deployment & Operations Plan

> **Document ID:** `YAI-INFRA-PLAN-001`  
> **Version:** `1.0.0`  
> **Status:** DRAFT ENGINEERING PLAN — PENDING OWNER & INDEPENDENT REVIEW (NOT IMPLEMENTED)  
> **Baseline branch:** `main` (Commit `49ab497`, Runtime `10.2.0`)  
> **Baseline date:** 2026-12-25  
> **Target Milestone:** `2027-10-10` (تاريخ تخطيطي وليس ضمان إطلاق)  
> **Owner:** Mohammed Ghaleb Alaosimi (M.GH.AL)  
> **Cost Policy:** `0 USD — ZERO COST` (إلزامي وغير قابل للتفاوض)  
> **Related Reference Plans:** [YAI-UI-PLAN-001](https://www.google.com/search?q=UNIFIED_UI_UX_REBUILD_PLAN.md) · [YAI-SOURCE-PLAN-001](https://www.google.com/search?q=UNIFIED_SOURCE_INTELLIGENCE_PLAN.md)

---

## 1. هوية الوثيقة (Document Identity)

| الحقل | القيمة |
|---|---|
| معرف الوثيقة (Document ID) | `YAI-INFRA-PLAN-001` |
| العنوان الرسمي | Unified Infrastructure, Deployment & Operations Architecture |
| الإصدار والحالة | `1.0.0` — خطة هندسية قيد المراجعة (مرحلة التخطيط فقط) |
| المالك والمنظومة | Mohammed Ghaleb Alaosimi — Yemen AI / M.GH.AL |
| النطاق | ملفات التشغيل المحلي والسحابي المجاني، الحاويات (Docker/Compose)، استمرارية البيانات والنسخ الاحتياطي، خط CI/CD، السجلات والمراقبة، التعافي من الكوارث، وتثبيت التبعيات |
| المستودع المرجعي | `https://github.com/mghalaosimi-web/yemen-ai` (`main` @ `49ab497`) |
| المخطط المعماري | [docs/diagrams/yai-zero-cost-infra-topology.svg](https://www.google.com/search?q=diagrams%2Fyai-zero-cost-infra-topology.svg) |

---

## 2. الملخص التنفيذي (Executive Summary)

تضع هذه الخطة البنية التحتية والتشغيلية الموحدة لـ **Yemen AI** وفق مبدأ **"السيادة المحلية أولاً + واجهة سحابية مجانية بقيود معلنة" (Local-First + Transparent Free Cloud Edge)** وبميزانية صارمة تساوي **0 USD**.

أظهر الفحص المباشر للمستودع وجود أساس تشغيلي صالح (`Dockerfile`, `docker-compose.yml`, `render.yaml`, `.github/workflows/ci.yml`, `launcher.py`, `RUN_YEMEN_AI.bat`), لكنه كشف **5 تحديات تشغيلية حقيقية** يجب التصريح بها ومعالجتها:
1. **القرص المؤقت في Render Free:** خطة Render المجانية تمسح القرص المحلي (`yemen_ai.db` و`data/uploads/`) عند كل إعادة نشر أو إعادة تشغيل أو سكون (بعد 15 دقيقة خمول)، كما أن قاعدة Render Postgres المجانية تُحذف تلقائياً بعد 30 يوماً؛ لذا لا يمكن الاعتماد على Render Free وحده للتخزين الدائم.
2. **تعارض نسخة Python:** `Dockerfile` يستخدم `python:3.11-slim` و`ci.yml` يستخدم `3.11`، بينما شارة `README.md` تشير إلى `Python 3.13 Docker base`.
3. **غياب `tesseract-ocr` في `Dockerfile`:** مما يؤدي لفشل OCR داخل الحاوية.
4. **عدم تثبيت إصدارات التبعيات (Unpinned Dependencies):** `requirements.txt` يستخدم حدوداً دنيا (`>=`) مما يعرّض البناء لكسر مفاجئ مستقبلاً.
5. **غياب إجراءات النسخ الاحتياطي والاستعادة المختبرة** وسجل تشغيل مهيكَل.

---

## 3. الأهداف وغير الأهداف (Goals & Non-Goals)

### الأهداف (Goals)
1. دعم **ملفي تشغيل معتمدين بصفر تكلفة**:
   - **الملف A (التشغيل المحلي الدائم — Primary):** Docker Compose أو Python venv + SQLite دائم + Ollama محلي، يعمل 100% دون إنترنت وبلا حدود ساعات.
   - **الملف B (الوصول السحابي المجاني — Public Access Edge):** Render Free (750 ساعة/شهر) أو Hugging Face Spaces المجاني (2 vCPU, 16GB RAM) مع معالجة صريحة للقرص المؤقت (إعادة تهيئة البذرة تلقائياً أو قاعدة مجانية خارجية مثل Turso 5GB).
2. توحيد بيئة Python وتثبيت التبعيات (Lockfile) وتضمين `tesseract-ocr` و`tesseract-ocr-ara` في `Dockerfile`.
3. بناء نظام نسخ احتياطي واستعادة آلي لـ SQLite (`sqlite3 .backup` + SHA-256) ومراقبة صحية عبر `/api/health` و`/api/admin/runtime` بصفر تكلفة.
4. تطوير خط CI في GitHub Actions (مجاني بالكامل للمستودع العام) ليشمل الاختبارات، فحص الأمان، وبناء Docker.

### غير الأهداف (Non-Goals)
- لا تشمل الخطة استخدام Kubernetes أو خوادم VPS مدفوعة أو خدمات مراقبة مدفوعة (Datadog / New Relic / Sentry المدفوعة).
- لا تدّعي الخطة توفير زمن تشغيل 99.99% SLA على الاستضافة المجانية ذات السكون التلقائي (Cold Start).

---

## 4. خط الأساس الحالي في المستودع (Existing Repository Baseline)

| المكوّن | المسار في المستودع | الحالة الفعلية في الكود | الفجوة المرصودة |
|---|---|---|---|
| حاوية Docker | `Dockerfile` | `FROM python:3.11-slim`, يشغل `uvicorn app.main:app` على `${PORT:-8000}` | يفتقر إلى `tesseract-ocr` ومستخدم غير جذري (`non-root user`) و`HEALTHCHECK` |
| Docker Compose | `docker-compose.yml` | خدمة `yemen-ai` بمنفذ `8000:8000` وحجم `./data:/app/data` | لا يتضمن ملف تعريف اختياري لـ Ollama أو قيود موارد أو سياسة `restart` |
| النشر على Render | `render.yaml` | `plan: free`, `runtime: docker`, `healthCheckPath: /api/health` | قرص مؤقت؛ يعرّف Groq افتراضياً بينما الإنتاج يبدله لـ Gemini عبر لوحة Render |
| التكامل المستمر CI | `.github/workflows/ci.yml` | يشغّل `pytest -q --tb=short` على `ubuntu-latest` (Python 3.11) | لا يفحص الأمان (`bandit`/`gitleaks`) ولا يختبر بناء Docker ولا يتحقق من التبعيات |
| التبعيات | `requirements.txt` | 21 مكتبة بحدود `>=` | غير مقفلة بإصدارات دقيقة (`requirements.lock`) |
| تشغيل ويندوز | `launcher.py`, `RUN_YEMEN_AI.bat`, `scripts/build_windows.ps1`, `installer/YemenAI.nsi` | موجود في الكود ويحتاج اختباراً تشغيلياً | غير مختبر آلياً في CI |

---

## 5. القدرات الحالية المتحققة (Verified Existing Capabilities)

- تطبيق قابل للتشغيل بأمر واحد محلياً (`uvicorn main:app` أو `docker-compose up`) دون الحاجة لأي خدمة خارجية.
- نقطة فحص صحة جاهزة `GET /api/health` ونقطة حالة تشغيل `GET /api/admin/runtime`.
- وجود ملف `render.yaml` و`Dockerfile` جاهزين للنشر التلقائي (`autoDeploy`) من الفرع `main`.
- توافق `.github/workflows/ci.yml` مع GitHub Actions المجاني للمستودع العام.

---

## 6. الفجوات والمخاطر الحالية (Current Gaps & Risks)

1. **فقدان البيانات على Render Free (حرجة):** سكون الحاوية بعد 15 دقيقة أو إعادة النشر يمحو SQLite والملفات المرفوعة.
2. **بطء الاستيقاظ (Cold Start ~60s):** بعد 15 دقيقة خمول على Render Free، يستغرق الطلب الأول قرابة دقيقة مع إعادة استيراد `knowledge_seed/`.
3. **تشغيل الحاوية بصلاحية `root` (متوسطة):** `Dockerfile` لا ينشئ مستخدماً غير جذري.
4. **غياب `tesseract-ocr` و`tesseract-ocr-ara` في الصورة (عالية):** يعطل OCR في الإنتاج السحابي وDocker المحلي.
5. **غياب التثبيت الصارم للتبعيات (متوسطة):** تحديث مكتبة مثل `fastapi` أو `pypdf` قد يكسر التشغيل فجأة.
6. **غياب النسخ الاحتياطي الآلي واختبار الاستعادة (عالية):** لا يوجد سكربت نسخ احتياطي آمن لـ SQLite مع تحقق سلامة.

---

## 7. المعمارية المستهدفة (Target Architecture)

تُبنى البنية التحتية على **ملفي تشغيل متناغمين** يشتركان في نفس الصورة البرمجية:
- **الملف A — التشغيل المحلي الكامل (Local Sovereignty Mode — 0 USD):**
  - `docker-compose.yml` مع خدمة `yemen-ai` (مستخدم غير جذري، `restart: unless-stopped`، حجم دائم `./data:/app/data`) وملف تعريف اختياري `--profile ollama` لتشغيل Ollama محلياً.
  - سكربت نسخ احتياطي يومي محلي (`scripts/backup_sqlite.py` مستقبلاً) يستخدم واجهة النسخ الساخن لـ SQLite (`.backup`) مع فحص `PRAGMA integrity_check` وتوقيع SHA-256.
- **الملف B — الواجهة السحابية المجانية (Free Cloud Edge — 0 USD مع قيود معلنة):**
  - نشر Docker على **Render Free** أو **Hugging Face Spaces Free** (16GB RAM / 2 vCPU، ميزة كبيرة للـ OCR والـ RAG مقارنة بـ 512MB في Render، لكنه أيضاً بقرص غير دائم افتراضياً).
  - معالجة استمرارية البيانات بأحد خيارين مجانيين يقررهما المالك:
    1. **وضع العرض وإعادة التهيئة (Stateless Edge + Seed Re-hydration):** إظهار شارة واضحة أن الجلسة السحابية مؤقتة، مع حفظ المعرفة الدائمة في `knowledge_seed/` بـ Git.
    2. **قاعدة SQLite/libSQL سحابية مجانية (Turso Free — 5GB):** لحفظ المستخدمين والدورات والمعرفة النصية عبر إعادة النشر بصفر تكلفة.

---

## 8. المخططات المعمارية (Architecture Diagrams)



```mermaid
flowchart LR
    DEV["Developer + Gemini Dev Assistant (Env Key Only)"] --> GIT["GitHub Public Repo (0 USD)"]
    GIT --> CI["GitHub Actions Public Runners (0 USD)\npytest + bandit + pip-audit + docker build"]
    CI --> LOCAL["Profile A: Local Docker + SQLite + Ollama\n(0 USD, 100% Persistent, Offline Capable)"]
    CI --> CLOUD["Profile B: Render Free / HF Spaces\n(0 USD, Ephemeral Disk Guarded)"]
    CLOUD -.-> DB["Optional Free DB: Turso Free (5GB) or Seed Re-hydration"]
    LOCAL --> BKP["Local SQLite Hot Backup + SHA-256 Check"]
```

---

## 9. مسؤوليات المكونات (Component Responsibilities)

| المكون | المسؤولية |
|---|---|
| `Dockerfile` + `docker-compose.yml` | بناء صورة موحدة متضمنة Tesseract ومستخدم غير جذري وفحص صحة |
| `render.yaml` / HF Spaces Config | توصيف النشر السحابي المجاني ومتغيرات البيئة غير السرية فقط |
| `.github/workflows/ci.yml` | بوابة الدمج الآلية المجانية (اختبارات + أمان + تحقق روابط) |
| `Health & Runtime Endpoints` | تقارير الجاهزية (`/api/health`) وتشخيص البيئة والموارد (`/api/admin/runtime`) |
| `Backup & Restore Scripts` (مخطط) | النسخ الساخن لـ SQLite وفحص السلامة وتجربة الاستعادة |

---

## 10. أدوار المستخدمين والصلاحيات (User Roles & Permissions)

- `admin`: صلاحية تشغيل/جدولة النسخ الاحتياطي، مراجعة حالة البيئة والسجلات، وإدارة إعدادات النشر (خارجياً في Render/GitHub).
- `developer`: قراءة `/api/admin/runtime` و`/api/health` ومراقبة حالة CI والفهارس والسجلات التقنية.
- `trainer` / `user` / `guest`: لا صلاحية للوصول لتفاصيل البنية التحتية أو متغيرات البيئة.

---

## 11. رحلات المستخدم (User Journeys)

1. **طالب يشغل Yemen AI محلياً على حاسوبه:** ينسخ المستودع -> ينسخ `.env.example` إلى `.env` -> يشغل `docker compose up` (أو `RUN_YEMEN_AI.bat`) -> يعمل النظام فوراً على `http://127.0.0.1:8000` دون دفع سنت واحد ودون إنترنت.
2. **المالك ينشر تحديثاً إلى السحابة المجانية:** يفتح Pull Request -> يجتاز GitHub Actions CI -> يدمج في `main` -> يعيد Render بناء الحاوية تلقائياً -> يفحص `/api/health` -> يستعيد المعرفة البذرية تلقائياً.
3. **استعادة بعد عطل محلي:** تشغيل سكربت الاستعادة من آخر نسخة SQLite سليمة والتحقق عبر `PRAGMA integrity_check` خلال أقل من دقيقتين.

---

## 12. شاشات الواجهة والتفاعلات (UI Screens & Interactions)

بالتنسيق مع بوابة المطور في [YAI-UI-PLAN-001](https://www.google.com/search?q=UNIFIED_UI_UX_REBUILD_PLAN.md):
- **بطاقة حالة التشغيل (Runtime Health Card):** تعرض حالة قاعدة البيانات، وضع التخزين (`دائم محلي` مقابل `قرص مؤقت سحابي`)، حالة Ollama، وحالة المزود السحابي.
- **تنبيه القرص المؤقت (Ephemeral Disk Notice):** عند اكتشاف بيئة سحابية مجانية بلا قاعدة دائمة، يظهر إشعار واضح للمدير والمدرب حتى لا يضيع عملهم دون تصدير.

---

## 13. عقود واجهات البرمجة (API Contracts)

- `GET /api/health` (عام — للـ Load Balancer وRender): يعيد `{ "status": "ok", "version": "10.2.0", "db": "ok" }` بدون أي بيانات حساسة.
- `GET /api/admin/runtime` (`admin`, `developer`): يعيد نسخة التطبيق، وضع البيئة (`development`/`production`)، نوع مخزن المتجهات، حالة المزود النشط، وحالة القرص/الذاكرة (بدون أي قيم أسرار).
- **مقترح مستقبلي:** `GET /api/health/ready` للتفريق بين Liveness وReadiness أثناء تهيئة `knowledge_seed/`.

---

## 14. نماذج البيانات (Data Models)

- قواعد البيانات المحلية تحت `data/`: `yemen_ai.db` (البيانات التشغيلية) ومخزن المتجهات SQLite، مع تفعيل `PRAGMA journal_mode=WAL` و`PRAGMA foreign_keys=ON`.
- هيكل مجلدات النسخ الاحتياطي المحلي: `data/backups/yemen_ai_YYYYMMDD_HHMMSS.db` + ملف `.sha256` (مدرج في `.gitignore`).

---

## 15. الأمن والخصوصية (Security & Privacy)

- تشغيل الحاوية بمستخدم غير جذري (`appuser`) وصلاحيات كتابة محصورة في `/app/data`.
- عزل كافة الأسرار (`YEMEN_AI_SECRET_KEY`, `AI_API_KEY`, `YEMEN_AI_BOOTSTRAP_ADMIN_PASSWORD`) في متغيرات البيئة فقط.
- عدم رفع مجلد `data/` أو ملفات `.env` أو النسخ الاحتياطية إلى GitHub أبداً.

---

## 16. معالجة الأخطاء والتعافي (Failure Handling)

- **توقف Render Free أو نفاد 750 ساعة شهرية:** بديل فوري مجاني عبر Hugging Face Spaces أو التشغيل المحلي الكامل على جهاز المالك/الطلاب.
- **تلف قاعدة SQLite محلياً:** فحص تلقائي عند الإقلاع وإجراء استعادة موثق من آخر نسخة احتياطية سليمة.
- **فشل بناء Docker في CI:** منع الدمج إلى `main` تلقائياً حتى إصلاح التبعيات.

---

## 17. القابلية للمراقبة والتتبع (Observability)

- سجلات JSON مهيكلة إلى `stdout` (تلتقطها Render وDocker مجاناً) مع `request_id`, `path`, `status_code`, `latency_ms`.
- الاحتفاظ بأحداث النظام الهامة في جدول `system_events` مع سياسة تدوير (Rotation/Pruning) لمنع امتلاء القرص.

---

## 18. الأداء وقابلية التوسع (Performance & Scalability)

- تقليل وقت Cold Start عبر تسريع `import_seed_knowledge()` (تخطي الملفات المفهرسة مسبقاً بالبصمة) وتحسين حجم صورة Docker (Multi-stage build).
- ضبط عامل Uvicorn واحد (`--workers 1`) على Render Free (512MB RAM) لتجنب خطأ نفاد الذاكرة (OOM Kill) وتجنب تعارض قفل الكتابة في SQLite.

---

## 19. استراتيجية الاختبار (Testing Strategy)

- اختبار بناء وتشغيل حاوية Docker وضرب `/api/health` داخل GitHub Actions.
- اختبار سكربت النسخ الاحتياطي والاستعادة على قاعدة بيانات تجريبية في CI.
- التحقق من `scripts/smoke_test.py` بعد كل نشر.

---

## 20. معايير القبول (Acceptance Criteria)

1. توحيد إصدار Python بين `Dockerfile` و`ci.yml` و`README.md`.
2. إضافة `tesseract-ocr` و`tesseract-ocr-ara` ومستخدم غير جذري و`HEALTHCHECK` في `Dockerfile` (عند بدء التنفيذ).
3. وجود ملف تبعيات مقفل (`requirements.lock` أو معادل) ونجاح بناء Docker في CI.
4. وجود سكربت نسخ احتياطي واستعادة مختبر لـ SQLite.
5. توثيق واضح ومصادق عليه من المالك لخيار استمرارية البيانات السحابية.

---

## 21. الاعتماديات وعقود التكامل (Dependencies & Integration Contracts)

- تدعم جميع الخطط التشغيلية، وتتكامل بشكل خاص مع `YAI-KNOWLEDGE-PLAN-001` (OCR والتخزين)، و`YAI-SECURITY-PLAN-001` (الحاوية والأسرار)، و`YAI-QA-PLAN-001` (بيئة CI).

---

## 22. مسارات العمل المتوازية (Parallel Workstreams)

| المسار | المسؤولية |
|---|---|
| `INF1` — الحاويات والتبعيات | تحديث `Dockerfile`, `docker-compose.yml`, تثبيت التبعيات, Tesseract |
| `INF2` — الاستمرارية والنسخ الاحتياطي | سكربت النسخ الساخن لـ SQLite + تقييم/ربط Turso Free |
| `INF3` — CI/CD والمراقبة | توسيع `.github/workflows/ci.yml` وسجلات JSON المهيكلة |

---

## 23. مراحل التنفيذ (Implementation Phases)

- **المرحلة 1:** توحيد Python، تثبيت التبعيات، إضافة Tesseract ومستخدم غير جذري، وتوسيع CI.
- **المرحلة 2:** بناء وتجربة النسخ الاحتياطي والاستعادة وسجلات JSON المهيكلة.
- **المرحلة 3:** تطبيق خيار الاستمرارية السحابية المجانية المختار واختبارات التحمل قبل `2027-10-10`.

---

## 24. ملكية الملفات والوحدات (File & Module Ownership)

- `Dockerfile`, `docker-compose.yml`, `render.yaml`, `.github/workflows/ci.yml`, `requirements.txt`, `.env.example`, `DEPLOYMENT_GUIDE.md`, `launcher.py`, `RUN_YEMEN_AI.bat`, `scripts/build_windows.ps1`, `installer/YemenAI.nsi`.

---

## 25. المخاطر والتخفيف (Risks & Mitigations)

| الخطر | الأثر | التخفيف |
|---|---|---|
| تغيير سياسات الطبقة المجانية في Render | مرتفع | الاعتماد على Dockerfile قياسي ينقل التطبيق خلال دقائق إلى Hugging Face Spaces أو تشغيل محلي |
| نفاد الذاكرة (512MB) في Render عند رفع PDF كبير | مرتفع | تقييد حجم الملفات وصفحات OCR، واستخدام عامل Uvicorn واحد، وتوصية HF Spaces (16GB RAM) للنسخة السحابية الثقيلة |
| حذف قاعدة Render Postgres المجانية بعد 30 يوماً | حرج | **حظر استخدام Render Free Postgres** كقاعدة دائمة؛ واستخدام SQLite المحلي أو Turso المجاني بدلاً منها |

---

## 26. خارج النطاق (Out of Scope)

- استئجار خوادم سحابية مدفوعة (AWS/GCP/Azure/DigitalOcean Paid) أو قواعد بيانات مدفوعة أو Kubernetes.

---

## 27. تعريف الإنجاز (Definition of Done)

- نجاح بناء Docker واختبارات CI واختبار الاستعادة من النسخة الاحتياطية مع التزام 100% بتكلفة `0 USD`.

---

## 28. الأسئلة المفتوحة والقرارات المطلوبة (Open Questions & Decisions Required)

1. **قرار المالك 1:** هل نثبت `Python 3.11` في كل مكان (بما فيه شارة README)، أم نرقّي `Dockerfile` و`ci.yml` إلى `Python 3.13` بعد التحقق من توافق كل المكتبات؟
2. **قرار المالك 2:** للنسخة السحابية العامة للطلاب، هل نُبقيها على **Render Free** (بوضع مؤقت/Turso) أم نضيف نشراً موازياً على **Hugging Face Spaces Free** (16GB RAM للـ OCR والبحث)؟
3. **قرار المالك 3:** هل يوافق المالك على تقييم **Turso Free (5GB SQLite/libSQL)** كخيار تخزين سحابي دائم مجاني عند الحاجة؟

---

## 29. فحص شرط صفر التكلفة وسير عمل مساعد Gemini (Mandatory Zero-Cost Audit)

### جدول التكلفة للمكونات
| العنصر | الحل المقترح | التكلفة | تصنيف التكلفة | حدود الاستخدام | البديل المجاني/المحلي |
|---|---|---|---|---|---|
| الاستضافة المحلية (الأساسية) | Docker Compose / Python venv على جهاز المالك | `0 USD` | مجاني بالكامل ومفتوح المصدر | يعتمد على موارد الجهاز والكهرباء المحلية | تشغيل مباشر عبر `uvicorn` |
| الاستضافة السحابية (عرض/طلاب) | Render Free Web Service | `0 USD` | مجاني بشروط وقيود | 750 ساعة/شهر؛ سكون بعد 15 دقيقة؛ قرص مؤقت يُمسح؛ لا SMTP | Hugging Face Spaces Free (2 vCPU, 16GB RAM، قرص مؤقت) أو محلي |
| قاعدة البيانات الدائمة | SQLite المحلي (أو Turso Free سحابياً) | `0 USD` | محلي: مفتوح المصدر / Turso: مجاني بحصة | Turso المجاني: 5GB تخزين و100 قاعدة (تحذير: Render Postgres يُحذف بعد 30 يوماً) | SQLite المحلي 100% |
| CI/CD والاختبارات الآلية | GitHub Actions (مستودع عام) | `0 USD` | مجاني بشروط (مستودع عام + Standard Runners) | غير محدود لـ Standard Runners في المستودع العام؛ Cache 10GB | تشغيل `pytest` محلياً |
| المراقبة والسجلات والنسخ الاحتياطي | JSON stdout + SQLite `system_events` + سكربت `.backup` | `0 USD` | مجاني بالكامل ومفتوح المصدر | محدود بسعة القرص المحلي | لا يحتاج بديلاً |
| مساعد التطوير (Gemini) | تحليل Dockerfile وسجلات أخطاء CI وتوليد سكربتات تشغيل | `0 USD` ضمن الحصة | مجاني ضمن حصة استخدام محدودة | مفتاح في متغير بيئة فقط؛ خاضع لحدود RPM/RPD | مراجعة يدوية / Ollama محلياً |

### إجابات أسئلة الاعتماد الستة الإلزامية
1. **هل يمكن بناء هذا الجزء بتكلفة صفر؟** نعم، 100% عبر Docker وSQLite وGitHub Actions للمستودع العام.
2. **هل جميع الخدمات المقترحة مجانية فعلاً؟** نعم، وتم استبعاد أي خدمة تتطلب بطاقة أو تنتهي بفقدان بيانات صامت (مثل Render Postgres بعد 30 يوماً).
3. **هل توجد حدود أو قيود للحصة المجانية؟** نعم، وموضحة بدقة: Render Free (750h/شهر، سكون 15 دقيقة، قرص مؤقت، 512MB RAM)، HF Spaces (قرص مؤقت)، Turso (5GB).
4. **هل يمكن تشغيل الجزء محلياً عند انقطاع الخدمات الخارجية؟** نعم، الملف المحلي A يعمل بالكامل دون إنترنت.
5. **هل توجد تكلفة مخفية أو اعتماد على خدمة مدفوعة؟** لا، جميع الأدوات مفتوحة المصدر أو ضمن حصص مجانية مؤكدة بدون بطاقة.
6. **هل يستطيع المالك تشغيل النظام دون دفع أي مبلغ؟** نعم، بالكامل.

---

## Status reconciliation — 2026-12-26

For the current cross-plan implementation state, verified code evidence, CI boundaries, and remaining release gates, see [IMPLEMENTATION_STATUS_2026-12-26.md](IMPLEMENTATION_STATUS_2026-12-26.md). This status addendum supersedes older baseline/status statements in this document where they conflict; it does not mark the plan complete or certify production readiness.
