# Yemen AI — Unified Developer Experience, API Platform & Integration Plan

> **Document ID:** `YAI-DEVELOPER-PLAN-001`  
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
| معرف الوثيقة (Document ID) | `YAI-DEVELOPER-PLAN-001` |
| العنوان الرسمي | Unified Developer Experience, API Platform & Integration Architecture |
| الإصدار والحالة | `1.0.0` — خطة هندسية قيد المراجعة (مرحلة التخطيط فقط) |
| المالك والمنظومة | Mohammed Ghaleb Alaosimi — Yemen AI / M.GH.AL |
| النطاق | توحيد وإصدار واجهات API (Versioning & OpenAPI)، عقود الأخطاء الموحدة، مفاتيح API المقيدة النطاق، خدمة التصدير المتعدد (`/api/export/content`)، أدوات التطوير المحلي وOnboarding، وتكامل مساعد Gemini للتطوير |
| المستودع المرجعي | `https://github.com/mghalaosimi-web/yemen-ai` (`main` @ `49ab497`) |
| المخطط المرجعي | [docs/diagrams/yai-unified-system-architecture.svg](https://www.google.com/search?q=diagrams%2Fyai-unified-system-architecture.svg) |

---

## 2. الملخص التنفيذي (Executive Summary)

تحدد هذه الوثيقة معمارية منصة المطورين وتجربة التطوير والتكامل البرمجي في **Yemen AI** بتكلفة **0 USD**. يضم المستودع الحالي سطح API واسعاً (أكثر من 60 نقطة نهاية عبر 6 ملفات موجهات في `app/api/routes.py` و`backend/api/*`) مع خدمة تصدير متعددة الصيغ (`backend/services/export_service.py`: `docx`, `xlsx`, `pptx`, `pdf`, `qr`) وجدول `api_keys` في قاعدة البيانات.

كشف الفحص الفعلي للكود 5 فجوات جوهرية في تجربة المطور ومنصة API: (1) غياب إصدار موحد للمسارات (`/api/v1/...`) ووجود تداخل بين `/api/chat` و`/api/intelligence/chat`، (2) وجود `backend/api/knowledge_v101.py` غير مركب في `app/main.py`، (3) وجود جدول `api_keys` في `app/data/database.py` **دون أي نقاط API لإصدار أو إبطال أو المصادقة بمفاتيح API**، (4) غياب غلاف خطأ موحد (`ErrorEnvelope`) ومخططات استجابة Pydantic صريحة لكثير من المسارات مما يضعف جودة توثيق OpenAPI التلقائي، و(5) غياب دليل تشغيل وتطوير قياسي يدمج **مساعد Gemini للتطوير** بأمان ضمن الحصة المجانية.

---

## 3. الأهداف وغير الأهداف (Goals & Non-Goals)

### الأهداف (Goals)
1. توحيد وتوثيق جميع نقاط API في مخطط OpenAPI 3.1 دقيق ومجاني (مدمج في FastAPI على `/docs` و`/redoc` مع تقييده في الإنتاج حسب سياسة الأمن).
2. فرض غلاف خطأ موحد (`ErrorEnvelope`) ومخططات Pydantic للطلب والاستجابة عبر كل الموجهات.
3. تفعيل إدارة **مفاتيح API المقيدة بالنطاق (Scoped API Keys)** باستخدام جدول `api_keys` القائم مع التجزئة الآمنة (`SHA-256`) وحدود المعدل.
4. تنظيم وتوسيع خدمة التصدير (`/api/export/content`) وربطها بالرسوم البيانية (`matplotlib`) مع حماية حجم المخرجات.
5. توحيد تجربة المطور (DX): إعداد بيئة محلية في أقل من 5 دقائق، مع دليل عملي لاستخدام **مساعد Gemini** في التحليل والمراجعة والاختبار والتوثيق بتكلفة `0 USD`.

### غير الأهداف (Non-Goals)
- لا تشمل الخطة بوابات API تجارية مدفوعة (مثل Apigee / Kong Enterprise / AWS API Gateway المدفوعة).
- لا تشمل الخطة بناء متجر إضافات (Marketplace) أو بوابة فوترة لمفاتيح API في هذه المرحلة.

---

## 4. خط الأساس الحالي في المستودع (Existing Repository Baseline)

| المكوّن | المسار في المستودع | الحالة الفعلية | الملاحظة والفجوة |
|---|---|---|---|
| الموجه الرئيسي | `app/api/routes.py` | متحقق في الكود بالمراجعة (45 مساراً تحت `/api`) | يخلط بين المصادقة والمحادثة والمستندات والبيانات والمستخدمين والتصدير في ملف واحد (24.6KB) |
| موجهات الخلفية | `backend/api/intelligence.py`, `training.py`, `models.py`, `graph.py` | متحقق في الكود بالمراجعة | مركبة في `app/main.py`؛ تفتقر لبعض `response_model` الصريحة |
| موجه المعرفة v10.1 | `backend/api/knowledge_v101.py` | **موجود غير مركب** | غير مضاف في `app/main.py`؛ يحتاج قرار دمج وتأمين |
| خدمة التصدير | `backend/services/export_service.py` + `POST /api/export/content` | متحقق في الكود بالمراجعة | تدعم `docx`, `xlsx`, `pptx`, `pdf` (بعربي مضبوط عبر `arabic-reshaper` و`python-bidi`), و`qr`؛ محصورة حالياً بالمسجلين |
| جدول مفاتيح API | `app/data/database.py` (`api_keys`) | **جدول موجود بلا مسارات** | لا يوجد مسار إنشاء/حذف/تحقق لمفاتيح API في الكود الحالي |
| مرجع المطورين | `knowledge_seed/14_developer_reference/*` | متحقق في الكود بالمراجعة | ملفات موجزة (~220 بايت لكل ملف) تحتاج إثراءً وتحديثاً مع المعمارية الجديدة |

---

## 5. القدرات الحالية المتحققة (Verified Existing Capabilities)

- توليد OpenAPI تلقائي مدمج في FastAPI مع واجهتي Swagger UI وReDoc بتكلفة `0 USD`.
- تصدير محلي متعدد الصيغ (`docx`, `xlsx`, `pptx`, `pdf`, `qr`) بمكتبات Python مفتوحة المصدر 100% دون أي خدمة خارجية.
- دعم CORS القابل للتكوين عبر `YEMEN_AI_CORS_ORIGINS` للربط مع واجهات أو عملاء مصرح بهم.

---

## 6. الفجوات والمخاطر الحالية (Current Gaps & Risks)

1. **تضخم ملف `app/api/routes.py` (متوسطة):** جمع 45 مساراً في ملف واحد يصعّب العمل المتوازي ويزيد احتمالية تضارب الدمج (Merge Conflicts).
2. **غياب `response_model` وغلاف خطأ موحد (متوسطة):** يعيق توليد عملاء برمجيين موثوقين (SDK/TypeScript types) ويُنتج استجابات خطأ غير متسقة.
3. **جدول `api_keys` غير مفعل (متوسطة):** وجود بنية جدول بلا دورة حياة تشفير وإبطال وتدقيق.
4. **ازدواجية `/api/chat` و`/api/intelligence/chat` (متوسطة):** غياب توثيق واضح للفرق بينهما يسبب التباساً للواجهة والمطورين.
5. **غياب حماية على `/docs` في الإنتاج (منخفضة/متوسطة):** ترك Swagger UI مفتوحاً للجميع في الإنتاج يكشف كامل خريطة نقاط الإدارة.

---

## 7. المعمارية المستهدفة (Target Architecture)

1. **استراتيجية الإصدارات والهيكلة (API Versioning & Modular Routers):**
   - الحفاظ على التوافق الخلفي الكامل لمسارات `/api/*` القائمة (دون كسر الواجهة الحالية)، مع تقديم مسارات معيارية مقسمة حسب المجال تحت `/api/v1/{auth,chat,documents,knowledge,training,models,graph,exports,admin,notifications}`.
   - توضيح العلاقة: `/api/chat` هو الواجهة الموحدة للمستخدمين والواجهات، بينما `/api/intelligence/*` هي واجهة التشخيص والعمليات المتقدمة للمطورين.
2. **غلاف الخطأ الموحد (`ErrorEnvelope`):**
```json
{
  "error": {
    "code": "QUOTA_EXCEEDED | UNAUTHORIZED | FORBIDDEN | NOT_FOUND | VALIDATION_ERROR | INTERNAL_ERROR",
    "message": "رسالة واضحة للمستخدم",
    "request_id": "req_12345",
    "details": {}
  }
}
```
3. **منصة مفاتيح API المقيدة (`Scoped API Keys`):**
   - إصدار مفاتيح بصيغة `yai_live_<prefix>_<secret>` يُعرض مرة واحدة فقط عند الإنشاء، ويُخزن منه `key_prefix` و`sha256(secret)` فقط في جدول `api_keys`.
   - كل مفتاح مرتبط بنطاقات صريحة (`chat:read`, `documents:write`, `export:create`) وتاريخ انتهاء وحد معدل خاص.
4. **بروتوكول تجربة المطور + مساعد Gemini (`Zero-Cost DX`):**
   - ملف `Makefile` / سكربت موحد محلي (`setup`, `run`, `test`, `lint`, `security-check`, `export-openapi`).
   - دليل موثق لاستخدام مفتاح Gemini الخاص بالمالك عبر متغير بيئة محلي (`GEMINI_DEV_API_KEY`) للمساعدة في تحليل المستودع، مراجعة PRs، توليد الاختبارات، وتحديث التوثيق مع فحص الحصة المجانية قبل كل مهمة.

---

## 8. المخططات المعمارية (Architecture Diagrams)

```mermaid
flowchart LR
    CLI["External Client / Portal / Script"] --> GW["FastAPI API Gateway + ErrorEnvelope + Request ID"]
    GW --> AUTH["Session Cookie / Bearer / Scoped API Key (SHA-256)"]
    AUTH --> R1["/api/v1/chat & /exports"]
    AUTH --> R2["/api/v1/knowledge & /training"]
    AUTH --> R3["/api/v1/models & /graph"]
    AUTH --> R4["/api/v1/admin & /notifications"]
    GW --> DOCS["OpenAPI 3.1 Spec (Auto-Generated, 0 USD)"]
    DEV["Developer + Gemini Dev Assistant (Free Quota, Local Env Only)"] -.-> DOCS
```

---

## 9. مسؤوليات المكونات (Component Responsibilities)

| المكون | المسؤولية |
|---|---|
| `API Router Registry` | تنظيم الموجهات، إصدارات API، وغلاف الأخطاء الموحد |
| `APIKeyService` (مخطط) | إنشاء، تجزئة، تحقق، تدوير، وإبطال مفاتيح API المقيدة |
| `ExportService` (`backend/services/export_service.py`) | توليد ملفات `docx`, `xlsx`, `pptx`, `pdf`, `qr` ورسوم `matplotlib` محلياً |
| `OpenAPI & SDK Generator` | تصدير `openapi.json` للتحقق الآلي في CI وتوليد توثيق المطورين |
| `Gemini Dev Workflow Docs` | ضوابط وأوامر استخدام مساعد Gemini محلياً بتكلفة `0 USD` |

---

## 10. أدوار المستخدمين والصلاحيات (User Roles & Permissions)

- `developer`: الوصول لتوثيق OpenAPI، إنشاء مفاتيح API بنطاقات تطويرية مصرح بها، فحص `/api/admin/runtime`.
- `admin`: إدارة وإبطال أي مفتاح API، تفعيل/تعطيل `/docs` في الإنتاج، وإعداد CORS.
- `user`: استخدام نقاط التصدير `/api/export/content` لمحتواه الخاص (مع قرار المالك بخصوص الزوار).

---

## 11. رحلات المستخدم (User Journeys)

1. **مطور جديد ينضم للمشروع:** ينسخ المستودع -> يشغل بيئة Python المحلية -> يطلع على OpenAPI المحلي -> يفتح اختباراً ويشغل `pytest` -> يستعين بمساعد Gemini (بمفتاح بيئي محلي ضمن الحصة المجانية) لمراجعة الشيفرة قبل فتح PR.
2. **طالب يصدر ملخص محادثة إلى Word/PDF:** يضغط زر التصدير في الواجهة -> يستدعي `POST /api/export/content` -> يولّد `export_service.py` ملفاً عربياً سليماً (مشكّل ومضبوط الاتجاه بـ `arabic-reshaper` و`python-bidi`) ويعيده للتنزيل خلال ثوانٍ بصفر تكلفة.

---

## 12. شاشات الواجهة والتفاعلات (UI Screens & Interactions)

ضمن بوابة المطور في [YAI-UI-PLAN-001](https://www.google.com/search?q=UNIFIED_UI_UX_REBUILD_PLAN.md):
- **قسم مفاتيح API:** إنشاء مفتاح (مع نافذة "انسخ المفتاح الآن — لن يُعرض مجدداً")، جدول المفاتيح بالبادئة وتاريخ الانتهاء وآخر استخدام، وزر إبطال فوري.
- **مستكشف التوثيق والحالة:** رابط داخلي لـ `/docs` (للمخولين) وملخص حالة نقاط API وحالة التصدير.

---

## 13. عقود واجهات البرمجة (API Contracts)

- **نقاط التصدير القائمة:**
  - `POST /api/export/content` — يقبل `{ "format": "docx|xlsx|pptx|pdf|qr", "title": "...", "content": "..." }` ويعيد الملف ثنائياً مع `Content-Disposition`.
  - `GET /api/export/activities.csv` — تصدير الأنشطة للمخولين.
- **نقاط مفاتيح API المقترحة (تعتمد على جدول `api_keys` القائم):**
  - `POST /api/v1/developer/keys` (`admin`, `developer`) — إنشاء مفتاح مقيد النطاق.
  - `GET /api/v1/developer/keys` (`admin`, `developer`) — عرض المفاتيح (بادئة فقط، بدون السر).
  - `DELETE /api/v1/developer/keys/{key_id}` (`admin`, `developer`) — إبطال فوري.

---

## 14. نماذج البيانات (Data Models)

- جدول `api_keys` القائم في `app/data/database.py` (توسيعه لاحقاً بحقول: `key_prefix`, `key_hash`, `owner_username`, `scopes_json`, `rate_limit_rpm`, `expires_at`, `revoked_at`, `last_used_at`).

---

## 15. الأمن والخصوصية (Security & Privacy)

- عدم تخزين مفاتيح API نصياً أبداً؛ استخدام `SHA-256` ومقارنة زمن ثابت (`hmac.compare_digest`).
- تقييد حجم المحتوى المرسل إلى `POST /api/export/content` (مثلاً 200KB نص) لمنع استهلاك الذاكرة في توليد PDF/PPTX.
- تقييد الوصول إلى `/docs` و`/openapi.json` في الإنتاج (`YEMEN_AI_ENV=production`) على `admin` و`developer` أو تعطيلهما بمتغير بيئة `YEMEN_AI_ENABLE_DOCS=false`.

---

## 16. معالجة الأخطاء والتعافي (Failure Handling)

- فشل توليد خط عربي في `reportlab` (عند غياب ملف الخط): التراجع النظيف لخط بديل متاح وتسجيل تحذير واضح للمطور.
- مفتاح API منتهي أو ملغى: إرجاع `401` بغلاف خطأ موحد وتسجيل محاولة الاستخدام.

---

## 17. القابلية للمراقبة والتتبع (Observability)

- إضافة ترويسة `X-Request-ID` لكل استجابة API لربط طلبات المطورين بسجلات الخادم.
- تتبع عدد عمليات التصدير حسب الصيغة وعدد استخدامات كل مفتاح API.

---

## 18. الأداء وقابلية التوسع (Performance & Scalability)

- توليد ملفات التصدير بالذاكرة (`BytesIO`) أو تنظيف الملفات المؤقتة فوراً لمنع امتلاء القرص.
- دعم `Pagination` (`limit`, `offset`) في جميع نقاط القوائم (`/api/knowledge`, `/api/activities`, `/api/system/events`, `/api/users`).

---

## 19. استراتيجية الاختبار (Testing Strategy)

- اختبار تصدير كل الصيغ الخمس (`docx`, `xlsx`, `pptx`, `pdf`, `qr`) مع نص عربي وإنجليزي والتحقق من صحة الملفات الناتجة.
- اختبار دورة حياة مفاتيح API (إنشاء، استخدام، رفض نطاق غير مصرح به، إبطال).
- اختبار تطابق مخطط OpenAPI مع العقود الموثقة في CI.

---

## 20. معايير القبول (Acceptance Criteria)

1. تطبيق `ErrorEnvelope` و`X-Request-ID` على جميع نقاط API.
2. تقسيم `app/api/routes.py` إلى وحدات مجالية واضحة دون كسر أي مسار قائم.
3. تفعيل `api_keys` بالتجزئة والانتهاء والإبطال مع اختبارات كاملة.
4. تغطية اختبارية كاملة لـ `POST /api/export/content` بكل الصيغ العربية/الإنجليزية.
5. توثيق دليل المطور وسير عمل مساعد Gemini بصفر تكلفة.

---

## 21. الاعتماديات وعقود التكامل (Dependencies & Integration Contracts)

- تعتمد على `YAI-SECURITY-PLAN-001` في المصادقة وتجزئة المفاتيح وتقييد `/docs`.
- تخدم `YAI-UI-PLAN-001` بعقود استجابة وأخطاء ثابتة وموثقة.

---

## 22. مسارات العمل المتوازية (Parallel Workstreams)

| المسار | المسؤولية |
|---|---|
| `DX1` — هيكلة الموجهات وOpenAPI | تقسيم `routes.py`، إضافة `ErrorEnvelope`, `X-Request-ID`, و`response_model` |
| `DX2` — مفاتيح API المقيدة | تنفيذ `APIKeyService` ومسارات `/api/v1/developer/keys` |
| `DX3` — التصدير وتوثيق المطور | تعزيز `export_service.py` (و`matplotlib`) وتحديث `knowledge_seed/14_developer_reference/` |

---

## 23. مراحل التنفيذ (Implementation Phases)

- **المرحلة 1:** غلاف الأخطاء الموحد، `X-Request-ID`، واختبارات التصدير.
- **المرحلة 2:** تقسيم الموجهات وتفعيل `api_keys` المقيدة وتأمين `/docs` في الإنتاج.
- **المرحلة 3:** إضافة `Pagination` الشامل وتصدير الرسوم البيانية قبل `2027-10-10`.

---

## 24. ملكية الملفات والوحدات (File & Module Ownership)

- `app/api/routes.py` (توجيه وتنسيق مع الخطط المالكة للمجال), `backend/services/export_service.py`, `knowledge_seed/14_developer_reference/*`, والوحدات المقترحة `backend/services/api_key_service.py` و`app/api/errors.py`.

---

## 25. المخاطر والتخفيف (Risks & Mitigations)

| الخطر | الأثر | التخفيف |
|---|---|---|
| كسر مسارات الواجهة الحالية أثناء تقسيم `routes.py` | مرتفع | الحفاظ على نفس المسارات حرفياً وتغطيتها باختبارات عقود قبل وبعد التقسيم |
| إساءة استخدام `POST /api/export/content` لتوليد ملفات ضخمة | متوسط | حد حجم مدخلات + Rate Limit لكل مستخدم/IP |

---

## 26. خارج النطاق (Out of Scope)

- بوابات API مدفوعة، أو نشر حزم SDK مدفوعة، أو Webhooks عالية التوزيع عبر وسطاء رسائل مدفوعين.

---

## 27. تعريف الإنجاز (Definition of Done)

- اجتياز اختبارات العقود ومفاتيح API والتصدير وتوليد `openapi.json` نظيف بدون أخطاء في CI.

---

## 28. الأسئلة المفتوحة والقرارات المطلوبة (Open Questions & Decisions Required)

1. **قرار المالك 1:** هل يُسمح للزائر (`guest`) باستخدام `POST /api/export/content` (بحد معدل صارم) أم يبقى محصوراً بالمستخدمين المسجلين؟
2. **قرار المالك 2:** هل نُبقي `/docs` متاحاً للمطور والمدير فقط في الإنتاج، أم نوقفه كلياً في الإنتاج ونعتمد عليه محلياً فقط؟

---

## 29. فحص شرط صفر التكلفة وسير عمل مساعد Gemini (Mandatory Zero-Cost Audit)

### جدول التكلفة للمكونات
| العنصر | الحل المقترح | التكلفة | تصنيف التكلفة | حدود الاستخدام | البديل المجاني/المحلي |
|---|---|---|---|---|---|
| منصة API وتوثيق OpenAPI | FastAPI + Swagger UI / ReDoc المدمج | `0 USD` | مجاني بالكامل ومفتوح المصدر | لا توجد حدود | تصدير `openapi.json` ثابت |
| التصدير المتعدد والرسوم | `python-docx`, `openpyxl`, `python-pptx`, `reportlab`, `matplotlib`, `qrcode` | `0 USD` | مجاني بالكامل ومفتوح المصدر | محلي بالكامل (حدود ذاكرة الحاوية فقط) | تصدير Markdown / CSV |
| إدارة مفاتيح API | جدول SQLite `api_keys` + `hashlib.sha256` | `0 USD` | مجاني بالكامل ومفتوح المصدر | لا توجد حدود | التوثيق بجلسات المستخدمين فقط |
| مساعد التطوير (Gemini) | تحليل المستودع، مراجعة العقود، توليد اختبارات وتوثيق بمفتاح المالك | `0 USD` ضمن الحصة | مجاني ضمن حصة استخدام محدودة | حصة المشروع المجانية (RPM/TPM/RPD)؛ المفتاح في متغير بيئة محلي فقط | Ollama محلياً / أدوات مفتوحة المصدر |

### إجابات أسئلة الاعتماد الستة الإلزامية
1. **هل يمكن بناء هذا الجزء بتكلفة صفر؟** نعم، 100%.
2. **هل جميع الخدمات المقترحة مجانية فعلاً؟** نعم، كل مكتبات FastAPI والتصدير مفتوحة المصدر.
3. **هل توجد حدود أو قيود للحصة المجانية؟** لا توجد قيود على منصة API والتصدير محلياً؛ فقط استخدام مساعد Gemini للتطوير يخضع لحصة المشروع المجانية.
4. **هل يمكن تشغيل الجزء محلياً عند انقطاع الخدمات الخارجية؟** نعم، 100% دون إنترنت.
5. **هل توجد تكلفة مخفية أو اعتماد على خدمة مدفوعة؟** لا توجد أي تكلفة مخفية.
6. **هل يستطيع المالك تشغيل النظام دون دفع أي مبلغ؟** نعم، بالكامل.

---

## Status reconciliation — 2026-12-26

For the current cross-plan implementation state, verified code evidence, CI boundaries, and remaining release gates, see [IMPLEMENTATION_STATUS_2026-12-26.md](IMPLEMENTATION_STATUS_2026-12-26.md). This status addendum supersedes older baseline/status statements in this document where they conflict; it does not mark the plan complete or certify production readiness.
