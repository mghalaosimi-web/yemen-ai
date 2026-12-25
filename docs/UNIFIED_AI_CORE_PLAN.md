# Yemen AI — Unified AI Core, Reasoning & Orchestration Plan

> **Document ID:** `YAI-CORE-PLAN-001`  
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
| معرف الوثيقة (Document ID) | `YAI-CORE-PLAN-001` |
| العنوان الرسمي | Unified AI Core, Reasoning & Orchestration Architecture |
| الإصدار والحالة | `1.0.0` — خطة هندسية قيد المراجعة (مرحلة التخطيط فقط) |
| المالك والمنظومة | Mohammed Ghaleb Alaosimi — Yemen AI / M.GH.AL |
| النطاق | خط أنابيب الاستدلال، فهم المدخلات، تنسيق المحادثات، تخطيط الإجابات، السياسة اللغوية العربية/الإنجليزية، ربط الادعاءات بالأدلة، ناقد الجودة، التتبع المعرفي، والتكامل مع الذاكرة والمصادر والنماذج |
| المستودع المرجعي | `https://github.com/mghalaosimi-web/yemen-ai` (`main` @ `49ab497`) |
| المخطط المعماري | [docs/diagrams/yai-ai-core-pipeline.svg](https://www.google.com/search?q=diagrams%2Fyai-ai-core-pipeline.svg) |

---

## 2. الملخص التنفيذي (Executive Summary)

تحدد هذه الوثيقة المعمارية المستهدفة لنواة الذكاء الاصطناعي والاستدلال والتنسيق في منصة **Yemen AI**. يوجد في المستودع الحالي هيكل متعدد المراحل يرتكز على `IntelligenceService` و`ConversationOrchestrator` و`KnowledgeRouter` و`LocalReasoningEngine`، إلا أن المراجعة المباشرة للشيفرة كشفت فجوات جوهرية تمنع اعتبار النواة جاهزة للإنتاج: أبرزها تجاوز مسار البحث الخارجي لخطوة التحقق من الادعاءات (`ClaimGrounding`)، وإسناد درجة ثابتة `1.0` للمصادر الخارجية، وإدراج نصوص المحادثات المولدة تلقائياً في الرسم البياني المعرفي (`KnowledgeGraph`) دون فصل حدود الثقة، وابتلاع أخطاء مزودي النماذج دون قياس مهيكَل.

تهدف هذه الخطة إلى تحويل النواة إلى خط أنابيب حتمي قابل للتدقيق والاختبار، يعمل بتكلفة **0 USD** (محلياً عبر Ollama و`LocalReasoningEngine` أو ضمن الحصص المجانية المؤكدة لـ Gemini/Groq)، مع توحيد مسار التحقق من الأدلة لكل من المعرفة الداخلية والخارجية، وضبط السياسة اللغوية العربية/الإنجليزية بدقة، دون أي تعديل على الشيفرة في مرحلة التخطيط الحالية.

---

## 3. الأهداف وغير الأهداف (Goals & Non-Goals)

### الأهداف (Goals)
1. توحيد خط أنابيب التنسيق (`ConversationOrchestrator`) بحيث تمر الإجابات المحلية والخارجية والمستندية جميعها عبر `ClaimGrounding` و`ResponseCritic` و`LanguagePolicy`.
2. فرض حدود ثقة صارمة: عدم ترقية مخرجات المحادثات أو النماذج تلقائياً إلى معرفة موثقة في الرسم البياني المعرفي أو مخزن RAG.
3. دعم الاستدلال متعدد الخطوات (`TaskDecomposer` و`AnswerPlanner`) مع احترام الميزانية الرمزية (Token Budget) لحصص المزودين المجانية (مثل حد 8,000 TPM في Groq المجاني).
4. توفير تدهور تدريجي واضح (Graceful Degradation): عند فشل المزود السحابي المجاني أو نفاد حصته (HTTP 429)، ينتقل النظام تلقائياً إلى Ollama المحلي ثم إلى المحرك الاستخراجي المحلي (`LocalReasoningEngine`) مع إفصاح صريح للمستخدم.
5. ضمان تطابق اللغة (Arabic/English Parity) واحترام اختيار المستخدم في كل من التفسير والاستشهادات ورسائل الامتناع عن الإجابة.

### غير الأهداف (Non-Goals)
- لا تغطي هذه الخطة تدريب نموذج لغوي ضخم (LLM Pre-training) من الصفر (مستحيل ضمن قيد 0 USD).
- لا تملك هذه الخطة موصلات البحث الخارجي أو سجل المصادر (ملك [YAI-SOURCE-PLAN-001](https://www.google.com/search?q=UNIFIED_SOURCE_INTELLIGENCE_PLAN.md)).
- لا تملك هذه الخطة واجهات المستخدم الرسومية (ملك [YAI-UI-PLAN-001](https://www.google.com/search?q=UNIFIED_UI_UX_REBUILD_PLAN.md)) أو إدارة مفاتيح المزودين (ملك [YAI-MODELS-PLAN-001](https://www.google.com/search?q=UNIFIED_MODEL_MANAGEMENT_PLAN.md)).

---

## 4. خط الأساس الحالي في المستودع (Existing Repository Baseline)

تم التحقق من الملفات التالية بمراجعة الشيفرة المصدرية على الفرع `main` (الالتزام `49ab497`):

| المكوّن | المسار في المستودع | الفئة / الدالة الفعلية | حالة التحقق | الملاحظة التشغيلية |
|---|---|---|---|---|
| نقطة الخدمة الرئيسية | `backend/services/intelligence_service.py` | `IntelligenceService` (`chat`, `ingest`, `reload_provider`, `health`) | متحقق في الكود بالمراجعة | يعمل كـ Singleton عبر `app/services/intelligence_provider.py` (`get_intelligence`) |
| منسق المحادثة | `backend/services/conversation_orchestrator.py` | `ConversationOrchestrator.process_turn` | موجود ويحتاج اختباراً تشغيلياً | ينسق الفهم، الاسترجاع، التناسق، التوليد، النقد، والتتبع |
| محول استجابة API | `app/services/ai_service.py` | `AIService.respond` | متحقق في الكود بالمراجعة | يغلف استدعاء `IntelligenceService` ويرجع `sources` و`session_id` |
| فهم المدخلات والتحليل | `backend/services/input_understanding_engine.py`, `query_analyzer.py`, `arabic_normalizer.py` | تحليل النية، تطبيع العربية، كشف اللغة | متحقق في الكود بالمراجعة | دقة التحليل غير مُقاسة بعد على مجموعة معيارية مُعنونة |
| موجه المعرفة | `backend/services/knowledge_router.py` | `KnowledgeRouter` (`plan_search`, `execute_retrieval`) | متحقق في الكود بالمراجعة | يوجه البحث بين RAG، الرسم البياني، المعرفة الشخصية، الذاكرة |
| التخطيط والنقد والترابط | `answer_planner.py`, `claim_grounding.py`, `response_critic.py`, `consistency_engine.py`, `mismatch_detector.py`, `language_policy.py` | وحدات مستقلة في `backend/services/` | جزئي — يحتاج دمجاً شاملاً | بعض المسارات (البحث الخارجي المفتوح) تتجاوز `claim_grounding` |
| العقل المحلي الاحتياطي | `backend/services/local_brain.py` | `LocalReasoningEngine` | متحقق في الكود بالمراجعة | استرجاع وترتيب جمل استخراجي محلي 100% (0 USD) بدون LLM خارجي |
| تتبع مراحل الاستدلال | `backend/services/intelligence_observability.py` | `IntelligenceObservability`, `IntelligenceTrace`, `StageTrace` | متحقق في الكود بالمراجعة | ينتج تتبعاً داخل الذاكرة للرد؛ لا يرتبط بمجمع سجلات دائم بعد |

---

## 5. القدرات الحالية المتحققة (Verified Existing Capabilities)

- **تهيئة موحدة للـ Singleton:** يتحقق `app/main.py` من إنشاء نسخة واحدة لـ `IntelligenceService` عند الإقلاع قبل استيراد المعرفة البذرية (مغطى باختبار `tests/test_v95_singleton.py`).
- **عزل وضع المستند النشط (Document-Scoped Mode):** عند تفعيل مستند محدد في `POST /api/chat` أو `/api/intelligence/chat`، يقيد المنظومة نطاق الاسترجاع على المستند المحدد.
- **تطبيع اللغة العربية وتوسيع الاستعلام:** توجد وحدات `arabic_normalizer.py` و`semantic_expander.py` و`terminology_service.py` لتوحيد الألف والهاء والتاء المربوطة ومطابقة المصطلحات الثنائية.
- **ذاكرة الجلسة وتضاؤلها الزمني:** يوجد `backend/services/memory_service.py` (`MemoryService.calculate_decay`, `rank_memories`) مع اختبارات وحدة في `tests/test_v75_memory.py` و`tests/test_v96_context_resolver.py`.
- **مسار تشغيل محلي كامل دون إنترنت:** بفضل `LocalReasoningEngine` و`EchoProvider` و`OllamaProvider`، يمكن للنظام الرد محلياً دون أي استدعاء سحابي.

---

## 6. الفجوات والمخاطر الحالية (Current Gaps & Risks)

1. **ثغرة توثيق الإجابات الخارجية (External Grounding Bypass — حرجة):** في الفرع المفتوح/السحابي داخل `ConversationOrchestrator`، يُعتمد نص النموذج مباشرة دون تمريره على نفس مسار `ClaimGrounding` المطبق على الفرع المحلي/المستندي (متطابق مع فجوة `YAI-SOURCE-PLAN-001` §3.2).
2. **تلوث الرسم البياني المعرفي بمخرجات المحادثات (Graph Contamination — عالية):** إدراج نص السؤال والإجابة المولدة في الرسم البياني المعرفي يحول هلوسات محتملة إلى عقد معرفة لاحقة.
3. **إدارة غير محكمة لميزانية الرموز (Token Budget — عالية):** إرسال سياق محادثة طويل ومقاطع RAG كثيرة يستهلك فوراً حد `8,000 TPM` في Groq المجاني أو يضرب حدود السياق في النماذج المحلية الصغيرة (مثل 7B).
4. **صمت التراجع (Silent Fallback — متوسطة):** عند فشل المزود السحابي في `HybridProvider`، يتم التراجع إلى المحلي أو `EchoProvider` دون إرجاع رمز سبب منظم (`fallback_reason`: `quota_429`, `timeout`, `offline`).
5. **غياب مقياس جودة معياري مُثبت (Benchmark Gap — متوسطة):** رغم وجود `tests/benchmarks/test_v102_intelligence_reality_benchmark.py`، لا يوجد خط أساس منشور مرتبط بـ Commit SHA لقياس دقة العربية/الإنجليزية ونسبة الهلوسة.

---

## 7. المعمارية المستهدفة (Target Architecture)

تُبنى نواة الذكاء الاصطناعي كخط أنابيب حتمي من **9 مراحل** مرتبط بعقد واحد (`CoreTurnContext`) يمرر عبر كل مرحلة دون حالة جانبية خفية:

1. **فهم المدخلات (`InputUnderstanding`):** كشف اللغة، تطبيع النص العربي، استخراج القيود الصريحة (مستند فقط / معرفة داخلية / بحث شامل)، وكشف محاولات حقن التعليمات.
2. **حل السياق وتفكيك المهمة (`ContextResolver` + `TaskDecomposer`):** فك الإحالات الضميرية من ذاكرة الجلسة المصرح بها فقط، وتقسيم الأسئلة المركبة إلى استعلامات فرعية محدودة (بحد أقصى 3 استعلامات فرعية لتوفير الحصة).
3. **توجيه الاسترجاع (`KnowledgeRouter`):** استدعاء مخازن المعرفة المصرح بها (وفق `YAI-KNOWLEDGE-PLAN-001`) وموصلات المصادر (وفق `YAI-SOURCE-PLAN-001`) مع تمرير `KnowledgeAccessContext` قبل الاسترجاع.
4. **فحص التناسق وتخطيط الإجابة (`ConsistencyEngine` + `AnswerPlanner`):** كشف التعارضات بين المقاطع المسترجعة، وتطبيق **ضاغط ميزانية الرموز (Token Budget Packer)** لضمان عدم تجاوز الحد المسموح للمزود النشط.
5. **التوليد الهجين عبر طبقة النماذج (`ModelRouter` من `YAI-MODELS-PLAN-001`):** تنفيذ الطلب على Ollama المحلي أو المزود السحابي المجاني المهيأ، مع تراجع تلقائي موثق إلى `LocalReasoningEngine` (استخراجي) عند الانقطاع.
6. **ربط الادعاءات الموحد (`UnifiedClaimGrounding`):** فحص كل ادعاء جوهري في المسودة (سواء أتى من مصدر محلي أم خارجي) وربطه بمعرّف مقطع حقيقي، أو وسمه كشرح عام، أو تفعيل سياسة الامتناع (`AbstentionPolicy`) في وضع المستند المحدد.
7. **ناقد الجودة والسياسة اللغوية (`ResponseCritic` + `LanguagePolicy`):** التحقق من عدم وجود تسريب لغوي، وضمان مطابقة لغة المستخدم، وتنظيف أي بقايا تعليمات داخلية.
8. **تجميع الاستجابة النهائية (`ResponseAssembler`):** بناء حزمة الاستجابة المتضمنة النص، الاستشهادات المتحققة، الوضع الفعلي، المزود المستخدم، وحالة التراجع إن وجدت.
9. **التتبع والتغذية الراجعة (`Observability & Memory`):** تسجيل `IntelligenceTrace`، وحفظ ملخص المحادثة في `memories` بوسم `provenance_type = "conversation_context"` (محظور استخدامه كدليل رسمي أو إدخاله تلقائياً في `KnowledgeGraph`).

---

## 8. المخططات المعمارية (Architecture Diagrams)



```mermaid
sequenceDiagram
    participant U as User / UI (YAI-UI)
    participant S as Security Gate (YAI-SECURITY)
    participant C as ConversationOrchestrator (YAI-CORE)
    participant K as Knowledge & Sources (YAI-KNOWLEDGE / YAI-SOURCE)
    participant M as Model Router (YAI-MODELS)
    participant G as Unified Claim Grounding & Critic

    U->>S: POST /api/chat (message, session_id, mode, active_doc_id)
    S->>C: Verified Claims + KnowledgeAccessContext
    C->>C: InputUnderstanding + ContextResolver + TaskDecomposer
    C->>K: Retrieve Permitted Evidence (Internal / Doc / External)
    K-->>C: Normalized Evidence Chunks + Conflict Flags
    C->>C: AnswerPlanner + Token Budget Packer
    C->>M: Generate Draft (Ollama / Free Cloud / LocalBrain)
    M-->>C: Draft + Provider Metadata + Fallback Reason
    C->>G: Validate Claims (Local & External) + LanguagePolicy
    G-->>C: Grounded Answer + Verified Citations + Diagnostics
    C-->>U: Structured ChatResponse + Trace ID
```

---

## 9. مسؤوليات المكونات (Component Responsibilities)

| المكون | المسؤولية الأساسية | الملفات المالكة |
|---|---|---|
| `IntelligenceService` | الواجهة الواحدة للـ API وإدارة دورة حياة الخط وتهيئة الـ Singleton | `backend/services/intelligence_service.py` |
| `ConversationOrchestrator` | تنفيذ المراحل الـ 9 بالترتيب وجمع `IntelligenceTrace` | `backend/services/conversation_orchestrator.py` |
| `InputUnderstandingEngine` + `QueryAnalyzer` | تحليل اللغة، النية، النطاق، القيود، والتطبيع العربي | `backend/services/input_understanding_engine.py`, `query_analyzer.py`, `arabic_normalizer.py` |
| `ContextResolver` + `MemoryService` | إدارة ذاكرة الجلسة بحدود ملكية صارمة وتضاؤل زمني | `backend/services/context_resolver.py`, `memory_service.py` |
| `AnswerPlanner` + `TaskDecomposer` | تخطيط هيكل الإجابة وضبط ميزانية الرموز | `backend/services/answer_planner.py`, `task_decomposer.py` |
| `ClaimGrounding` + `ConsistencyEngine` | التحقق الموحد من الادعاءات وكشف التناقضات | `backend/services/claim_grounding.py`, `consistency_engine.py` |
| `ResponseCritic` + `LanguagePolicy` | ضبط جودة الصياغة والتكافؤ العربي/الإنجليزي | `backend/services/response_critic.py`, `language_policy.py`, `mismatch_detector.py` |
| `LocalReasoningEngine` | محرك استدلال استخراجي محلي كامل يعمل دون إنترنت وبصفر تكلفة | `backend/services/local_brain.py` |

---

## 10. أدوار المستخدمين والصلاحيات (User Roles & Permissions)

| الدور | صلاحيات نواة الاستدلال | القيود الأمنية |
|---|---|---|
| `guest` | استخدام `POST /api/chat` في الوضع العام المحدود (وفق سياسة المالك) | جلسة مؤقتة بلا وصول للمستندات الخاصة أو المعرفة الشخصية أو التتبع الداخلي |
| `user` | محادثات شخصية، مستنداته الخاصة، خطط مذاكرة واختبارات، إرسال تقييم `feedback` | معزول كلياً عن جلسات ومستندات الآخرين؛ لا يرى `audit` أو تفاصيل النماذج |
| `trainer` | كل صلاحيات `user` + اختبار جودة الاسترجاع والمعرفة وتقييم الإجابات | لا يعدل إعدادات المزودين أو مفاتيح الأسرار |
| `developer` | الاطلاع على `IntelligenceTrace` و`/api/intelligence/health` و`/api/intelligence/audit` | لا يصل لمحتوى مستندات المستخدمين الخاصة دون تصريح صريح |
| `admin` | صلاحيات التشخيص والسياسات العامة وضبط حدود التوليد والتراجع | كل تغيير في السياسات يُسجل في سجل التدقيق |

---

## 11. رحلات المستخدم (User Journeys)

1. **رحلة الطالب في المذاكرة من مقرر مرفوع (Document-Scoped Study):** يرفع الطالب ملف PDF، يفعّل وضع "المستند المحدد"، يطلب "لخص الفصل الثالث واستخرج 5 أسئلة امتحان". يقيّد `ConversationOrchestrator` الاسترجاع بـ `document_id` الخاص بالطالب، يبني خطة الإجابة، يوثق أرقام الصفحات، وإذا سأل الطالب عن معلومة غير موجودة في الملف يمتنع النظام بوضوح بدلاً من التأليف.
2. **رحلة الباحث في الوضع الشامل (Comprehensive Research):** يطرح سؤالاً تقنياً مفتوحاً؛ يسترجع `KnowledgeRouter` من RAG المحلي والموصلات المجانية (Wikipedia/arXiv/OpenAlex/Crossref)، ويمرر المسودة عبر `UnifiedClaimGrounding` لفصل المقتطفات الموثقة عن الشرح العام.
3. **رحلة الانقطاع الكامل للإنترنت (Offline Local Mode):** ينقطع الاتصال أو تنتهي حصة Gemini/Groq المجانية (HTTP 429)؛ يتحول المنسق تلقائياً إلى Ollama المحلي أو `LocalReasoningEngine` ويعرض شارة واضحة: "تمت الإجابة محلياً (الوضع الاحتياطي المجاني)".

---

## 12. شاشات الواجهة والتفاعلات (UI Screens & Interactions)

تُنفذ الشاشات فعلياً ضمن خطة [YAI-UI-PLAN-001](https://www.google.com/search?q=UNIFIED_UI_UX_REBUILD_PLAN.md)، وتلتزم النواة بتزويدها بحالات العقد التالية:
- **شارة الوضع الفعلي (Active Mode Badge):** عرض واضح (`المستند المحدد` / `المعرفة الداخلية` / `البحث الشامل`) مع زر تبديل صريح.
- **مؤشر المزود والتراجع (Provider & Fallback Indicator):** يعرض فقط اسم الطبقة (`محلي Ollama` / `سحابي مجاني` / `احتياطي محلي`) دون تسريب مفاتيح أو عناوين داخلية، مع تنبيه لطيف عند تفعيل الوضع الاحتياطي.
- **بطاقات الاستشهاد والتحقق (Verified Citations):** ربط كل مرجع بمقتطف ورقم صفحة/رابط حقيقي، وإخفاء أي درجة ثقة غير معايرة.
- **أزرار التقييم وإعادة المحاولة (Feedback & Retry):** ربط مباشر بـ `POST /api/chat/feedback` و`POST /api/intelligence/feedback`.
- **التوافق الكامل:** RTL/LTR، المظهر الفاتح/الداكن، عرض 320px–1440px (مسؤولية التنفيذ البصري في `YAI-UI-PLAN-001`).

---

## 13. عقود واجهات البرمجة (API Contracts)

### `POST /api/chat` و `POST /api/intelligence/chat`
- **طلب (Request JSON):**
```json
{
  "message": "اشرح خوارزمية البحث الثنائي مع مثال",
  "session_id": "sess_abc123",
  "mode": "auto | internal | document | comprehensive",
  "active_document_id": "doc_456",
  "language": "auto | ar | en",
  "include_diagnostics": false
}
```
- **استجابة مستهدفة (Response JSON):**
```json
{
  "answer": "...",
  "session_id": "sess_abc123",
  "language": "ar",
  "active_mode": "internal",
  "provider_used": "ollama:qwen2.5:7b",
  "fallback_triggered": false,
  "fallback_reason": null,
  "grounding_status": "grounded | partial | abstained | general_explanation",
  "citations": [
    {
      "citation_id": "cit_1",
      "source_id": "src_101",
      "title": "...",
      "source_class": "internal_curated",
      "excerpt": "...",
      "page": 3,
      "url": null
    }
  ],
  "conflicts": [],
  "trace_id": "tr_98765"
}
```
- **نقاط تكميلية قائمة في الكود:** `GET /api/intelligence/health`, `GET /api/intelligence/memory/{session_id}`, `DELETE /api/intelligence/memory/{session_id}`, `POST /api/intelligence/feedback`, `GET /api/intelligence/audit`.

---

## 14. نماذج البيانات (Data Models)

- **الجداول الحالية في `app/data/database.py`:** `conversations`, `memories`, `answer_feedback`, `user_interaction_profiles`, `bilingual_concepts`, `bilingual_aliases`.
- **تطويرات مخططة (للمرحلة التنفيذية لاحقاً):**
  - إضافة حقل `provenance_type` (`conversation_context` | `verified_fact`) إلى جدول `memories` لمنع الخلط مع المصادر المعتمدة.
  - إضافة جدول `intelligence_traces` (اختياري، باحتفاظ محدود 7–30 يوماً في SQLite) لتخزين ملخص مراحل الاستدلال دون تخزين نصوص حساسة كاملة.

---

## 15. الأمن والخصوصية (Security & Privacy)

- **منع حقن التعليمات (Prompt Injection Defense):** تُعامل كل مقاطع المستندات والمصادر الخارجية كبيانات غير موثوقة داخل وسوم فاصلة صريحة (`<retrieved_evidence>`) مع تعليمات نظام تمنع تنفيذ أوامر داخل المحتوى المسترجع.
- **عزل الجلسات والذاكرة:** فرض التحقق من ملكية `session_id` في `GET/DELETE /api/intelligence/memory/{session_id}` و`/api/conversations/{session_id}` (بالتكامل مع `YAI-SECURITY-PLAN-001`).
- **حماية الأسرار:** يمنع تمرير أي متغير بيئي أو مفتاح API ضمن `system prompt` أو `IntelligenceTrace` أو رسائل الخطأ.

---

## 16. معالجة الأخطاء والتعافي (Failure Handling)

| سيناريو الفشل | السلوك المطلوب من النواة |
|---|---|
| نفاد حصة المزود السحابي (`HTTP 429`) | تسجيل الحدث، تفعيل تراجع فوري إلى Ollama المحلي ثم `LocalReasoningEngine`، وإرجاع `fallback_reason="quota_429"` |
| انتهاء المهلة (`Timeout`) | إلغاء الاستدعاء بعد المهلة المحددة (مثلاً 30–60 ثانية)، والتراجع للمحرك المحلي دون تعليق خادم FastAPI |
| غياب الدليل في وضع المستند المحدد | امتناع صريح (`grounding_status="abstained"`) مع رسالة واضحة بالعربية/الإنجليزية بعدم وجود المعلومة في المستند |
| تعارض بين مصدرين | عرض التعارض صراحة مع ذكر المصدرين وتاريخيهما وعدم ترجيح أحدهما عشوائياً |
| نص مدخل فارغ أو يتجاوز `MAX_MESSAGE_CHARS` (`4000`) | رفض مبكر بكود `422` ورسالة مترجمة واضحة |

---

## 17. القابلية للمراقبة والتتبع (Observability)

- إنتاج `trace_id` فريد لكل دورة محادثة عبر `IntelligenceObservability`.
- تسجيل زمن كل مرحلة (ms): `input_ms`, `retrieval_ms`, `planning_ms`, `generation_ms`, `grounding_ms`, `total_ms`.
- عدادات مجمعة (بصفر تكلفة في SQLite/JSON Logs): نسبة نجاح الاسترجاع، نسبة التراجع للمحلي، نسبة الامتناع، ومعدل تقييم المستخدمين (`answer_feedback`).

---

## 18. الأداء وقابلية التوسع (Performance & Scalability)

- **هدف زمن الاستجابة (التخطيطي):** `< 1.5s` للاسترجاع المحلي + التخطيط؛ وزمن التوليد يعتمد على المزود (Ollama محلياً حسب العتاد، أو السحابي المجاني).
- **ميزانية السياق (Context Packing):** حصر عدد المقاطع المرسلة للنموذج بحد أقصى ديناميكي (مثلاً 2,500–4,000 رمز في الحصة المجانية) مع أولوية لأعلى المقاطع صلة وتنوعاً لتجنب تجاوز حد TPM.
- **منع حجب حلقة الأحداث (Async Discipline):** تشغيل الاستدعاءات الشبكية والمحلية الطويلة داخل threadpool أو عميل `httpx.AsyncClient` حتى لا يتوقف خادم Uvicorn عن خدمة الطلبات الأخرى.

---

## 19. استراتيجية الاختبار (Testing Strategy)

- **اختبارات الوحدة القائمة:** الاستفادة من `test_local_brain.py`, `test_v96_answer_planner.py`, `test_v96_context_resolver.py`, `test_v96_language_policy.py`, `test_v96_quality_critic.py`, `test_v96_query_analysis.py`.
- **اختبارات جديدة مطلوبة (تُنظم ضمن `YAI-QA-PLAN-001`):**
  - اختبار مرور الفرع الخارجي عبر `UnifiedClaimGrounding` (منع أي ادعاء غير موثق).
  - اختبار محاكاة `HTTP 429` و`Timeout` للتحقق من التراجع المنظم إلى المحلي مع إرجاع `fallback_reason`.
  - اختبار عدم إدراج مخرجات المحادثة في `graph_nodes` كمعرفة موثقة.
  - اختبار معياري ثنائي اللغة (عربي/إنجليزي) يقيس: دقة الاستشهاد، الامتناع الصحيح، وعدم تسرب اللغة.

---

## 20. معايير القبول (Acceptance Criteria)

1. 100% من الردود في الوضعين الداخلي والخارجي تمر عبر `UnifiedClaimGrounding` و`ResponseCritic`.
2. 0% ترقية تلقائية لمخرجات المحادثات إلى `KnowledgeGraph` كمعرفة موثقة.
3. نجاح التراجع التلقائي عند محاكاة فشل المزود السحابي مع توثيق السبب في الاستجابة والسجل.
4. عدم تسرب أي معلومة خارجية في وضع المستند المحدد (100% التزام في اختبارات الامتناع).
5. اجتياز حزمة الاختبارات العربية/الإنجليزية الآلية وتوثيق النتائج مع Commit SHA.

---

## 21. الاعتماديات وعقود التكامل (Dependencies & Integration Contracts)

| الخطة المرتبطة | نوع العلاقة | عقد التكامل |
|---|---|---|
| `YAI-SOURCE-PLAN-001` | مزود أدلة وموصلات | تستقبل النواة كائنات `NormalizedEvidence` وتعيد نتائج التحقق من الاستشهاد |
| `YAI-KNOWLEDGE-PLAN-001` | مزود RAG والذاكرة والرسوم البيانية | استعلامات `KnowledgeRouter` مع تمرير `KnowledgeAccessContext` |
| `YAI-MODELS-PLAN-001` | مزود طبقة التوليد | واجهة موحدة `ModelRouter.generate()` تعيد النص + اسم المزود + سبب التراجع + استهلاك الرموز |
| `YAI-SECURITY-PLAN-001` | مزود الهوية والصلاحيات | التحقق من الجلسة وملكية المستندات وحماية حقن التعليمات |
| `YAI-UI-PLAN-001` | مستهلك الاستجابات | عقد `ChatResponse` الموحد (النص، الوضع، الاستشهادات، التراجع) |

---

## 22. مسارات العمل المتوازية (Parallel Workstreams)

| المسار | النطاق | شرط البدء |
|---|---|---|
| `C1` — توحيد المنسق والتتبع | تحديث `ConversationOrchestrator` و`CoreTurnContext` | اعتماد عقد الاستجابة في §13 |
| `C2` — توحيد التحقق من الادعاءات | تعميم `ClaimGrounding` على الفرع الخارجي والداخلي | بالتوازي مع `YAI-SOURCE-PLAN-001` (S3) |
| `C3` — ضغط السياق والسياسة اللغوية | بناء `TokenBudgetPacker` وتشديد `LanguagePolicy` | اعتماد حدود النماذج من `YAI-MODELS-PLAN-001` |
| `C4` — فصل ذاكرة المحادثة عن الرسم البياني | إضافة `provenance_type` ومنع التلوث المعرفي | بالتوازي مع `YAI-KNOWLEDGE-PLAN-001` |

---

## 23. مراحل التنفيذ (Implementation Phases)

- **المرحلة 1 (إغلاق فجوات الثقة — أولوية قصوى):** إيقاف الترقية التلقائية للمحادثات إلى الرسم البياني، وتمرير الفرع الخارجي عبر `ClaimGrounding`، وإظهار `fallback_reason`.
- **المرحلة 2 (التحسين العربي وميزانية الرموز):** تطبيق ضاغط السياق للحصص المجانية، وتحسين `TaskDecomposer` و`LanguagePolicy`.
- **المرحلة 3 (المعايرة والاختبار المعياري):** بناء مجموعة التقييم العربية/الإنجليزية وقياس الدقة والهلوسة وتثبيت خط الأساس قبل موعد `2027-10-10`.

---

## 24. ملكية الملفات والوحدات (File & Module Ownership)

- **ملكية حصرية لـ `YAI-CORE-PLAN-001`:** `backend/services/intelligence_service.py`, `conversation_orchestrator.py`, `input_understanding_engine.py`, `query_analyzer.py`, `context_resolver.py`, `task_decomposer.py`, `answer_planner.py`, `claim_grounding.py`, `consistency_engine.py`, `response_critic.py`, `mismatch_detector.py`, `language_policy.py`, `local_brain.py`, `arabic_normalizer.py`, `semantic_expander.py`, `intelligence_observability.py`, `app/services/ai_service.py`.
- **ملكية مشتركة (تتطلب مراجعة ثنائية):** `backend/services/knowledge_router.py` (مع `YAI-KNOWLEDGE-PLAN-001` و`YAI-SOURCE-PLAN-001`).

---

## 25. المخاطر والتخفيف (Risks & Mitigations)

| الخطر | الأثر | خطة التخفيف |
|---|---|---|
| بطء الاستدلال متعدد الخطوات على أجهزة الطلاب المتوسطة | مرتفع | جعل `TaskDecomposer` اختيارياً للأسئلة المعقدة فقط، والاحتفاظ بمسار سريع (Fast Path) للأسئلة المباشرة |
| استهلاك سريع لحصة Gemini/Groq المجانية عند إعادة المحاولة | مرتفع | منع التكرار الأعمى عند `HTTP 429` اليومي والانتقال فوراً للمسار المحلي |
| تضارب تعديلات `ConversationOrchestrator` مع خطة المصادر | متوسط | تثبيت واجهة `NormalizedEvidence` كعقد فاصل قبل بدء التطوير |

---

## 26. خارج النطاق (Out of Scope)

- تدريب أو ضبط دقيق (Fine-tuning) للأوزان العصبية للنماذج اللغوية الضخمة.
- بناء واجهات مستخدم أو محركات تصدير ملفات (تقع في `YAI-UI-PLAN-001` و`YAI-DEVELOPER-PLAN-001`).
- استدعاء أدوات خارجية مدفوعة أو وكلاء تصفح مدفوعين.

---

## 27. تعريف الإنجاز (Definition of Done)

- اجتياز جميع معايير القبول في القسم 20.
- توثيق نتيجة تشغيل `pytest` الكاملة مع Commit SHA دون أي فشل في اختبارات النواة.
- عدم وجود أي اعتماد مدفوع أو تكلفة خفية في جميع مسارات الاستدلال.

---

## 28. الأسئلة المفتوحة والقرارات المطلوبة (Open Questions & Decisions Required)

1. **قرار المالك 1:** هل يُسمح للزائر (`guest`) بتفعيل "البحث الشامل" (الذي يستهلك حصة API المجانية المشتركة)، أم يُقصر الزائر على المعرفة الداخلية أو حد يومي صارم للرسائل؟
2. **قرار المالك 2:** ما هو الحد الأقصى المفضل لزمن انتظار النموذج السحابي قبل التراجع التلقائي للمحرك المحلي (المقترح: 25 ثانية)؟
3. **قرار المالك 3:** هل نعتمد حفظ `intelligence_traces` في SQLite لمدة 14 يوماً لتسهيل التشخيص، أم الاكتفاء بإرجاعها للمطور عند الطلب لتقليل حجم القاعدة؟

---

## 29. فحص شرط صفر التكلفة وسير عمل مساعد Gemini (Mandatory Zero-Cost Audit)

### جدول التكلفة للمكونات
| العنصر | الحل المقترح | التكلفة | تصنيف التكلفة | حدود الاستخدام | البديل المجاني/المحلي |
|---|---|---|---|---|---|
| نواة التنسيق والاستدلال | Python / FastAPI + `LocalReasoningEngine` | `0 USD` | مجاني بالكامل ومفتوح المصدر | محدودة بموارد الجهاز المضيف فقط | لا يحتاج بديلاً (مفتوح المصدر) |
| المعالجة العربية والتطبيع | وحدات Python محلية + `rank-bm25` + `scikit-learn` | `0 USD` | مجاني بالكامل ومفتوح المصدر | يعمل محلياً دون إنترنت | البحث المعجمي المدمج في SQLite |
| توليد الإجابات (أساسي محلي) | Ollama (`qwen2.5:7b` / `llama3.2`) | `0 USD` | مجاني بالكامل ومفتوح المصدر | يتطلب جهازاً بذاكرة 8–16GB RAM | `LocalReasoningEngine` (يعمل على أي جهاز بلا GPU) |
| توليد الإجابات (سحابي مساعد) | Gemini Free Tier / Groq Free Tier | `0 USD` ضمن الحدود | مجاني ضمن حصة استخدام محدودة | قيود RPM/TPM/RPD صارمة وقابلة للتغيير (429 عند التجاوز) | Ollama المحلي + `LocalReasoningEngine` |
| مساعد التطوير (Gemini API) | مفتاح المالك عبر متغير بيئة محلي فقط | `0 USD` ضمن الحصة المجانية | مجاني ضمن حصة استخدام محدودة | حصة مجانية مشتركة على مستوى المشروع (لا يُرفع إلى Git أبداً) | المراجعة اليدوية / Ollama محلياً |

### إجابات أسئلة الاعتماد الستة الإلزامية
1. **هل يمكن بناء هذا الجزء بتكلفة صفر؟** نعم، 100% من الشيفرة والمكتبات (`FastAPI`, `scikit-learn`, `rank-bm25`, `LocalReasoningEngine`) مجانية ومفتوحة المصدر.
2. **هل جميع الخدمات المقترحة مجانية فعلاً؟** نعم؛ المكونات المحلية مجانية بالكامل، والمزود السحابي (Gemini/Groq) يُستخدم حصراً ضمن الحصة المجانية المؤكدة دون ربط بطاقة دفع.
3. **هل توجد حدود أو قيود للحصة المجانية؟** نعم؛ Gemini وGroq يفرضان حدود RPM وTPM وRPD يومية قابلة للتغيير، وعند تجاوزها يعود خطأ `429`.
4. **هل يمكن تشغيل الجزء محلياً عند انقطاع الخدمات الخارجية؟** نعم؛ عبر Ollama المحلي أو `LocalReasoningEngine` الاستخراجي دون إنترنت نهائياً.
5. **هل توجد تكلفة مخفية أو اعتماد على خدمة مدفوعة؟** لا توجد أي خدمة مدفوعة أو بطاقة مطلوبة؛ النظام مصمم لرفض الترقية التلقائية المدفوعة.
6. **هل يستطيع المالك تشغيل النظام دون دفع أي مبلغ؟** نعم، بالكامل ضمن الموارد المحلية أو الحصة المجانية الموضحة.

---

## Status reconciliation — 2026-12-26

For the current cross-plan implementation state, verified code evidence, CI boundaries, and remaining release gates, see [IMPLEMENTATION_STATUS_2026-12-26.md](IMPLEMENTATION_STATUS_2026-12-26.md). This status addendum supersedes older baseline/status statements in this document where they conflict; it does not mark the plan complete or certify production readiness.
