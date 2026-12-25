# Yemen AI — Unified Notifications, Events & User Interaction Plan

> **Document ID:** `YAI-NOTIFICATIONS-PLAN-001`  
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
| معرف الوثيقة (Document ID) | `YAI-NOTIFICATIONS-PLAN-001` |
| العنوان الرسمي | Unified Notifications, Events & User Interaction System |
| الإصدار والحالة | `1.0.0` — خطة هندسية قيد المراجعة (مرحلة التخطيط فقط) |
| المالك والمنظومة | Mohammed Ghaleb Alaosimi — Yemen AI / M.GH.AL |
| النطاق | ناقل الأحداث الداخلي، صندوق الإشعارات داخل التطبيق (In-App Notification Center)، البث الخفيف للتحديثات الفورية (SSE / Polling)، إشعارات مهام الاستيعاب والتدريب وتعارضات المعرفة والحصص المجانية، وتفضيلات المستخدم وتفاعلات التغذية الراجعة |
| المستودع المرجعي | `https://github.com/mghalaosimi-web/yemen-ai` (`main` @ `49ab497`) |
| المخطط المرجعي | [docs/diagrams/yai-unified-system-architecture.svg](https://www.google.com/search?q=diagrams%2Fyai-unified-system-architecture.svg) |

---

## 2. الملخص التنفيذي (Executive Summary)

تحدد هذه الوثيقة معمارية منظومة الإشعارات والأحداث وتفاعل المستخدم في **Yemen AI** بتكلفة **0 USD**. كشف فحص المستودع الحالي أن النظام يسجل أحداثاً خاماً في جدولين (`system_events` و`activities`) ويعرضها عبر `GET /api/system/events` و`GET /api/activities`، لكنه **لا يملك حتى الآن نظام إشعارات مخصصاً للمستخدمين** (لا يوجد جدول `notifications`، ولا عدّاد غير مقروء، ولا بث فوري لحالة مهام الرفع والتدريب الطويلة، ولا تنبيهات للمدير عند اقتراب نفاد الحصة المجانية لـ Gemini/Groq).

ولأن **Render Free يحظر منافذ SMTP الصادرة (25/465/587)** ولأن خدمات البريد والرسائل النصية (SMS/Push) غالباً ما تفرض قيوداً تجارية أو رسوماً، تصمم هذه الخطة منظومة إشعارات **داخل التطبيق أولاً (In-App First)** باستخدام SQLite + **Server-Sent Events (SSE)** (مع تراجع تلقائي إلى Polling خفيف)، بتكلفة **0 USD بالكامل**، وتعمل محلياً وسحابياً دون أي خدمة خارجية.

---

## 3. الأهداف وغير الأهداف (Goals & Non-Goals)

### الأهداف (Goals)
1. بناء ناقل أحداث داخلي موحد (`InternalEventBus`) يربط أحداث الاستيعاب والتدريب وتعارضات المعرفة وتراجع النماذج والأمن بنظام الإشعارات دون اقتران صلب بين الوحدات.
2. توفير **صندوق إشعارات شخصي داخل التطبيق (In-App Inbox)** مع حالة `مقروء / غير مقروء`، تصنيف الأهمية (`info`, `success`, `warning`, `error`)، ورابط مباشر للكيان المعني (مستند، مهمة تدريب، تعارض).
3. دعم التحديث الفوري الخفيف عبر **SSE (`GET /api/v1/notifications/stream`)** مع تراجع تلقائي إلى Polling كل 30 ثانية في البيئات المقيدة.
4. توفير تنبيهات تشغيلية استباقية للمدير والمطور (فتح قاطع الدائرة `429`، فشل OCR، اكتشاف القرص المؤقت في Render، محاولات دخول مقفلة).
5. توحيد حلقة تفاعل المستخدم (التقييم، الإبلاغ عن مصدر، وتفضيلات اللغة والمظهر والإشعارات) ضمن عقد واحد.

### غير الأهداف (Non-Goals)
- لا تشمل الخطة إرسال رسائل SMS أو WhatsApp مدفوعة أو خدمات إشعارات تجارية (Firebase Paid / Twilio / SendGrid Paid).
- لا تعتمد الخطة على البريد الإلكتروني عبر SMTP في Render Free (منافذ SMTP محجوبة رسمياً في Render Free).
- لا تشمل الخطة وسطاء رسائل ثقيلين أو مدفوعين (Kafka / RabbitMQ / Redis Cloud Paid).

---

## 4. خط الأساس الحالي في المستودع (Existing Repository Baseline)

| المكوّن | المسار في المستودع | الحالة الفعلية | الفجوة المرصودة |
|---|---|---|---|
| سجل أحداث النظام | `app/data/database.py` (`system_events`) + `GET /api/system/events` | متحقق في الكود بالمراجعة | سجل عام غير موجه لمستخدم محدد ولا يدعم حالة القراءة أو الإشعار الفوري |
| سجل الأنشطة | `app/data/database.py` (`activities`) + `GET /api/activities` | متحقق في الكود بالمراجعة | يعرض سجل نشاطات عام؛ لا ينبّه المستخدم بانتهاء مهمة رفع أو تدريب |
| التغذية الراجعة | `answer_feedback` + `POST /api/chat/feedback` + `POST /api/intelligence/feedback` | متحقق في الكود بالمراجعة | موجودة في الخلفية؛ تحتاج ربطاً موحداً بدورة مراجعة المدربين وتنبيههم |
| ملف تفاعل المستخدم | `user_interaction_profiles` + `backend/services/user_interaction_profile.py` | متحقق في الكود بالمراجعة | لا يخزن تفضيلات الإشعارات (كتم/تفعيل حسب الفئة) بعد |
| صندوق الإشعارات وSSE | غير موجود حالياً | **مفقود — مقترح جديد** | مطلوب لتجربة مستخدم احترافية للعمليات الطويلة وتنبيهات الحصص |

---

## 5. القدرات الحالية المتحققة (Verified Existing Capabilities)

- تسجيل أحداث النظام والأنشطة متاح ومستخدم بالفعل في `backend/api/models.py` و`app/api/routes.py` (`add_system_event`, `add_activity`).
- استقبال وحفظ تقييم الإجابات (`answer_feedback`) متاح ومختبر في `tests/test_v85_feedback.py`.

---

## 6. الفجوات والمخاطر الحالية (Current Gaps & Risks)

1. **غياب إشعارات المهام الطويلة (عالية):** عند رفع كتاب PDF كبير أو تشغيل تدريب دفعي، يضطر المستخدم لتحديث الصفحة يدوياً لمعرفة هل اكتملت العملية أم فشلت.
2. **صمت تنبيهات الحصص والأمان (عالية):** لا يتلقى المدير تنبيهاً مرئياً عند فتح قاطع الدائرة (`429`) أو قفل حساب بسبب محاولات دخول متكررة.
3. **عدم إمكانية الاعتماد على SMTP في Render Free (قيد منصة مؤكد):** محاولة استخدام SMTP ستفشل تلقائياً بسبب حظر المنافذ `25/465/587`.
4. **خطر إرهاق الاتصالات في SSE على Render Free (متوسطة):** فتح عشرات اتصالات SSE طويلة مع عامل Uvicorn واحد قد يستهلك الموارد إذا لم يُضبط بمهلة وإغلاق نظيف وتراجع إلى Polling.

---

## 7. المعمارية المستهدفة (Target Architecture)

تُبنى المنظومة كطبقة خفيفة مدمجة داخل FastAPI + SQLite بتكلفة `0 USD`:
1. **ناقل الأحداث الداخلي (`InternalEventBus`):** نمط Publish/Subscribe داخل الذاكرة يقبل أحداثاً مهيكلة (`EventType`: `ingestion.completed`, `ingestion.failed`, `training.completed`, `knowledge.conflict_detected`, `model.quota_warning`, `model.circuit_opened`, `security.login_locked`, `feedback.reported`).
2. **موزع الإشعارات (`NotificationService`):** يحدد المستلمين المخولين لكل حدث (مثلاً صاحب المستند فقط لـ `ingestion.*`؛ المدربين لـ `knowledge.conflict_detected`؛ المدير والمطور لـ `model.circuit_opened`)، ويتحقق من تفضيلات المستخدم، ثم يحفظ الإشعار في جدول `notifications` في SQLite.
3. **قناة التسليم الهجينة المجانية (Zero-Cost Delivery):**
   - **الأساسي:** `GET /api/v1/notifications` (مع عدّاد غير مقروء) + بث **SSE** اختياري (`GET /api/v1/notifications/stream`) محصور بحد أقصى للاتصالات المتزامنة ومهلة نبض قلب (`heartbeat` كل 25 ثانية).
   - **البديل التلقائي:** Polling خفيف كل 30 ثانية عند عدم توفر SSE أو عند تفعيل وضع توفير الموارد.
   - **إشعار المتصفح المحلي الاختياري (Web Notifications API):** مجاني 100% من المتصفح نفسه بموافقة المستخدم دون خادم Push خارجي.

---

## 8. المخططات المعمارية (Architecture Diagrams)

```mermaid
flowchart LR
    P1["Ingestion / Training (YAI-KNOWLEDGE)"] --> BUS["InternalEventBus (In-Process, 0 USD)"]
    P2["Quota Guard / Circuit Breaker (YAI-MODELS)"] --> BUS
    P3["Security Audit (YAI-SECURITY)"] --> BUS
    P4["Source Conflict / Feedback (YAI-SOURCE / CORE)"] --> BUS
    BUS --> NS["NotificationService (Role & Owner Routing + Preferences)"]
    NS --> DB[("SQLite: notifications & notification_prefs")]
    DB --> API["GET /api/v1/notifications + PATCH /read"]
    NS --> SSE["SSE Stream / Polling Fallback (0 USD)"]
    API --> UI["UI Bell + Toast + Inbox (YAI-UI-PLAN-001)"]
    SSE --> UI
```

---

## 9. مسؤوليات المكونات (Component Responsibilities)

| المكون | المسؤولية |
|---|---|
| `InternalEventBus` (مقترح) | استقبال الأحداث الداخلية وتمريرها دون تعطيل الطلب الرئيسي |
| `NotificationService` (مقترح) | إنشاء الإشعارات، تصفية المستلمين حسب الدور والملكية، تطبيق التفضيلات، وتنظيف الإشعارات القديمة |
| `SSEConnectionManager` (مقترح) | إدارة اتصالات البث الخفيفة بحد أقصى للاتصالات وإغلاق نظيف عند الإطفاء |
| `UserFeedbackCoordinator` | ربط `answer_feedback` وبلاغات المصادر بتحويل إشعار قابل للمراجعة للمدربين |

---

## 10. أدوار المستخدمين والصلاحيات (User Roles & Permissions)

| الدور | الإشعارات المستلمة |
|---|---|
| `guest` | إشعارات فورية لحظية بالواجهة فقط (Toast) مثل "تم التبديل للوضع الاحتياطي"؛ لا صندوق محفوظ ولا SSE دائم |
| `user` | إشعارات مستنداته الخاصة (اكتمال/فشل الرفع وOCR، جاهزية خطة المذاكرة/التصدير) فقط |
| `trainer` | إشعارات `user` + مهام التدريب الدفعي + تعارضات المعرفة الجديدة + بلاغات جودة الإجابات |
| `developer` | إشعارات الحالة التقنية: فتح قاطع الدائرة `429`، إعادة بناء الفهرس، تحذير القرص المؤقت |
| `admin` | جميع إشعارات النظام والأمان (قفل حساب، تغيير دور، استهلاك 80% من الحصة المجانية) |

---

## 11. رحلات المستخدم (User Journeys)

1. **طالب يرفع ملف PDF كبير:** يبدأ الاستيعاب في الخلفية -> يستمر الطالب بتصفح مقرراته -> فور اكتمال الاستخراج وOCR، يظهر إشعار جرس "اكتمل تجهيز ملف (أساسيات الخوارزميات) — 42 صفحة جاهزة للمذاكرة" مع زر مباشر لفتح المحادثة على المستند.
2. **اقتراب نفاد حصة Groq/Gemini المجانية:** يصل الاستخدام إلى 80% -> يرسل `QuotaGuard` حدث `model.quota_warning` -> يتلقى المدير إشعاراً واضحاً داخل لوحة التحكم مع زر سريع للتبديل إلى Ollama المحلي أو ضبط حد الزوار.

---

## 12. شاشات الواجهة والتفاعلات (UI Screens & Interactions)

تُنفذ بصرياً ضمن [YAI-UI-PLAN-001](https://www.google.com/search?q=UNIFIED_UI_UX_REBUILD_PLAN.md) وفق هذه العقود:
- **أيقونة الجرس في الشريط العلوي:** شارة رقمية لعدد الإشعارات غير المقروءة (مخفية عند الصفر)، تدعم RTL/LTR ولوحة المفاتيح (`aria-live="polite"`).
- **درج/صفحة صندوق الإشعارات:** تصفية (`الكل` / `غير مقروء` / `تنبيهات`)، زر `تحديد الكل كمقروء`، حالة فراغ واضحة، وحالة اتصال (`متصل فوري` / `تحديث دوري`).
- **تنبيهات Toast غير مزعجة:** تظهر لثوانٍ للعمليات المباشرة مع زر إغلاق واضح وتباين متوافق مع WCAG 2.2 AA في الفاتح والداكن.
- **صفحة تفضيلات الإشعارات:** مفاتيح تفعيل/كتم لكل فئة مسموحة لدور المستخدم.

---

## 13. عقود واجهات البرمجة (API Contracts)

- `GET /api/v1/notifications?unread_only=false&limit=20&offset=0` — قائمة إشعارات المستخدم المصادق فقط + `unread_count`.
- `PATCH /api/v1/notifications/{notification_id}/read` — تعليم إشعار كمقروء (مع فحص الملكية).
- `POST /api/v1/notifications/read-all` — تعليم جميع إشعارات المستخدم كمقروءة.
- `GET /api/v1/notifications/stream` — بث SSE للمستخدم المصادق فقط (مع حد اتصالات متزامنة).
- `GET/PUT /api/v1/notifications/preferences` — قراءة وتحديث تفضيلات الإشعارات.

---

## 14. نماذج البيانات (Data Models)

- **جدول مقترح `notifications` (في SQLite):**
  - `id`, `recipient_username`, `category` (`ingestion|training|knowledge|model|security|system`), `severity` (`info|success|warning|error`), `title_ar`, `title_en`, `body_ar`, `body_en`, `action_url`, `is_read`, `created_at`, `read_at`, `expires_at`.
- **جدول مقترح `notification_preferences`:**
  - `username`, `category`, `in_app_enabled`, `browser_notify_enabled`, `updated_at`.
- **سياسة الاحتفاظ:** حذف تلقائي للإشعارات المقروءة الأقدم من 30 يوماً لمنع تضخم SQLite.

---

## 15. الأمن والخصوصية (Security & Privacy)

- عزل صارم: لا يجوز لمستخدم قراءة أو تعديل إشعارات مستخدم آخر (فحص `recipient_username == claims['sub']`).
- منع تسرب الأسرار: يمنع وضع مفاتيح API أو رموز جلسات أو نصوص مستندات خاصة كاملة داخل نص الإشعار.
- حماية SSE من استنزاف الاتصالات: بحد أقصى اتصالان متزامنان لكل مستخدم و20 اتصالاً إجمالياً في نسخة Render Free (مع التراجع التلقائي إلى Polling).

---

## 16. معالجة الأخطاء والتعافي (Failure Handling)

- فشل إنشاء إشعار لا يُفشل أبداً العملية الأصلية (مثل رفع المستند أو الرد على المحادثة)؛ يُسجل الخطأ في سجل النظام فقط.
- عند انقطاع اتصال SSE (مثلاً عند سكون Render Free): يعيد المتصفح الاتصال تلقائياً أو يتحول بسلاسة إلى Polling كل 30 ثانية ويجلب أي إشعارات فاتته من SQLite.

---

## 17. القابلية للمراقبة والتتبع (Observability)

- عدادات محلية: عدد الإشعارات المنشأة حسب الفئة، عدد اتصالات SSE النشطة، ونسبة فشل التسليم.

---

## 18. الأداء وقابلية التوسع (Performance & Scalability)

- فهرس SQLite مركب على `(recipient_username, is_read, created_at DESC)` لضمان استجابة `< 20ms` لقائمة الإشعارات والعدّاد غير المقروء.
- تصميم خفيف الذاكرة تماماً ليناسب حد 512MB RAM على Render Free.

---

## 19. استراتيجية الاختبار (Testing Strategy)

- اختبارات وحدة لتوجيه الأحداث حسب الدور والملكية (التأكد أن إشعارات `admin` لا تصل لـ `user`).
- اختبارات BOLA لمنع تعليم إشعار مستخدم آخر كمقروء.
- اختبارات دمج مع `ingestion_jobs` و`CircuitBreaker` للتحقق من توليد الإشعارات الثنائية (عربي/إنجليزي).

---

## 20. معايير القبول (Acceptance Criteria)

1. إنشاء جدولي `notifications` و`notification_preferences` مع فهرسة وسياسة تنظيف 30 يوماً.
2. عمل جميع نقاط `/api/v1/notifications/*` مع عزل ملكية 100% ونصوص عربية وإنجليزية كاملة.
3. ربط 4 أحداث حرجة على الأقل بناقل الأحداث (اكتمال/فشل الاستيعاب، تعارض المعرفة، فتح قاطع `429`، وقفل الدخول).
4. عمل التراجع التلقائي من SSE إلى Polling دون تسريب اتصالات.

---

## 21. الاعتماديات وعقود التكامل (Dependencies & Integration Contracts)

- تستقبل الأحداث من `YAI-KNOWLEDGE-PLAN-001`, `YAI-MODELS-PLAN-001`, `YAI-SECURITY-PLAN-001`, `YAI-SOURCE-PLAN-001`.
- تعرض الواجهة عبر `YAI-UI-PLAN-001` وتخضع لصلاحيات `YAI-SECURITY-PLAN-001`.

---

## 22. مسارات العمل المتوازية (Parallel Workstreams)

| المسار | المسؤولية |
|---|---|
| `N1` — ناقل الأحداث والتخزين | `InternalEventBus`, `NotificationService`, وجدولا SQLite |
| `N2` — واجهات API وSSE | مسارات `/api/v1/notifications/*` وإدارة اتصالات SSE/Polling |
| `N3` — الربط بالمنتجين والاختبارات | ربط أحداث الاستيعاب والحصة والأمن واختبارات العزل |

---

## 23. مراحل التنفيذ (Implementation Phases)

- **المرحلة 1:** `InternalEventBus` + جدول `notifications` + مسارات REST (`GET`, `PATCH /read`, `POST /read-all`).
- **المرحلة 2:** ربط منتجي الأحداث (الاستيعاب، التدريب، الحصص، الأمن) + التفضيلات.
- **المرحلة 3:** تفعيل بث SSE مع حد الاتصالات والتراجع التلقائي إلى Polling قبل `2027-10-10`.

---

## 24. ملكية الملفات والوحدات (File & Module Ownership)

- الوحدات المقترحة: `backend/services/event_bus.py`, `backend/services/notification_service.py`, `backend/api/notifications.py`.
- تكامل مع: `app/data/database.py` (جداول الإشعارات) و`backend/services/user_interaction_profile.py`.

---

## 25. المخاطر والتخفيف (Risks & Mitigations)

| الخطر | الأثر | التخفيف |
|---|---|---|
| تراكم إشعارات غير مقروءة وتضخم SQLite | منخفض | تنظيف دوري للإشعارات الأقدم من 30 يوماً وحد أقصى 500 إشعار لكل مستخدم |
| استنزاف اتصالات Uvicorn عبر SSE | متوسط | حد صارم للاتصالات المتزامنة مع تراجع تلقائي إلى Polling كل 30 ثانية |

---

## 26. خارج النطاق (Out of Scope)

- خدمات البريد الإلكتروني المدفوعة أو SMTP على Render Free، والرسائل النصية (SMS)، وتطبيقات الدفع الفوري للهواتف (FCM/APNs) في هذه المرحلة.

---

## 27. تعريف الإنجاز (Definition of Done)

- اجتياز اختبارات التوجيه والعزل والترجمة العربية/الإنجليزية وحدود SSE مع تكلفة تشغيل `0 USD`.

---

## 28. الأسئلة المفتوحة والقرارات المطلوبة (Open Questions & Decisions Required)

1. **قرار المالك 1:** هل نكتفي بـ **In-App + SSE/Polling + إشعار المتصفح المحلي** بصفر تكلفة، أم يحتاج المالك مستقبلاً قناة تنبيه خارجية مجانية (مثل Webhook إلى Telegram Bot API المجاني لتنبيهات المدير فقط)؟
2. **قرار المالك 2:** هل مدة الاحتفاظ بالإشعارات (`30 يوماً`) مناسبة لاحتياجات الطلاب والمدربين؟

---

## 29. فحص شرط صفر التكلفة وسير عمل مساعد Gemini (Mandatory Zero-Cost Audit)

### جدول التكلفة للمكونات
| العنصر | الحل المقترح | التكلفة | تصنيف التكلفة | حدود الاستخدام | البديل المجاني/المحلي |
|---|---|---|---|---|---|
| ناقل الأحداث وتخزين الإشعارات | Python `InternalEventBus` + SQLite | `0 USD` | مجاني بالكامل ومفتوح المصدر | سعة القرص المحلي؛ مؤقت على Render Free | لا يحتاج بديلاً |
| البث الفوري داخل التطبيق | FastAPI SSE (`StreamingResponse`) + Polling Fallback | `0 USD` | مجاني بالكامل ومفتوح المصدر | تقييد عدد الاتصالات المتزامنة على Render Free (512MB RAM) | Polling خفيف كل 30 ثانية |
| إشعارات سطح المكتب | Browser Web Notifications API | `0 USD` | مجاني بالكامل (معيار متصفح) | يتطلب إذن المستخدم وفتح المتصفح | إشعارات الجرس داخل الصفحة |
| تنبيهات خارجية اختيارية (للمدير) | (مؤجلة بقرار المالك) — Telegram Bot API المجاني بدلاً من SMTP المحجوب | `0 USD` | مجاني بشروط (إن اعتُمدت) | حدود معدل Telegram؛ غير مفعلة افتراضياً | الاكتفاء بصندوق الإشعارات داخل التطبيق |
| مساعد التطوير (Gemini) | صياغة قوالب الإشعارات العربية/الإنجليزية وكتابة اختبارات العزل | `0 USD` ضمن الحصة | مجاني ضمن حصة استخدام محدودة | مفتاح بيئي محلي فقط؛ خاضع لحدود RPM/RPD | صياغة يدوية / Ollama محلي |

### إجابات أسئلة الاعتماد الستة الإلزامية
1. **هل يمكن بناء هذا الجزء بتكلفة صفر؟** نعم، 100% باستخدام FastAPI وSQLite وSSE/Polling.
2. **هل جميع الخدمات المقترحة مجانية فعلاً؟** نعم، ولا توجد أي خدمة بريد أو SMS أو Push مدفوعة.
3. **هل توجد حدود أو قيود للحصة المجانية؟** لا توجد قيود حصة خارجية؛ فقط قيود موارد Render Free (512MB RAM وحظر منافذ SMTP، ولذلك تم استبعاد SMTP نهائياً).
4. **هل يمكن تشغيل الجزء محلياً عند انقطاع الخدمات الخارجية؟** نعم، 100% دون إنترنت.
5. **هل توجد تكلفة مخفية أو اعتماد على خدمة مدفوعة؟** لا توجد أي تكلفة مخفية.
6. **هل يستطيع المالك تشغيل النظام دون دفع أي مبلغ؟** نعم، بالكامل.