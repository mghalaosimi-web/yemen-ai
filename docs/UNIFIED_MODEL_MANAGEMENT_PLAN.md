# Yemen AI — Unified AI Models, Providers & Model Lifecycle Management Plan

> **Document ID:** `YAI-MODELS-PLAN-001`  
> **Version:** `1.0.0`  
> **Status:** DRAFT ENGINEERING PLAN — PENDING OWNER & INDEPENDENT REVIEW (NOT IMPLEMENTED)  
> **Baseline branch:** `main` (Commit `49ab497`, Runtime `10.2.0`)  
> **Baseline date:** 2026-12-25  
> **Target Milestone:** `2027-10-10` (تاريخ تخطيطي وليس ضمان إطلاق)  
> **Owner:** Mohammed Ghaleb Alaosimi (M.GH.AL)  
> **Cost Policy:** `0 USD — ZERO COST` (إلزامي وغير قابل للتفاوض)  
> **Related Reference Plans:** [YAI-UI-PLAN-001](https://www.google.com/search?q=UNIFIED_UI_UX_REBUILD_PLAN.md) · [YAI-CORE-PLAN-001](https://www.google.com/search?q=UNIFIED_AI_CORE_PLAN.md)

---

## 1. هوية الوثيقة (Document Identity)

| الحقل | القيمة |
|---|---|
| معرف الوثيقة (Document ID) | `YAI-MODELS-PLAN-001` |
| العنوان الرسمي | Unified AI Models, Providers & Model Lifecycle Management |
| الإصدار والحالة | `1.0.0` — خطة هندسية قيد المراجعة (مرحلة التخطيط فقط) |
| المالك والمنظومة | Mohammed Ghaleb Alaosimi — Yemen AI / M.GH.AL |
| النطاق | إدارة مزودي الذكاء الاصطناعي (Ollama المحلي، Gemini Free Tier، Groq Free Tier، المحرك الاحتياطي المحلي)، التوجيه الهجين، مراقبة الحصص المجانية ومنع الفوترة، قاطع الدائرة (Circuit Breaker)، إعادة التحميل الساخن، وسير عمل مساعد التطوير Gemini |
| المستودع المرجعي | `https://github.com/mghalaosimi-web/yemen-ai` (`main` @ `49ab497`) |
| المخطط المرجعي | [docs/diagrams/yai-unified-system-architecture.svg](https://www.google.com/search?q=diagrams%2Fyai-unified-system-architecture.svg) |

---

## 2. الملخص التنفيذي (Executive Summary)

تحدد هذه الوثيقة استراتيجية ومعمارية إدارة النماذج والمزودين في **Yemen AI** ضمن شرط إلزامي غير قابل للتفاوض: **0 USD — ZERO COST**. يضم المستودع الحالي طبقة تجريد للمزودين في `backend/ai/provider.py` (`EchoProvider`, `OllamaProvider`, `OpenAICompatibleProvider`, `HybridProvider`) مع نقطة تحكم في `backend/api/models.py` (`/api/models/config`, `/api/models/reload`).

كشف فحص الكود والبيانات الحية لحصص المزودين في ديسمبر 2026 حقائق هندسية حاسمة:
1. **قيود Groq المجاني المشددة (بدءاً من 14 ديسمبر 2026):** أصبحت الحصة المجانية لـ Groq موحدة عند **10 RPM و100 RPD و8,000 TPM و200,000 TPD** على مستوى المنظمة؛ وهو ما يكفي لتجارب قصيرة فقط وليس لحركة مستخدمين كثيفة.
2. **قيود Gemini API المجاني:** تُحسب الحصة على مستوى المشروع عبر ثلاث أبعاد مستقلة (**RPM / TPM / RPD**) وهي **غير مضمونة وقابلة للتغيير** (مثلاً ~5–15 RPM حسب النموذج، وتعود `HTTP 429` فور تجاوز أي بعد)، ولا يجوز ربط بطاقة دفع دون موافقة المالك.
3. **الفجوات في الكود الحالي:** `HybridProvider` يبتلع الأخطاء بـ `except Exception: pass` دون تمييز بين `429` (نفاد حصة) و`401` (مفتاح خاطئ) و`Timeout`؛ كما لا يوجد قاطع دائرة (Circuit Breaker) أو عدّاد حصة محلي يمنع إرسال طلبات فاشلة متكررة.

تقدم هذه الخطة **سلسلة توجيه ذكية صفر التكلفة (Zero-Cost Model Cascade)**: محلي أولاً (Ollama حيث تتوفر الموارد) + سحابي مجاني محكوم بحارس حصة صارم (Gemini/Groq Free Tier) + بديل محلي مضمون (`LocalReasoningEngine` / `EchoProvider`)، بالإضافة إلى بروتوكول آمن لاستخدام مفتاح Gemini الخاص بالمالك كمساعد تطوير.

---

## 3. الأهداف وغير الأهداف (Goals & Non-Goals)

### الأهداف (Goals)
1. ضمان عدم اعتماد Yemen AI أبداً على أي مزود مدفوع أو بطاقة بنكية لكي يعمل.
2. بناء **حارس حصة مجانية وقاطع دائرة (Quota Guard & Circuit Breaker)** يقرأ ترويسات `Retry-After` و`x-ratelimit-*` ويتوقف مؤقتاً عن ضرب المزود السحابي عند `429` وينتقل فوراً للمسار المحلي.
3. دعم التبديل الساخن الآمن (`Hot Reload`) بين المزودين مع التحقق من الصحة (`Health Probe`) قبل الاعتماد.
4. توثيق وحوكمة استخدام **مساعد Gemini للتطوير** بمفتاح المالك داخل الحصة المجانية فقط، وبعزل تام عن Git وعن الإنتاج.
5. دعم نماذج التضمين المحلية المجانية (مثل `HashEmbeddingProvider` أو نماذج مفتوحة المصدر عبر Ollama عند التوفر).

### غير الأهداف (Non-Goals)
- لا تشمل الخطة أي مزود مدفوع فقط أو اشتراك شهري أو شراء أرصدة API.
- لا تشمل الخطة استضافة GPU سحابي مدفوع أو Fine-tuning مدفوع.

---

## 4. خط الأساس الحالي في المستودع (Existing Repository Baseline)

| المكوّن | المسار في المستودع | الفئة / الدالة | حالة التحقق | القيود والفجوات الفعلية |
|---|---|---|---|---|
| طبقة المزودين | `backend/ai/provider.py` | `AIProvider`, `EchoProvider`, `OllamaProvider`, `OpenAICompatibleProvider`, `HybridProvider` | متحقق في الكود بالمراجعة | يستخدم `urllib.request` المتزامن (مهلة 120s ثابتة)؛ `HybridProvider` يبتلع كل الاستثناءات دون تسجيل السبب أو ترويسات `429` |
| مصنع المزودين | `backend/ai/factory.py` | `get_ai_provider` | متحقق في الكود بالمراجعة | يبني المزود من الإعدادات أو متغيرات البيئة |
| واجهة التحكم بالنماذج | `backend/api/models.py` | `GET/PUT /api/models/config`, `POST /api/models/reload`, `_validate_provider_url` | متحقق في الكود بالمراجعة | يفحص `base_url` نصياً فقط؛ لا يدعم اختبار اتصال (`test-connection`) قبل الحفظ |
| إعدادات البيئة والنشر | `.env.example`, `render.yaml`, `README.md` | إعدادات Groq وGemini وOllama | متحقق في الكود بالمراجعة | تضارب طفيف: `render.yaml` يعين `llama-3.3-70b-versatile` على Groq، بينما الإنتاج الحي يذكر `gemini-3.5-flash-lite`، و`.env.example` يذكر `gemini-2.5-flash` و`qwen2.5:7b` |

---

## 5. القدرات الحالية المتحققة (Verified Existing Capabilities)

- معالجة صحيحة لمسار `/chat/completions` في `OpenAICompatibleProvider` لتجنب تكرار `/v1` مع Gemini وGroq (الالتزام `5cc2069`).
- تمرير `prompt` و`system` بشكل سليم في `HybridProvider` (الالتزام `b4336ea`).
- حجب عناوين Metadata وعناوين Loopback لـ `openai-compatible` في `_validate_provider_url` ما لم يُفعّل `YEMEN_AI_ALLOW_LOCAL_OPENAI=true`.
- تغطية اختبارية أساسية في `tests/test_v72_models.py`.

---

## 6. الفجوات والمخاطر الحالية (Current Gaps & Risks)

1. **تضارب أسماء النماذج السحابية وتقادمها السريع (عالية):** النماذج المجانية في Gemini وGroq تتغير دورياً (إيقاف نماذج قديمة وتخفيض حصص كما حدث في Groq ديسمبر 2026)؛ الاعتماد على اسم نموذج صلب بدون سجل توافق يؤدي لأخطاء `404`/`429`.
2. **غياب قاطع الدائرة وحارس الحصة (عالية):** عند نفاد حصة RPD اليومية في Groq (100 طلب/يوم) أو Gemini، سيواصل `HybridProvider` محاولة الاتصال السحابي في كل طلب مما يضيف تأخيراً غير ضروري قبل التراجع.
3. **حجب خيط Uvicorn بـ `urllib.request` المتزامن (متوسطة):** مهلة `120` ثانية في مكالمة متزامنة تحجب العامل الوحيد في Render Free.
4. **غياب فصل واضح بين مفتاح التطوير ومفتاح التشغيل (متوسطة):** استخدام نفس مفتاح Gemini المجاني في التطوير والإنتاج معاً يستنزف الحصة المشتركة للمشروع الواحد.
5. **غياب فحص اتصال حي قبل حفظ الإعدادات (متوسطة):** حفظ اسم نموذج خاطئ في `PUT /api/models/config` يُكتشف فقط عند فشل أول محادثة.

---

## 7. المعمارية المستهدفة (Target Architecture)

تُدار النماذج عبر **طبقة توجيه هجينة واعية بالتكلفة والحصة (`ZeroCostModelRouter`)**:
1. **سجل النماذج المعتمد (Model Registry):** تعريف مصنف لكل نموذج:
   - `tier`: `local_oss` (Ollama) | `cloud_free_quota` (Gemini/Groq) | `local_extractive` (`LocalReasoningEngine` / `EchoProvider`).
   - `context_window`, `max_output_tokens`, `arabic_quality_tier`, `requires_billing_card: false` (شرط إلزامي).
2. **حارس الحصة وقاطع الدائرة (`QuotaGuard & CircuitBreaker`):**
   - يتتبع محلياً في SQLite/الذاكرة عدد الطلبات والرموز في الدقيقة واليوم، ويقرأ `Retry-After` عند `HTTP 429`.
   - عند تجاوز الحد اليومي (`RPD`) يفتح القاطع تلقائياً حتى وقت إعادة التعيين (Midnight UTC/Pacific) ويحوّل جميع الطلبات فوراً إلى المحلي دون انتظار الشبكة.
3. **سياسة التوجيه القابلة للاختيار (Routing Policy):**
   - **الوضع المحلي أولاً (`local_first` — موصى به على جهاز المالك):** Ollama (`qwen2.5:7b` / `llama3.2`) -> سحابي مجاني (عند غياب Ollama) -> `LocalReasoningEngine`.
   - **الوضع الهجين السحابي (`cloud_free_then_local` — لـ Render Free بلا GPU):** Gemini Free / Groq Free (مع حارس حصة) -> `LocalReasoningEngine` الاستخراجي (بدلاً من `EchoProvider` الخام الذي يكرر السؤال فقط!).
4. **مخرجات مهيكلة (`ModelResult`):** كل استدعاء يعيد `{ text, provider_id, model_id, latency_ms, estimated_tokens, fallback_triggered, fallback_reason }`.

### بروتوكول مساعد التطوير Gemini (Zero-Cost Dev Assistant Workflow)
- **الدور المصرح به:** تحليل المستودع، دراسة الكود، إعداد الخطط، مراجعة الأخطاء، اقتراح الإصلاحات، كتابة الاختبارات، تحليل نتائج الاختبارات، والتوثيق.
- **ضوابط السلامة والتكلفة:**
  - حفظ المفتاح حصراً في متغير بيئة محلي غير مرفوع لـ Git (`GEMINI_DEV_API_KEY` منفصل عن متغير الإنتاج إن أمكن).
  - عدم ربط بطاقة دفع أو تفعيل الفوترة التلقائية دون موافقة خطية صريحة من المالك.
  - التحقق من الحصة المجانية الحالية قبل أي مهام دفعية (Batch)، وتقليص حجم السياق المرسل، مع بديل محلي فوري عبر Ollama عند نفاد الحصة.

---

## 8. المخططات المعمارية (Architecture Diagrams)

```mermaid
flowchart TD
    REQ["Core Generation Request (Prompt + Token Budget)"] --> R["ZeroCostModelRouter"]
    R --> P{"Routing Policy?"}
    P -->|local_first| O["Local Ollama (0 USD, No Quota)"]
    P -->|cloud_free_then_local| CB{"Quota Guard / Circuit Breaker"}
    O -->|Success| RES["ModelResult (provider=ollama)"]
    O -->|Unavailable| CB
    CB -->|Open / 429 Cooldown| LB["LocalReasoningEngine Extractive Fallback (0 USD)"]
    CB -->|Closed / Within Free Cap| CL["Free Cloud API (Gemini / Groq Free Tier)"]
    CL -->|200 OK| RES2["ModelResult (provider=cloud_free)"]
    CL -->|429 / Timeout / Error| UPD["Trip Circuit Breaker + Log Structured Reason"] --> LB
    LB --> RES3["ModelResult (fallback_triggered=true)"]
```

---

## 9. مسؤوليات المكونات (Component Responsibilities)

| المكون | المسؤولية |
|---|---|
| `ZeroCostModelRouter` | تنفيذ سلسلة التوجيه وإرجاع `ModelResult` مهيكَل |
| `QuotaGuard & CircuitBreaker` | منع تجاوز الحصة المجانية، قراءة `429`/`Retry-After`، ومنع التأخير المتكرر |
| `ProviderAdapters` | محولات `OllamaProvider` و`OpenAICompatibleProvider` و`LocalExtractiveAdapter` بعميل `httpx` غير حاجب |
| `ModelControlAPI` (`backend/api/models.py`) | عرض التكوين (بإخفاء الأسرار)، اختبار الاتصال، التبديل الساخن، وعرض حالة القاطع |

---

## 10. أدوار المستخدمين والصلاحيات (User Roles & Permissions)

- `admin`: تعديل التكوين (`PUT /api/models/config`)، تحديد سياسة التوجيه، ضبط حدود الحصة اليومية، وإعادة التحميل.
- `developer`: قراءة التكوين المقنّع (`GET /api/models/config`)، فحص حالة المزودين والقاطع، وتشغيل `POST /api/models/reload`.
- `trainer` / `user` / `guest`: لا صلاحية لتغيير النماذج أو قراءة عناوين المزودين؛ يرون فقط شارة مبسطة عند تفعيل الوضع الاحتياطي.

---

## 11. رحلات المستخدم (User Journeys)

1. **تبديل المدير من Groq إلى Gemini أو Ollama:** يختار المزود والنموذج من بوابة المطور -> يضغط "اختبار الاتصال" -> يتحقق الخادم من الوصول والاستجابة -> يحفظ ويطبق التبديل الساخن دون إعادة تشغيل الخادم.
2. **نفاد الحصة اليومية لـ Groq (100 طلب/يوم):** الطلب رقم 101 يتلقى `429` -> يفتح القاطع تلقائياً حتى منتصف الليل UTC -> يُخدم الطالب فوراً عبر `LocalReasoningEngine` (أو Ollama محلياً) مع إشعار واضح دون خطأ `500`.

---

## 12. شاشات الواجهة والتفاعلات (UI Screens & Interactions)

ضمن بوابة المطور في [YAI-UI-PLAN-001](https://www.google.com/search?q=UNIFIED_UI_UX_REBUILD_PLAN.md):
- **بطاقة المزود النشط والحالة:** تعرض المزود، النموذج، تصنيف التكلفة (`محلي مجاني` / `حصة سحابية مجانية`)، حالة قاطع الدائرة (`مغلق` / `مفتوح مؤقتاً بسبب 429`)، وعداد تقديري لاستهلاك اليوم.
- **زر اختبار الاتصال (`Test Connection`) وإعادة التحميل (`Reload`):** مع حالة تحميل ونتيجة صريحة دون إظهار `AI_API_KEY`.

---

## 13. عقود واجهات البرمجة (API Contracts)

- `GET /api/models/config` (`admin`, `developer`): يعيد التكوين (مع `api_key_configured: bool` فقط)، وحالة كل مزود، وحالة قاطع الدائرة.
- `PUT /api/models/config` (`admin`): يقبل `{ provider, model, base_url, routing_policy, daily_request_cap }` مع فحص `SafeEgressGuard`.
- `POST /api/models/reload` (`admin`, `developer`): يعيد تهيئة المزود ويعيد الحالة المحدثة.
- **مقترح إضافي:** `POST /api/models/test` (`admin`, `developer`) لإرسال طلب تحقق خفيف (`ping` / قائمة النماذج) قبل الحفظ.

---

## 14. نماذج البيانات (Data Models)

- يُخزن التكوين غير السري في جدول `settings` تحت المفتاح `ai_provider_config` (ممنوع حفظ `api_key` في قاعدة البيانات النصية؛ يبقى في متغيرات البيئة).
- عداد استهلاك يومي خفيف في `settings` أو جدول `provider_usage_daily` (`provider`, `date_utc`, `requests_count`, `rate_limit_hits`, `circuit_open_until`).

---

## 15. الأمن والخصوصية (Security & Privacy)

- `AI_API_KEY` و`GEMINI_DEV_API_KEY` يبقيان في متغيرات البيئة فقط؛ ممنوع إرجاعهما في أي استجابة أو سجل.
- إخضاع `base_url` لـ `SafeEgressGuard` لمنع SSRF وDNS Rebinding.
- إبلاغ المستخدم في السياسة أن إرسال استعلامات إلى مزود سحابي مجاني (Gemini/Groq) يعني معالجة النص خارجياً، بينما Ollama المحلي يحفظ الخصوصية 100% على الجهاز.

---

## 16. معالجة الأخطاء والتعافي (Failure Handling)

| الخطأ | المعالجة الفورية |
|---|---|
| `HTTP 429` (RPM) | احترام `Retry-After` (تأخير قصير مرة واحدة) أو التحويل الفوري للمحلي |
| `HTTP 429` (RPD يومي) | فتح قاطع الدائرة حتى إعادة تعيين اليوم + تحويل فوري للمحلي |
| `HTTP 401/403` (مفتاح غير صالح) | فتح القاطع + تسجيل تنبيه للمدير + تحويل للمحلي |
| `ConnectionRefused` (Ollama متوقف) | تحويل للمزود التالي في السلسلة مع رسالة تشخيصية للمطور |

---

## 17. القابلية للمراقبة والتتبع (Observability)

- تسجيل لكل استدعاء: المزود، النموذج، الزمن (ms)، رمز الحالة، سبب التراجع، وعدد مرات `429` اليومية.
- إطلاق إشعار للمدير (عبر `YAI-NOTIFICATIONS-PLAN-001`) عند وصول الاستهلاك اليومي إلى 80% من الحد المقدر أو عند فتح قاطع الدائرة.

---

## 18. الأداء وقابلية التوسع (Performance & Scalability)

- استبدال `urllib.request` المتزامن بـ `httpx` مع مهلات منفصلة (`connect=5s`, `read=30s`) لمنع تعليق الخادم.
- استخدام نماذج خفيفة وسريعة مناسبة للعربية محلياً (مثل `qwen2.5:7b` أو `qwen2.5:3b` للأجهزة المتوسطة).

---

## 19. استراتيجية الاختبار (Testing Strategy)

- اختبارات وحدة لمحاكاة `200`, `401`, `429` (RPM وRPD), و`Timeout` والتحقق من سلوك قاطع الدائرة والتراجع.
- اختبار التحقق من عدم تسريب `AI_API_KEY` في `GET /api/models/config` والسجلات.
- اختبار SSRF على `PUT /api/models/config`.

---

## 20. معايير القبول (Acceptance Criteria)

1. إزالة ابتلاع الأخطاء الصامت في `HybridProvider` وإرجاع `ModelResult` مهيكَل يتضمن سبب التراجع.
2. تفعيل `QuotaGuard` و`CircuitBreaker` المختبرين ضد `HTTP 429`.
3. التحويل عند انقطاع السحابة إلى `LocalReasoningEngine` المفيد بدلاً من `EchoProvider` الخام.
4. توحيد أسماء النماذج الموثقة في `.env.example` و`render.yaml` مع توضيح أنها قابلة للتحديث عبر البيئة.

---

## 21. الاعتماديات وعقود التكامل (Dependencies & Integration Contracts)

- تخدم [YAI-CORE-PLAN-001](https://www.google.com/search?q=UNIFIED_AI_CORE_PLAN.md) كطبقة التوليد الوحيدة.
- تعتمد على [YAI-SECURITY-PLAN-001](https://www.google.com/search?q=UNIFIED_SECURITY_IDENTITY_PLAN.md) لفحص `base_url` وحماية الأسرار.
- تتكامل مع [YAI-NOTIFICATIONS-PLAN-001](https://www.google.com/search?q=UNIFIED_NOTIFICATIONS_INTERACTION_PLAN.md) لتنبيهات الحصة والانقطاع.

---

## 22. مسارات العمل المتوازية (Parallel Workstreams)

| المسار | المسؤولية |
|---|---|
| `M1` — طبقة التوجيه والقاطع | بناء `ZeroCostModelRouter`, `QuotaGuard`, `CircuitBreaker`, `ModelResult` |
| `M2` — المحولات غير الحاجبة | ترحيل `provider.py` إلى `httpx` وربط `LocalReasoningEngine` كبديل |
| `M3` — التحكم والاختبار | إضافة `POST /api/models/test` واختبارات المحاكاة الكاملة |

---

## 23. مراحل التنفيذ (Implementation Phases)

- **المرحلة 1:** بناء `ModelResult` وقاطع الدائرة و`QuotaGuard` وإلغاء ابتلاع الأخطاء.
- **المرحلة 2:** الانتقال إلى `httpx` وإضافة نقطة اختبار الاتصال وتنبيهات الحصة.
- **المرحلة 3:** تقييم جودة النماذج المجانية المتاحة للعربية وتحديث سجل النماذج الموصى بها قبل `2027-10-10`.

---

## 24. ملكية الملفات والوحدات (File & Module Ownership)

- `backend/ai/provider.py`, `backend/ai/factory.py`, `backend/api/models.py`, والوحدات المقترحة `backend/ai/router.py` و`backend/ai/quota_guard.py`.

---

## 25. المخاطر والتخفيف (Risks & Mitigations)

| الخطر | الأثر | التخفيف |
|---|---|---|
| إلغاء أو تقليص الحصة المجانية لـ Gemini أو Groq مستقبلاً | مرتفع | التصميم لا يعتمد على مزود واحد؛ دعم OpenAI-compatible + Ollama المحلي + `LocalReasoningEngine` يضمن استمرار النظام بـ `0 USD` |
| محدودية أجهزة الطلاب لتشغيل نماذج 7B محلياً | متوسط | دعم نماذج أصغر (`qwen2.5:3b` / `llama3.2:1b`) + البديل الاستخراجي `LocalReasoningEngine` الذي يعمل على أي حاسوب |

---

## 26. خارج النطاق (Out of Scope)

- ربط مزودي API مدفوعين أو بوابات دفع لاستهلاك الرموز.

---

## 27. تعريف الإنجاز (Definition of Done)

- نجاح اختبارات التوجيه والقاطع والتراجع وSSRF، مع إثبات استمرار عمل النظام محلياً عند فصل الإنترنت بالكامل.

---

## 28. الأسئلة المفتوحة والقرارات المطلوبة (Open Questions & Decisions Required)

1. **قرار المالك 1:** في النشر السحابي المجاني، هل نعتمد **Gemini Free Tier** كمزود سحابي أول و**Groq Free Tier** كاحتياطي ثانٍ قبل التراجع لـ `LocalReasoningEngine`؟
2. **قرار المالك 2:** ما الحد اليومي الاحترازي للطلبات السحابية الذي يرغب المالك بضبطه داخل `QuotaGuard` لحماية مفتاحه الشخصي (مثلاً 80 طلب/يوم على Groq و200 طلب/يوم على Gemini)؟

---

## 29. فحص شرط صفر التكلفة وسير عمل مساعد Gemini (Mandatory Zero-Cost Audit)

### جدول التكلفة للمكونات
| العنصر | الحل المقترح | التكلفة | تصنيف التكلفة | حدود الاستخدام | البديل المجاني/المحلي |
|---|---|---|---|---|---|
| نموذج محلي أساسي | Ollama (`qwen2.5:7b` / `qwen2.5:3b` / `llama3.2`) | `0 USD` | مجاني بالكامل ومفتوح المصدر | يتطلب RAM محلي (4–16GB حسب حجم النموذج) | `LocalReasoningEngine` (بلا GPU) |
| مزود سحابي مجاني A | Google Gemini API (Free Tier) | `0 USD` ضمن الحدود | مجاني ضمن حصة استخدام محدودة | حدود RPM/TPM/RPD على مستوى المشروع، غير مضمونة وقابلة للتغيير؛ `429` عند التجاوز؛ الترقية تتطلب بطاقة وفوترة | Ollama المحلي + `LocalReasoningEngine` |
| مزود سحابي مجاني B | Groq API (Free Tier) | `0 USD` ضمن الحدود | مجاني ضمن حصة استخدام محدودة | منذ 14 ديسمبر 2026: 10 RPM، 100 RPD، 8K TPM، 200K TPD على مستوى المنظمة؛ بدون بطاقة | Gemini Free أو Ollama المحلي |
| محرك احتياطي بدون LLM | `LocalReasoningEngine` + `EchoProvider` | `0 USD` | مجاني بالكامل ومفتوح المصدر | إجابات استخراجية من المعرفة المحلية فقط (ليست توليدية حرة) | لا يحتاج بديلاً |
| مساعد التطوير (Gemini) | مفتاح المالك عبر متغير بيئة محلي منفصل | `0 USD` ضمن الحصة | مجاني ضمن حصة استخدام محدودة | خاضع لحصة المشروع المجانية؛ ممنوع الفوترة التلقائية أو رفعه إلى Git | Ollama محلياً / مراجعة يدوية |

### إجابات أسئلة الاعتماد الستة الإلزامية
1. **هل يمكن بناء هذا الجزء بتكلفة صفر؟** نعم، 100%.
2. **هل جميع الخدمات المقترحة مجانية فعلاً؟** نعم؛ المحلي مجاني بالكامل، والسحابي مستخدم فقط ضمن الحصص المجانية المعلنة دون بطاقة.
3. **هل توجد حدود أو قيود للحصة المجانية؟** نعم، وتم توثيق أرقام Groq (10 RPM / 100 RPD / 8K TPM) وطبيعة حدود Gemini (RPM/TPM/RPD على مستوى المشروع وقابلة للتغيير) بوضوح تام.
4. **هل يمكن تشغيل الجزء محلياً عند انقطاع الخدمات الخارجية؟** نعم، عبر Ollama و`LocalReasoningEngine` دون إنترنت.
5. **هل توجد تكلفة مخفية أو اعتماد على خدمة مدفوعة؟** لا، ولا يُسمح بأي طلب يولّد رسوماً دون موافقة المالك الصريحة.
6. **هل يستطيع المالك تشغيل النظام دون دفع أي مبلغ؟** نعم، بالكامل.

---

## Status reconciliation — 2026-12-26

For the current cross-plan implementation state, verified code evidence, CI boundaries, and remaining release gates, see [IMPLEMENTATION_STATUS_2026-12-26.md](IMPLEMENTATION_STATUS_2026-12-26.md). This status addendum supersedes older baseline/status statements in this document where they conflict; it does not mark the plan complete or certify production readiness.
