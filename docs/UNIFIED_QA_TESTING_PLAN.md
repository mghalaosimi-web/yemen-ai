# Yemen AI — Unified Testing, Quality Assurance & Verification Plan

> **Document ID:** `YAI-QA-PLAN-001`  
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
| معرف الوثيقة (Document ID) | `YAI-QA-PLAN-001` |
| العنوان الرسمي | Unified Testing, Quality Assurance & Verification System |
| الإصدار والحالة | `1.0.0` — خطة هندسية قيد المراجعة (مرحلة التخطيط فقط) |
| المالك والمنظومة | Mohammed Ghaleb Alaosimi — Yemen AI / M.GH.AL |
| النطاق | هرم الاختبارات (وحدة، تكامل، عقود API، واجهات Playwright، أمان، أداء)، الاختبارات المعيارية العربية/الإنجليزية لجودة RAG والاستشهادات، بوابات الإصدار، وتوثيق النتائج بربطها بـ Commit SHA |
| المستودع المرجعي | `https://github.com/mghalaosimi-web/yemen-ai` (`main` @ `49ab497`) |
| المخطط المرجعي | [docs/diagrams/yai-unified-system-architecture.svg](https://www.google.com/search?q=diagrams%2Fyai-unified-system-architecture.svg) |

---

## 2. الملخص التنفيذي (Executive Summary)

تحدد هذه الوثيقة منظومة ضمان الجودة والاختبار والتحقق الشاملة لمشروع **Yemen AI** بتكلفة **0 USD**. يحتوي المستودع حالياً على 56 ملف اختبار تحت `tests/` (منها اختبارات وحدة وتكامل واختبار معياري واحد `tests/benchmarks/test_v102_intelligence_reality_benchmark.py`) وملف `pytest.ini` وخط CI أساسي في `.github/workflows/ci.yml`. إلا أن وجود ملفات اختبار في الكود لا يكفي وحده لضمان الجودة الإنتاجية: فلا توجد حالياً اختبارات واجهة متصفح آلية (`Playwright`) تغطي RTL/LTR وLight/Dark و320–1440px، ولا توجد تقارير تغطية (`pytest-cov`) أو بوابات فحص أمني آلية في CI، كما لا توجد اختبارات مخصصة بعد للميزات المضافة مؤخراً (مثل `POST /api/export/content` و`ExternalResearchAgent` ووضع الزائر على `/`).

تؤسس هذه الخطة لهرم اختباري متكامل ومجاني 100% يعمل محلياً وفي GitHub Actions العام، مع قاعدة صارمة: **لا يُعلن نجاح أي اختبار أو نسبة تغطية إلا برقم فعلي مرتبط بـ Commit SHA محدد.**

---

## 3. الأهداف وغير الأهداف (Goals & Non-Goals)

### الأهداف (Goals)
1. توحيد استراتيجية الاختبار عبر جميع الخطط التسع الأخرى تحت بوابات قبول رقمية واضحة.
2. سد فجوات الاختبار للميزات الحديثة (`ExternalResearchAgent`, `export_service.py`, `guest chat`, `portal_gate`, `HybridProvider`).
3. بناء حزمة اختبارات واجهة وتجربة مستخدم بـ **Playwright** (مفتوح المصدر `0 USD`) تشمل العربية RTL والإنجليزية LTR، الفاتح والداكن، والأحجام من 320 إلى 1440px، وإمكانية الوصول (`axe-core`).
4. تأسيس مجموعة تقييم معيارية معنونة (Arabic/English Golden Dataset) لقياس جودة الاسترجاع، صحة الاستشهادات، الامتناع عن الهلوسة، والتعامل مع التعارضات.
5. تشغيل الاختبارات دون أي استدعاء مدفوع أو استنزاف لحصص Gemini/Groq عبر المحاكاة (Mocks/Fakes) في CI.

### غير الأهداف (Non-Goals)
- لا تعتمد الخطة على منصات اختبار سحابية مدفوعة (BrowserStack / Sauce Labs / Percy المدفوعة).
- لا تعتمد الاختبارات الآلية في CI على استدعاءات حية لـ Gemini أو Groq (لتجنب نفاد الحصة المجانية وعدم استقرار الاختبارات).

---

## 4. خط الأساس الحالي في المستودع (Existing Repository Baseline)

| المكوّن | المسار في المستودع | الحالة الفعلية | الملاحظة والفجوة |
|---|---|---|---|
| حزمة اختبارات `pytest` | `tests/test_*.py` (55 ملفاً + `benchmarks/test_v102_intelligence_reality_benchmark.py`) | متحقق في الكود بالمراجعة | تغطي الكثير من الميزات التاريخية (v6–v10.5)؛ لم يُتحقق من تشغيلها بعد آخر التعديلات في هذه الجلسة التخطيطية |
| بيانات التقييم الثنائي | `tests/data/v101_bilingual_evaluation.json` (1,722 بايت) | متحقق في الكود بالمراجعة | صغيرة الحجم؛ تحتاج توسعة لمجموعة معنونة شاملة للادعاءات والمصادر |
| اختبار الدخان | `scripts/smoke_test.py` | متحقق في الكود بالمراجعة | يحتاج ربطاً آلياً بعد بناء Docker |
| التكامل المستمر | `.github/workflows/ci.yml` | متحقق في الكود بالمراجعة | يشغّل `pytest -q --tb=short` فقط دون تغطية كود أو Playwright أو فحص أمني |
| اختبارات الميزات الأخيرة (`31bdbe5`–`ad0a69e`) | `export_service.py`, `external_research.py`, `guest /api/chat` | **ناقصة / غير مغطاة كفاية** | تحتاج اختبارات وحدة وتكامل وأمان مخصصة |

---

## 5. القدرات الحالية المتحققة (Verified Existing Capabilities)

- بنية اختبارات `pytest` + `httpx` منظمة ومهيأة للتشغيل المحلي وفي GitHub Actions بدون مفاتيح API خارجية.
- وجود اختبارات مخصصة لعزل النطاقات (`test_v101_access_scopes.py`), الأمان وRAG (`test_v103_security_and_rag_hardening.py`), منع التكرار (`test_v95_dedup.py`), ومحدد الدخول (`test_v95_login_ratelimit.py`).

---

## 6. الفجوات والمخاطر الحالية (Current Gaps & Risks)

1. **غياب اختبارات Playwright الشاملة (عالية):** لا يوجد اختبار متصفح آلي لرحلات المستخدم، RTL/LTR، إمكانية الوصول، أو الشاشات الصغيرة 320px (مطلوب صراحة في `YAI-UI-PLAN-001`).
2. **تغطية غير مقاسة (متوسطة):** لا يوجد قياس `pytest-cov` ولا حد أدنى إلزامي للتغطية في CI.
3. **غياب اختبارات للميزات الجديدة (عالية):** التصدير (`docx/xlsx/pptx/pdf/qr`), البحث الخارجي (`ExternalResearchAgent` مع محاكاة SSRF/Timeout/429), وتوجيه `portal_gate` لـ `/login`.
4. **اختبارات تعتمد أحياناً على حالة مشتركة (متوسطة):** خطر تداخل بيانات SQLite بين الاختبارات إذا لم تُستخدم قواعد مؤقتة معزولة (`tmp_path`).
5. **خطر استهلاك حصة API المجانية أثناء التطوير (متوسطة):** غياب سياسة واضحة تفصل اختبارات CI الصامتة (Mocked) عن اختبارات التكامل الحية الاختيارية (Manual Live Smoke).

---

## 7. المعمارية المستهدفة (Target Architecture)

تعتمد المنظومة على **6 طبقات اختبار متدرجة (Testing Pyramid & Quality Gates)** بتكلفة `0 USD`:
1. **الطبقة 1 — التحليل الثابت وفحص الأسرار (Static & Security Gates):** `ruff` (أسلوب الكود) + `bandit` (أمان Python) + `pip-audit` (ثغرات الحزم) + `gitleaks` (منع تسرب الأسرار) + فحص الروابط في التوثيق.
2. **الطبقة 2 — اختبارات الوحدة (Unit Tests):** اختبار كل خدمة معزولة (`chunker`, `normalizer`, `claim_grounding`, `export_service`, `safe_egress`, `rate_limiter`, `auth_service`) باستخدام قواعد بيانات مؤقتة `tmp_path` ومزودين وهميين (Mock Providers).
3. **الطبقة 3 — اختبارات التكامل وعقود API (API & Contract Tests):** التحقق من كل نقطة في `routes.py`, `intelligence.py`, `training.py`, `models.py`, `graph.py` عبر `httpx.AsyncClient`/`TestClient` مع التحقق من أكواد HTTP ومصفوفة RBAC وعزل المستخدمين (BOLA).
4. **الطبقة 4 — اختبارات الواجهة والوصول (Playwright E2E & A11y):** تشغيل Chromium مجاناً في CI لاختبار الدخول، المحادثة، رفع المستند، التصدير، RTL/LTR، Light/Dark، العرض `320px/768px/1440px`، وفحص `axe-core` لـ WCAG 2.2 AA.
5. **الطبقة 5 — التقييم المعياري للذكاء والمصادر (Bilingual AI & RAG Benchmark):** مجموعة معنونة من 100+ سؤال (عربي/إنجليزي) تقيس: دقة الاسترجاع (`Recall@5`), صحة الاستشهاد (`Citation Precision`), نسبة الامتناع الصحيح في وضع المستند المحدد، وكشف التعارضات.
6. **الطبقة 6 — اختبارات الأداء والتعافي (Load & Recovery Smoke):** اختبار حمل خفيف بـ `locust` أو `pytest-benchmark` محلياً + اختبار استعادة النسخة الاحتياطية لـ SQLite.

---

## 8. المخططات المعمارية (Architecture Diagrams)

```mermaid
flowchart LR
    PR["Pull Request / Commit"] --> G1["Gate 1: Ruff + Bandit + pip-audit + Gitleaks"]
    G1 --> G2["Gate 2: Pytest Unit & API Integration + Coverage (Mocked AI)"]
    G2 --> G3["Gate 3: Security & Isolation Suite (BOLA, SSRF, Auth, Rate Limit)"]
    G3 --> G4["Gate 4: Playwright E2E (AR/EN, RTL/LTR, Light/Dark, 320-1440px, A11y)"]
    G4 --> G5["Gate 5: Bilingual RAG & Citation Benchmark + Docker Smoke"]
    G5 --> REL["Release Report Tagged with Exact Commit SHA"]
```

---

## 9. مسؤوليات المكونات (Component Responsibilities)

| المكون | المسؤولية |
|---|---|
| `tests/unit/*` | اختبارات وحدات سريعة معزولة (تنفذ خلال ثوانٍ) |
| `tests/integration/*` | اختبارات نقاط API وعقود JSON وعزل المستخدمين |
| `tests/security/*` | اختبارات SSRF، BOLA، إبطال التوكنات، وحقن التعليمات |
| `tests/e2e/*` (مخطط — Playwright) | اختبارات المتصفح واللقطات البصرية والوصول |
| `tests/benchmarks/*` | مجموعة التقييم العربية/الإنجليزية لـ RAG والاستشهادات |
| `.github/workflows/ci.yml` | تنفيذ البوابات الآلية على كل PR ودمج في `main` |

---

## 10. أدوار المستخدمين والصلاحيات (User Roles & Permissions)

- `developer`: يكتب اختبارات الوحدة والتكامل لكل تغيير ولا يُسمح له بالدمج دون نجاح CI.
- `trainer`: يساهم في بناء وتحديث أسئلة مجموعة التقييم العربية/الإنجليزية (Golden Dataset) والتحقق من دقة المعرفة.
- `admin` / المالك: يعتمد بوابات الإصدار وتقارير الجودة المرتبطة بـ Commit SHA قبل أي إعلان جاهزية.

---

## 11. رحلات المستخدم (User Journeys)

1. **مطور يفتح Pull Request:** يشغل GitHub Actions البوابات 1–4 تلقائياً بتكلفة `0 USD` ويعلق بنتيجة الاختبارات والتغطية ولقطات Playwright عند الفشل.
2. **المالك يراجع جاهزية إصدار جديد:** يطّلع على تقرير جودة موحد يحوي رقم Commit SHA، عدد الاختبارات الناجحة والفاشلة، نسبة التغطية، ونتيجة الاختبار المعياري العربي/الإنجليزي، دون أي أرقام ثابتة قديمة.

---

## 12. شاشات الواجهة والتفاعلات (UI Screens & Interactions)

- لا يتطلب نظام QA شاشة منفصلة للمستخدم النهائي؛ بل يختبر شاشات [YAI-UI-PLAN-001](https://www.google.com/search?q=UNIFIED_UI_UX_REBUILD_PLAN.md) ويعرض ملخص الحالة للمطورين في GitHub Actions Artifacts وملف تقارير الإصدار.

---

## 13. عقود واجهات البرمجة (API Contracts)

- تتحقق اختبارات العقود من تطابق الاستجابات الفعلية مع مخططات Pydantic/OpenAPI لكل من `/api/*`, `/api/intelligence/*`, `/api/training/*`, `/api/models/*`, `/api/graph/*`.
- إضافة عقد موحد لاستجابات الأخطاء (`400`, `401`, `403`, `404`, `422`, `429`, `500`) للتأكد من عدم تسريب Stack Traces في الإنتاج.

---

## 14. نماذج البيانات (Data Models)

- **ملف معيار التقييم (Golden Dataset JSON):**
```json
{
  "id": "ar_doc_001",
  "language": "ar",
  "mode": "document",
  "query": "...",
  "expected_grounding": "grounded | abstained",
  "required_source_ids": ["..."],
  "forbidden_claims": ["..."]
}
```
- جميع اختبارات قاعدة البيانات تستخدم SQLite مؤقت معزول لكل اختبار لمنع التلوث بين الاختبارات.

---

## 15. الأمن والخصوصية (Security & Privacy)

- استخدام بيانات اختبار اصطناعية فقط (Synthetic Test Data)؛ ممنوع استخدام بيانات طلاب حقيقية أو مفاتيح API حقيقية داخل `tests/`.
- حظر أي استدعاء شبكي خارجي غير محاكى أثناء تشغيل `pytest` الافتراضي (عبر حظر الـ sockets أو Mocking) لضمان عدم استهلاك حصة Gemini/Groq بالخطأ.

---

## 16. معالجة الأخطاء والتعافي (Failure Handling)

- عند فشل اختبار Playwright في CI: حفظ لقطة الشاشة (Screenshot) وملف Trace كـ Artifact مجاني في GitHub Actions لمدة 7 أيام لتسهيل التصحيح.
- عند اكتشاف اختبار متقلب (Flaky Test): عزله وإصلاح سببه الجذري خلال 48 ساعة بدلاً من تجاهله.

---

## 17. القابلية للمراقبة والتتبع (Observability)

- توليد تقرير JUnit XML وتقرير تغطية `coverage.xml` في كل تشغيل CI.
- تتبع تاريخ نتائج التقييم المعياري العربي/الإنجليزي عبر الإصدارات لمراقبة أي تراجع في دقة الاسترجاع أو الاستشهاد.

---

## 18. الأداء وقابلية التوسع (Performance & Scalability)

- إبقاء زمن تشغيل اختبارات الوحدة والتكامل السريعة `< 3 دقائق` في GitHub Actions لتشجيع التشغيل المستمر.
- فصل اختبارات Playwright الكاملة والاختبار المعياري الثقيل في Job موازٍ أو عند الدمج إلى `main`.

---

## 19. استراتيجية الاختبار (Testing Strategy)

- تغطية مستهدفة تدريجية: `>= 75%` لخدمات النواة والأمن والمصادر والمعرفة، و`100%` لمسارات المصادقة والعزل وSSRF.
- إلزامية وجود اختبار واحد على الأقل لكل إصلاح خطأ (Regression Test per Bug Fix).

---

## 20. معايير القبول (Acceptance Criteria)

1. تشغيل `pytest` الكامل بنسبة نجاح 100% في CI مع عزل قواعد البيانات المؤقتة.
2. تفعيل `ruff` و`bandit` و`pip-audit` و`gitleaks` و`pytest-cov` في `.github/workflows/ci.yml`.
3. تغطية Playwright للمسارات الحرجة (الدخول، المحادثة، رفع المستند، التصدير، RTL/LTR، Light/Dark، 320px و1440px).
4. تغطية اختبارية للميزات الحديثة (`export_service`, `external_research`, `guest chat`, `portal_gate`).
5. وجود مجموعة تقييم معنونة (50+ حالة عربية و50+ حالة إنجليزية) مع تقرير مرتبط بـ Commit SHA.

---

## 21. الاعتماديات وعقود التكامل (Dependencies & Integration Contracts)

- تتقاطع `YAI-QA-PLAN-001` كبوابة تحقق إلزامية لجميع الخطط التسع الأخرى، وخاصة مسار `G` في `YAI-UI-PLAN-001` ومسار `S7` في `YAI-SOURCE-PLAN-001`.

---

## 22. مسارات العمل المتوازية (Parallel Workstreams)

| المسار | المسؤولية |
|---|---|
| `QA1` — توحيد Pytest والتغطية | عزل القواعد المؤقتة، إضافة `pytest-cov` وتغطية الميزات الجديدة |
| `QA2` — أتمتة Playwright والوصول | بناء اختبارات المتصفح والاستجابة وWCAG 2.2 AA |
| `QA3` — التقييم المعياري الثنائي | بناء مجموعة التقييم العربية/الإنجليزية لـ RAG والاستشهادات |
| `QA4` — بوابات CI الأمنية | دمج `ruff`, `bandit`, `pip-audit`, `gitleaks`, وDocker Smoke |

---

## 23. مراحل التنفيذ (Implementation Phases)

- **المرحلة 1:** تحديث CI بالفحص الثابت والأمني والتغطية + اختبارات الميزات الجديدة (`export`, `external_research`, `portal_gate`).
- **المرحلة 2:** بناء حزمة Playwright E2E والوصول بالتوازي مع تنفيذ `YAI-UI-PLAN-001`.
- **المرحلة 3:** إتمام مجموعة التقييم المعياري 100+ حالة واختبار الحمل والاستعادة قبل `2027-10-10`.

---

## 24. ملكية الملفات والوحدات (File & Module Ownership)

- `tests/*`, `pytest.ini`, `scripts/smoke_test.py`, وأجزاء الاختبار في `.github/workflows/ci.yml`.

---

## 25. المخاطر والتخفيف (Risks & Mitigations)

| الخطر | الأثر | التخفيف |
|---|---|---|
| بطء أو فشل Playwright في بيئة محدودة | متوسط | تشغيل Chromium Headless فقط واستخدام Caching للمتصفح في GitHub Actions |
| تسرب استدعاءات API حقيقية أثناء الاختبار | مرتفع | حظر الشبكة الخارجية في اختبارات الوحدة واستخدام Fixtures محاكاة افتراضية |

---

## 26. خارج النطاق (Out of Scope)

- أدوات QA تجارية مدفوعة أو أجهزة اختبار سحابية مدفوعة.

---

## 27. تعريف الإنجاز (Definition of Done)

- اجتياز جميع البوابات الخمس في القسم 8 تلقائياً في GitHub Actions مع توثيق النتيجة الفعلية وCommit SHA.

---

## 28. الأسئلة المفتوحة والقرارات المطلوبة (Open Questions & Decisions Required)

1. **قرار المالك 1:** هل نعتمد `75%` كحد أدنى إلزامي لتغطية الكود (`pytest-cov`) يمنع الدمج عند النزول عنه؟
2. **قرار المالك 2:** هل تفضل تشغيل اختبارات Playwright على كل Pull Request أم عند الدمج إلى `main` + تشغيل ليلي (Nightly)؟

---

## 29. فحص شرط صفر التكلفة وسير عمل مساعد Gemini (Mandatory Zero-Cost Audit)

### جدول التكلفة للمكونات
| العنصر | الحل المقترح | التكلفة | تصنيف التكلفة | حدود الاستخدام | البديل المجاني/المحلي |
|---|---|---|---|---|---|
| اختبارات الوحدة والتكامل | `pytest`, `httpx`, `pytest-cov` | `0 USD` | مجاني بالكامل ومفتوح المصدر | لا توجد حدود | `unittest` المدمج في Python |
| اختبارات المتصفح والوصول | `Playwright` (Chromium) + `axe-core` | `0 USD` | مجاني بالكامل ومفتوح المصدر | يستهلك مساحة ذاكرة/قرص مؤقتة أثناء التشغيل | تشغيل محلي على جهاز المطور |
| التحليل الثابت وفحص الأمان | `ruff`, `bandit`, `pip-audit`, `gitleaks` | `0 USD` | مجاني بالكامل ومفتوح المصدر | لا توجد حدود | فحص محلي قبل الـ Commit |
| بيئة التنفيذ CI | GitHub Actions (Public Repo Standard Runners) | `0 USD` | مجاني بشروط (مستودع عام) | Standard Runners مجانية بلا حد للمستودع العام؛ Cache 10GB | تشغيل محلي كامل (`pytest` + `playwright`) |
| اختبارات الحمل | `locust` (مفتوح المصدر) محلياً | `0 USD` | مجاني بالكامل ومفتوح المصدر | محلي على جهاز المطور | سكربت `httpx` متزامن |
| مساعد التطوير (Gemini) | اقتراح حالات اختبار حافة وتحليل فشل CI وتوليد أسئلة التقييم | `0 USD` ضمن الحصة | مجاني ضمن حصة استخدام محدودة | مفتاح بيئي محلي فقط؛ لا يُستخدم داخل تشغيل `pytest` الآلي | كتابة يدوية / Ollama محلي |

### إجابات أسئلة الاعتماد الستة الإلزامية
1. **هل يمكن بناء هذا الجزء بتكلفة صفر؟** نعم، 100% بأدوات مفتوحة المصدر وGitHub Actions للمستودع العام.
2. **هل جميع الخدمات المقترحة مجانية فعلاً؟** نعم، بالكامل.
3. **هل توجد حدود أو قيود للحصة المجانية؟** GitHub Actions مجاني بلا حد للمستودع العام على Standard Runners (مع حد 10GB للـ Cache)، ويجب إبقاء الاختبارات محاكاة لعدم استهلاك حصة Gemini/Groq.
4. **هل يمكن تشغيل الجزء محلياً عند انقطاع الخدمات الخارجية؟** نعم، كل أدوات `pytest` و`Playwright` و`ruff` و`bandit` تعمل محلياً 100% دون إنترنت.
5. **هل توجد تكلفة مخفية أو اعتماد على خدمة مدفوعة؟** لا توجد أي تكلفة مخفية.
6. **هل يستطيع المالك تشغيل النظام دون دفع أي مبلغ؟** نعم، بالكامل.

---

## Status reconciliation — 2026-12-26

For the current cross-plan implementation state, verified code evidence, CI boundaries, and remaining release gates, see [IMPLEMENTATION_STATUS_2026-12-26.md](IMPLEMENTATION_STATUS_2026-12-26.md). This status addendum supersedes older baseline/status statements in this document where they conflict; it does not mark the plan complete or certify production readiness.
