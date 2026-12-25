# Yemen AI — Unified Knowledge Management, Data Ingestion & Training Plan

> **Document ID:** `YAI-KNOWLEDGE-PLAN-001`  
> **Version:** `1.0.0`  
> **Status:** DRAFT ENGINEERING PLAN — PENDING OWNER & INDEPENDENT REVIEW (NOT IMPLEMENTED)  
> **Baseline branch:** `main` (Commit `49ab497`, Runtime `10.2.0`)  
> **Baseline date:** 2026-12-25  
> **Target Milestone:** `2027-10-10` (تاريخ تخطيطي وليس ضمان إطلاق)  
> **Owner:** Mohammed Ghaleb Alaosimi (M.GH.AL)  
> **Cost Policy:** `0 USD — ZERO COST` (إلزامي وغير قابل للتفاوض)  
> **Related Reference Plans:** [YAI-UI-PLAN-001](https://www.google.com/search?q=UNIFIED_UI_UX_REBUILD_PLAN.md) · [YAI-SOURCE-PLAN-001](https://www.google.com/search?q=UNIFIED_SOURCE_INTELLIGENCE_PLAN.md) · [YAI-CORE-PLAN-001](https://www.google.com/search?q=UNIFIED_AI_CORE_PLAN.md)

---

## 1. هوية الوثيقة (Document Identity)

| الحقل | القيمة |
|---|---|
| معرف الوثيقة (Document ID) | `YAI-KNOWLEDGE-PLAN-001` |
| العنوان الرسمي | Unified Knowledge Management, Data Ingestion & Training System |
| الإصدار والحالة | `1.0.0` — خطة هندسية قيد المراجعة (مرحلة التخطيط فقط) |
| المالك والمنظومة | Mohammed Ghaleb Alaosimi — Yemen AI / M.GH.AL |
| النطاق | استيعاب الملفات (PDF/DOCX/OCR)، التقطيع (Chunking)، الفهرسة الهجينة (SQLite Vector + BM25 + TF-IDF)، الرسم البياني المعرفي، المعرفة البذرية والشخصية وذاكرة المشاريع، حزم المعرفة، خطوط التدريب الدفعي والمستمر |
| المستودع المرجعي | `https://github.com/mghalaosimi-web/yemen-ai` (`main` @ `49ab497`) |
| المخطط المرجعي | [docs/diagrams/yai-unified-system-architecture.svg](https://www.google.com/search?q=diagrams%2Fyai-unified-system-architecture.svg) |

---

## 2. الملخص التنفيذي (Executive Summary)

تضع هذه الخطة المعمارية الموحدة لمنظومة إدارة المعرفة واستيعاب البيانات والتدريب في **Yemen AI**. يكشف فحص المستودع الحالي عن قاعدة غنية تشمل 32 جدولاً في SQLite، ومخزن متجهات محلي (`SqliteVectorStore` و`JsonVectorStore`)، ومعرفة بذرية منظمة في `knowledge_seed/`، وخطوط تدريب دفعي ومستمر (`backend/training/`). في المقابل، أظهر الفحص فجوات عملية مهمة: أبرزها أن موجه واجهات `backend/api/knowledge_v101.py` موجود في الكود **لكنه غير مركّب (`not mounted`) في `app/main.py`**، وأن مكتبتي `rank-bm25` و`scikit-learn` مضافتان في `requirements.txt` دون دمجهما بعد في `backend/rag/service.py`، وأن حاوية `Dockerfile` لا تثبت أداة النظام `tesseract-ocr` مما يعطل OCR داخل Docker، بالإضافة إلى أن التخزين السحابي المجاني في Render مؤقت (Ephemeral) ويمسح قاعدة البيانات عند إعادة التشغيل.

تقدم هذه الخطة تصميماً متكاملاً يحقق **استيعاباً موثوقاً وفهرسة هجينة محلية وتدريباً مستمراً منضبطاً بتكلفة 0 USD بالكامل**، مع عزل تام بين المعرفة العامة ومستندات المستخدمين الخاصة، وحلول واضحة لمشكلة القرص المؤقت.

---

## 3. الأهداف وغير الأهداف (Goals & Non-Goals)

### الأهداف (Goals)
1. دمج الاسترجاع الهجين المحلي (`rank-bm25` + `scikit-learn` TF-IDF + `SqliteVectorStore` + `HeuristicReranker`) داخل `backend/rag/service.py` لرفع دقة الاسترجاع العربي والإنجليزي بتكلفة `0 USD`.
2. توحيد مسار استيعاب المستندات (`PDF`, `DOCX`, `TXT`, `MD`, `JSON`, `CSV`) مع معالجة OCR محلية عربية/إنجليزية (عبر `Tesseract OCR` + `PyMuPDF`) وحدود حماية للذاكرة والزمن.
3. تفعيل حوكمة المعرفة الكاملة: إصدارات المعرفة (`knowledge_versions`)، كشف التعارضات (`knowledge_conflicts`)، حزم المعرفة (`knowledge_packs`)، وتحديد مصير مسارات `backend/api/knowledge_v101.py`.
4. فصل صارم لنطاقات الوصول (`global_curated`, `course_shared`, `project_scoped`, `user_private`) بحيث لا يتسرب أي مقطع مستند خاص بين المستخدمين.
5. جعل عملية التدريب (`TrainingPipeline` و`BatchTrainingManager` و`ContinuousTrainingWorker`) قابلة للتكرار والتدقيق مع تقارير جودة واضحة.

### غير الأهداف (Non-Goals)
- لا تشمل الخطة شراء أو ربط قواعد متجهات سحابية مدفوعة (مثل Pinecone أو Weaviate المدفوعة).
- لا تشمل الخطة إعادة تدريب أوزان النماذج اللغوية (GPU Fine-tuning)؛ "التدريب" في Yemen AI يعني **التدريب المعرفي والفهرسة والإثراء الهيكلي وبناء المفاهيم والاختبارات**.
- لا تشمل الخطة البحث في المصادر الخارجية (مسؤولية [YAI-SOURCE-PLAN-001](https://www.google.com/search?q=UNIFIED_SOURCE_INTELLIGENCE_PLAN.md)).

---

## 4. خط الأساس الحالي في المستودع (Existing Repository Baseline)

| المكوّن | المسار الفعلي | الفئة / الدالة | حالة التحقق | الملاحظة والقيود الحالية |
|---|---|---|---|---|
| محرك RAG | `backend/rag/service.py` | `RAGService` (`ingest`, `context`, `answer_prompt`) | متحقق في الكود بالمراجعة | لم يدمج `rank-bm25` و`scikit-learn` بعد رغم وجودهما في `requirements.txt` |
| مخازن المتجهات | `backend/rag/sqlite_store.py`, `store.py` | `SqliteVectorStore`, `JsonVectorStore` | متحقق في الكود بالمراجعة | يدعم إزالة التكرار بالبصمة (`_content_fingerprint`)؛ SQLite هو الموصى به |
| التقطيع والتضمين والترتيب | `chunker.py`, `embedding_provider.py`, `reranker.py` | `chunk_text`, `HashEmbeddingProvider`, `HybridEmbeddingProvider`, `HeuristicReranker` | متحقق في الكود بالمراجعة | التضمين الافتراضي `HashEmbeddingProvider` سريع ومجاني لكنه دلالياً أضعف من النماذج الدلالية |
| استيراد المعرفة البذرية | `app/services/seed_importer.py`, `knowledge_seed/` | `import_seed_knowledge`, `seed_status` | موجود ويحتاج اختباراً تشغيلياً | يحتوي على 16 مجلداً معرفياً (عربي/إنجليزي) ومصطلحات ثنائية `terms.json` |
| خطوط التدريب | `backend/training/pipeline.py`, `batch_training.py`, `continuous_worker.py`, `service.py` | `KnowledgeTrainingPipeline`, `BatchTrainingManager`, `ContinuousTrainingWorker` | موجود ويحتاج اختباراً تشغيلياً | العامل المستمر داخل نفس العملية؛ يضيع حالته على القرص المؤقت في Render |
| واجهات المعرفة v10.1 | `backend/api/knowledge_v101.py` | 8 مسارات (`/knowledge/domains`, `/knowledge/conflicts`, إلخ) | **موجود لكنه غير مفعّل** | **غير مستورد ولا مركّب في `app/main.py`** — يحتاج قرار دمج وحماية صلاحيات |
| خدمات المعرفة المتقدمة | `personal_knowledge_service.py`, `project_memory_service.py`, `knowledge_graph.py`, `knowledge_pack_registry.py`, `knowledge_quality_validator.py` | فئات مستقلة في `backend/services/` | متحقق في الكود بالمراجعة | تتطلب ربطاً موحداً بدورة حياة واضحة وواجهات محمية |

---

## 5. القدرات الحالية المتحققة (Verified Existing Capabilities)

- **منع التكرار بالبصمة (Deduplication):** يطبق `SqliteVectorStore` و`seed_importer.py` بصمة محتوى لمنع إعادة إدخال المقاطع المكررة (مغطى بـ `tests/test_v95_dedup.py`).
- **إعادة بناء الفهرس (Index Rebuild):** تتوفر مسارات `POST /api/intelligence/rebuild-index` و`POST /api/intelligence/rebuild-from-db` (مغطاة بـ `tests/test_v95_rebuild.py`).
- **عزل المستندات الخاصة:** `backend/services/access_control.py` (`KnowledgeAccessContext`, `filter_by_access_scope`) مع اختبارات في `tests/test_v101_access_scopes.py` و`tests/test_v103_security_and_rag_hardening.py`.
- **مساحة عمل المستندات الدراسية:** تلخيص، نقاط رئيسية، مخطط، مقارنة مستندين، خطط مذاكرة، واختبارات عبر `/api/chat/documents/*` و`/api/study/courses`.

---

## 6. الفجوات والمخاطر الحالية (Current Gaps & Risks)

1. **مسارات `knowledge_v101.py` اليتيمة (عالية):** 8 نقاط نهاية معرفية موجودة في الملف لكنها غير مركبة في `app/main.py` وغير محمية بسياسة RBAC موحدة.
2. **فشل OCR داخل Docker (عالية):** `requirements.txt` يثبت `pytesseract`، بينما `Dockerfile` مبني على `python:3.11-slim` بدون `tesseract-ocr` و`tesseract-ocr-ara`؛ أي ملف PDF ممسوح ضوئياً سيفشل استخراج نصه في الحاوية.
3. **غياب دمج BM25/TF-IDF الفعلي (متوسطة):** الاعتماد الأساسي على `HashEmbeddingProvider` يضعف دقة البحث في النصوص العربية ذات الاشتقاقات المتعددة.
4. **ضياع المعرفة المرفوعة في Render Free (حرجة للسحابة):** لأن Render Free يستخدم قرصاً مؤقتاً، فإن أي ملفات أو دورات تدريبية تُرفع على السحابة تُحذف عند السكون أو إعادة النشر (يجب معالجتها مع `YAI-INFRA-PLAN-001`).
5. **غياب بوابة جودة قبل النشر المعرفي (متوسطة):** لا توجد حالة `draft -> reviewed -> approved -> deprecated` مفروضة بصرامة على جميع حزم المعرفة.

---

## 7. المعمارية المستهدفة (Target Architecture)

تعمل المنظومة عبر 4 طبقات متكاملة:
1. **طبقة الاستيعاب والتنقية (Ingestion & Extraction Layer):** التحقق من نوع الملف وحجمه (حد 25MB)، استخراج النص عبر `pypdf`/`PyMuPDF`/`python-docx`، وتفعيل `Tesseract OCR (ara+eng)` فقط للصفحات المصورة مع مهلة وحد ذاكرة، ثم تطبيع العربية وتوليد بصمة SHA-256.
2. **طبقة التقطيع والفهرسة الهجينة (Hybrid Indexing Layer):** تقطيع واعٍ بالفقرات والجمل (`chunker.py`) مع الحفاظ على `page_number` و`section_title`، وفهرسة مزدوجة في **SQLite FTS5 / BM25 (`rank-bm25`)** + **متجهات محلية (`SqliteVectorStore`)** + **إعادة ترتيب (`HeuristicReranker`)** — وكلها 100% محلية ومجانية (`0 USD`).
3. **طبقة حوكمة المعرفة والرسوم البيانية (Governance & Graph Layer):** إدارة دورة حياة المعرفة (`draft`, `approved`, `quarantined`, `deprecated`)، كشف التعارضات (`knowledge_conflicts`)، حفظ الإصدارات (`knowledge_versions`)، وبناء `KnowledgeGraph` حصراً من المصادر المعتمدة (وليس من مخرجات الدردشة).
4. **طبقة التدريب والإثراء المستمر (Knowledge Training Layer):** تشغيل `KnowledgeTrainingPipeline` و`BatchTrainingManager` بوظائف غير متزامنة قابلة للإلغاء والإعادة، وتوليد تقارير تدريب (`training_reports`)، وإدارة `ContinuousTrainingWorker` بتحكم صريح (يدوي أو مجدول محلياً).

---

## 8. المخططات المعمارية (Architecture Diagrams)

```mermaid
flowchart LR
    F["Uploaded File / Seed / Course"] --> V["Validation (Ext, MIME, Size, Hash)"]
    V --> E["Extractor (PyMuPDF / python-docx / Tesseract OCR ara+eng)"]
    E --> N["Arabic Normalizer + Semantic Chunker (Page & Section Metadata)"]
    N --> Q["Quality Validator & Conflict Check"]
    Q --> S1["SQLite Vector Store (Scoped)"]
    Q --> S2["BM25 / SQLite FTS5 Lexical Index"]
    Q --> S3["Curated Knowledge Graph (Approved Only)"]
    S1 --> R["Hybrid Retriever + Reranker (0 USD)"]
    S2 --> R
    S3 --> R
    R --> C["YAI-CORE (ConversationOrchestrator)"]
```

---

## 9. مسؤوليات المكونات (Component Responsibilities)

| المكون | المسؤولية |
|---|---|
| `IngestionPipeline` | التحقق، الاستخراج، OCR المحلي، تسجيل `ingestion_jobs` |
| `HybridRAGService` | الدمج الموزون بين BM25 والمتجهات المحلية وإعادة الترتيب مع تصفية `access_scope` قبل الإرجاع |
| `KnowledgeGovernanceService` | إدارة الإصدارات، حزم المعرفة، حالات الاعتماد، وحل التعارضات |
| `TrainingOrchestrator` | إدارة `TrainingService` و`BatchTrainingManager` و`ContinuousTrainingWorker` وتقارير التدريب |
| `DocumentWorkspaceService` | إدارة مستندات المستخدم الخاصة، المقارنات، خطط المذاكرة، والاختبارات |
| `Personal & Project Memory` | إدارة `personal_facts` و`project_states` معزولة لكل مستخدم ومشروع |

---

## 10. أدوار المستخدمين والصلاحيات (User Roles & Permissions)

| الدور | الصلاحيات المعرفية |
|---|---|
| `guest` | قراءة المعرفة العامة المعتمدة فقط عبر المحادثة؛ ممنوع الرفع أو التعديل أو التدريب |
| `user` | رفع وحذف والبحث في مستنداته الخاصة (`/api/chat/documents/*`)، ومقرراته الدراسية وفق السياسة |
| `trainer` | إدارة مجموعات البيانات (`/api/datasets`), إضافة/تحديث المعرفة، تشغيل التدريب (`/api/training/*`) والمزامنة وحل التعارضات |
| `developer` | إعادة بناء الفهرس (`/api/intelligence/rebuild-*`), فحص إحصاءات المعرفة والرسم البياني |
| `admin` | كامل صلاحيات الحوكمة، اعتماد/إيقاف حزم المعرفة، وسياسات الاحتفاظ والنسخ الاحتياطي |

---

## 11. رحلات المستخدم (User Journeys)

1. **المدرب يرفع كتاباً جامعياً لبناء حزمة معرفة:** يرفع الملف في بوابة التدريب -> يُنشأ سجل `ingestion_job` -> يستخرج النص (مع OCR للصفحات المصورة) -> يُفحص التكرار والتعارض -> يُحفظ بحالة `pending_review` -> يعتمده المدرب ليصبح متاحاً للطلاب مع رقم الصفحة.
2. **الطالب يرفع ملخصه الخاص:** يُحفظ بوسم `access_scope = user:<id>` -> يظهر للطالب فقط -> يستطيع توليد خطة مذاكرة واختبار منه -> عند الحذف يُزال الملف الفيزيائي ومقاطعه من SQLite فوراً.
3. **إعادة التهيئة من المعرفة البذرية (Seed Re-hydration):** عند تشغيل نسخة سحابية جديدة (مثل Render)، يعيد `seed_importer.py` تحميل `knowledge_seed/` تلقائياً وبشكل حتمي دون تكرار.

---

## 12. شاشات الواجهة والتفاعلات (UI Screens & Interactions)

تُبنى الشاشات ضمن بوابة التدريب وبوابة الطالب في [YAI-UI-PLAN-001](https://www.google.com/search?q=UNIFIED_UI_UX_REBUILD_PLAN.md)، مع التزام هذه الخطة بتوفير البيانات والحالات التالية:
- **جدول مهام الاستيعاب (`ingestion_jobs`):** الحالة (`queued`, `processing`, `completed`, `failed`)، نسبة التقدم، عدد المقاطع المستخرجة، ورسالة الخطأ الواضحة إن فشلت عملية OCR أو القراءة.
- **لوحة تعارضات المعرفة (`knowledge_conflicts`):** عرض المقاطع المتعارضة جنباً إلى جنب مع أزرار `اعتماد الأحدث` / `الإبقاء على السابق` / `تعليق`.
- **بطاقات المستندات الخاصة:** مؤشر الخصوصية ("خاص بك فقط")، عدد الصفحات، حجم الملف، وزر الحذف النهائي مع تأكيد صريح.

---

## 13. عقود واجهات البرمجة (API Contracts)

- **المسارات القائمة:**
  - `GET/POST/DELETE /api/datasets`, `POST /api/datasets/upload`, `POST /api/datasets/{id}/ingest`
  - `GET /api/ingestion/jobs`, `GET/POST/DELETE /api/knowledge`
  - `GET/POST/DELETE /api/chat/documents*` (بحث، تلخيص، نقاط رئيسية، مخطط، مقارنة، خطة مذاكرة، اختبار)
  - `GET /api/training/status`, `POST /api/training/run`, `GET /api/training/auto-sync/status`, `POST /api/training/auto-sync/run`
  - `GET /api/graph/overview`, `GET /api/graph/search`, `POST /api/graph/ingest`
  - `GET /api/seed/status`, `POST /api/seed/import`
- **مسارات مخططة للدمج والحماية (موجودة حالياً غير مركبة في `backend/api/knowledge_v101.py`):**
  - تركيبها تحت البادئة `/api/v1/knowledge/*` بعد إضافة `Depends(require(...))` لها جميعاً، وتوثيقها ضمن `YAI-DEVELOPER-PLAN-001`.

---

## 14. نماذج البيانات (Data Models)

تعتمد المنظومة على الجداول الموجودة في `app/data/database.py`:
- `datasets`, `ingestion_jobs`, `knowledge`, `knowledge_versions`, `knowledge_sources`, `knowledge_conflicts`, `knowledge_packs`.
- `training_runs`, `training_reports`, `batch_training_jobs`, `study_courses`.
- `graph_nodes`, `graph_edges`, `graph_sources`.
- `personal_facts`, `personal_fact_versions`, `project_states`, `project_versions`, `project_issues`, `project_tasks`.
- **تعديل مخطط (للمرحلة التنفيذية):** إضافة فهرس افتراضي `SQLite FTS5` للمقاطع النصية، وإضافة حقل `status` (`draft | approved | quarantined | deprecated`) و`content_sha256` حيثما ينقصان.

---

## 15. الأمن والخصوصية (Security & Privacy)

- التحقق الصارم من امتداد الملف وMagic Bytes لمنع رفع ملفات تنفيذية مقنّعة.
- منع اختراق المسارات (Path Traversal) بتوليد أسماء ملفات UUID آمنة داخل `data/uploads/`.
- فرض حدود موارد على `PyMuPDF` و`pytesseract` (حد أقصى لعدد صفحات OCR في الطلب الواحد، مثلاً 30 صفحة، لمنع استهلاك الذاكرة الكاملة في الحاويات المجانية).
- تصفية `access_scope` داخل استعلام SQLite مباشرة قبل إعادة أي نتيجة للذاكرة أو للنموذج.

---

## 16. معالجة الأخطاء والتعافي (Failure Handling)

- فشل استخراج ملف تالف أو محمي بكلمة مرور: تسجيل الحالة `failed` في `ingestion_jobs` مع سبب مفهوم دون إسقاط الخادم أو ترك ملفات يتيمة.
- غياب أداة `tesseract` على جهاز محلي: الاستمرار في استخراج النصوص الرقمية مع إرجاع تحذير واضح للمستخدم بأن "الصفحات المصورة تتطلب تثبيت Tesseract OCR".
- انقطاع مهمة تدريب دفعي: دعم استئناف المهمة من آخر ملف لم يُفهرس باستخدام بصمة الملف.

---

## 17. القابلية للمراقبة والتتبع (Observability)

- مقاييس مخزنة محلياً: إجمالي المستندات، عدد المقاطع لكل نطاق، نسبة نجاح الاستيعاب، متوسط زمن الاسترجاع الهجين، وعدد التعارضات المفتوحة.
- تسجيل كل عملية تدريب أو إعادة بناء فهرس في `training_runs` و`activities` و`system_events`.

---

## 18. الأداء وقابلية التوسع (Performance & Scalability)

- تفعيل وضع `WAL` في SQLite لتسريع القراءة المتزامنة مع الكتابة أثناء الاستيعاب.
- تحميل فهرس BM25 بالذاكرة مع تحديث تدريجي (Incremental) أو استخدام `SQLite FTS5` لتقليل استهلاك الذاكرة العشوائية (RAM) في البيئات المجانية (512MB RAM على Render Free).
- تقييد حجم الملفات المرفوعة بـ `25MB` (قابل للضبط عبر `YEMEN_AI_MAX_UPLOAD_MB`).

---

## 19. استراتيجية الاختبار (Testing Strategy)

- الاستناد إلى الاختبارات القائمة: `test_v91_training_pipeline.py`, `test_v95_chunker.py`, `test_v95_dedup.py`, `test_v95_rebuild.py`, `test_v101_access_scopes.py`, `test_v101_batch_training.py`, `test_v101_conflicts.py`, `test_v105_study_and_continuous_training.py`.
- اختبارات مطلوبة إضافية: اختبار دقة الاسترجاع الهجين (BM25 vs Hash) على استعلامات عربية بتشكيل وبدونه، اختبار عزل مستندات المستخدمين تحت الضغط، واختبار حدود الذاكرة لملفات PDF كبيرة.

---

## 20. معايير القبول (Acceptance Criteria)

1. دمج `rank-bm25` و/أو `SQLite FTS5` في `backend/rag/service.py` مع إثبات تحسن دقة الاسترجاع العربي في الاختبار المعياري.
2. تثبيت `tesseract-ocr` و`tesseract-ocr-ara` في `Dockerfile` (عند بدء التنفيذ) والتحقق من استخراج نص عربي من صورة PDF.
3. تركيب وتأمين نقاط `knowledge_v101.py` المطلوبة أو إزالة المكرر منها بقرار موثق.
4. عدم تسرب أي مقطع خاص في 100% من اختبارات العزل بين المستخدمين.
5. توثيق استراتيجية استمرارية البيانات في الوضعين المحلي والسحابي المجاني.

---

## 21. الاعتماديات وعقود التكامل (Dependencies & Integration Contracts)

- تتكامل مع [YAI-CORE-PLAN-001](https://www.google.com/search?q=UNIFIED_AI_CORE_PLAN.md) عبر `KnowledgeRouter`.
- تتكامل مع [YAI-SOURCE-PLAN-001](https://www.google.com/search?q=UNIFIED_SOURCE_INTELLIGENCE_PLAN.md) في توحيد `source_id` والبيانات الوصفية للمقاطع المسترجعة.
- تعتمد على [YAI-INFRA-PLAN-001](https://www.google.com/search?q=UNIFIED_INFRASTRUCTURE_OPERATIONS_PLAN.md) في استمرارية القاعدة (SQLite المحلي أو Turso المجاني) والنسخ الاحتياطي.
- تعتمد على [YAI-SECURITY-PLAN-001](https://www.google.com/search?q=UNIFIED_SECURITY_IDENTITY_PLAN.md) في عزل الصلاحيات وفحص الملفات.

---

## 22. مسارات العمل المتوازية (Parallel Workstreams)

| المسار | المسؤولية |
|---|---|
| `K1` — المحرك الهجين (BM25/FTS5) | دمج `rank-bm25` / FTS5 في `backend/rag/` |
| `K2` — الاستيعاب وOCR العربي | تحسين استخراج PDF/DOCX وإضافة حدود OCR وتحديث Dockerfile لاحقاً |
| `K3` — حوكمة المعرفة وv10.1 | دمج وتأمين `knowledge_v101.py` وحل التعارضات وإصدارات المعرفة |
| `K4` — التدريب المستمر والدفعي | استقرار `BatchTrainingManager` و`ContinuousTrainingWorker` وتقارير التدريب |

---

## 23. مراحل التنفيذ (Implementation Phases)

- **المرحلة 1:** دمج الاسترجاع الهجين المحلي (`BM25`/`FTS5`) وتأمين مسارات `knowledge_v101.py`.
- **المرحلة 2:** تفعيل OCR العربي في Docker، وتطبيق حالات الاعتماد (`draft -> approved`)، وحل التعارضات.
- **المرحلة 3:** ربط استمرارية المعرفة السحابية المجانية (إن اعتمد المالك Turso) وإتمام اختبارات الحجم والجودة قبل `2027-10-10`.

---

## 24. ملكية الملفات والوحدات (File & Module Ownership)

- `backend/rag/*` (الاسترجاع، التقطيع، التضمين، الترتيب، المخازن).
- `backend/training/*` (التدريب الدفعي، المستمر، الإثراء، استيراد السياق الشخصي).
- `backend/api/training.py`, `backend/api/graph.py`, `backend/api/knowledge_v101.py`.
- `backend/services/knowledge_graph.py`, `knowledge_pack_registry.py`, `knowledge_quality_validator.py`, `personal_knowledge_service.py`, `project_memory_service.py`, `document_workspace.py`, `document_research.py`, `bilingual_knowledge_service.py`, `concept_mapper.py`, `terminology_service.py`.
- `app/services/seed_importer.py`, `knowledge_seed/*`.

---

## 25. المخاطر والتخفيف (Risks & Mitigations)

| الخطر | الأثر | التخفيف |
|---|---|---|
| استهلاك RAM الزائد في Render Free (512MB) أثناء OCR أو pandas | مرتفع | تقييد صفحات OCR ومعالجة الملفات صفحة بصفحة مع تحرير الذاكرة (`gc.collect`) |
| فقدان الملفات المرفوعة عند سكون Render Free | حرج | الفصل الواضح بين الوضع المحلي الدائم ووضع العرض السحابي، أو الربط بـ Turso المجاني للبيانات النصية |
| تضخم `knowledge_seed` أو تكرار بياناته | منخفض | التحقق بالبصمة (`_fingerprint`) واختبار عدم التكرار في CI |

---

## 26. خارج النطاق (Out of Scope)

- خدمات OCR سحابية مدفوعة (Google Cloud Vision / AWS Textract).
- قواعد بيانات متجهات مدفوعة أو تخزين كائنات مدفوع (S3 المدفوع).
- الزحف الشامل غير المنضبط للإنترنت.

---

## 27. تعريف الإنجاز (Definition of Done)

- نجاح جميع اختبارات الاستيعاب والتقطيع والعزل والتدريب وإعادة البناء.
- إثبات عمل الاسترجاع الهجين وOCR العربي بتكلفة `0 USD`.
- إغلاق فجوة `knowledge_v101.py` وتوثيق دورة حياة المعرفة كاملة.

---

## 28. الأسئلة المفتوحة والقرارات المطلوبة (Open Questions & Decisions Required)

1. **قرار المالك 1:** هل يُعتمد تركيب جميع المسارات الثمانية في `backend/api/knowledge_v101.py` تحت `/api/v1/knowledge/*`، أم دمج الضروري منها فقط داخل `app/api/routes.py`؟
2. **قرار المالك 2:** هل نعتمد `SQLite FTS5` المدمج (الأقل استهلاكاً للذاكرة) إلى جانب `rank-bm25`؟
3. **قرار المالك 3:** في النسخة السحابية المجانية، هل يُسمح برفع مستندات دائمة للطلاب (مما يتطلب قاعدة خارجية مجانية مثل Turso) أم تكون مستندات الجلسة السحابية مؤقتة مع إشعار واضح؟

---

## 29. فحص شرط صفر التكلفة وسير عمل مساعد Gemini (Mandatory Zero-Cost Audit)

### جدول التكلفة للمكونات
| العنصر | الحل المقترح | التكلفة | تصنيف التكلفة | حدود الاستخدام | البديل المجاني/المحلي |
|---|---|---|---|---|---|
| مخزن المعرفة والمتجهات | `SQLite` + `SqliteVectorStore` + `FTS5` | `0 USD` | مجاني بالكامل ومفتوح المصدر | حجم القرص المحلي؛ مؤقت على Render Free | Turso Free (5GB / 100 DB) للسحابة أو SQLite محلياً |
| البحث الهجين والترتيب | `rank-bm25` + `scikit-learn` + `HeuristicReranker` | `0 USD` | مجاني بالكامل ومفتوح المصدر | محلي بالكامل بدون قيود طلبات | SQLite FTS5 المدمج |
| قراءة الملفات وOCR | `pypdf`, `PyMuPDF`, `python-docx`, `Tesseract OCR` | `0 USD` | مجاني بالكامل ومفتوح المصدر | استهلاك CPU/RAM محلي (يتطلب حزمة `tesseract-ocr-ara`) | استخراج النص الرقمي بدون OCR |
| التضمين الدلالي الاختياري | `HashEmbeddingProvider` أو `sentence-transformers` محلياً | `0 USD` | مجاني بالكامل ومفتوح المصدر | النماذج الدلالية تحتاج ~500MB–1GB RAM إضافية | `HashEmbeddingProvider` + BM25 |
| التدريب المستمر | `ContinuousTrainingWorker` + `BatchTrainingManager` | `0 USD` | مجاني بالكامل ومفتوح المصدر | يتوقف عند سكون Render Free (يعمل باستمرار محلياً) | تشغيل يدوي أو مجدول محلياً (Cron) |
| مساعد التطوير (Gemini) | مراجعة مخططات التقطيع وجودة المعرفة البذرية | `0 USD` ضمن الحصة | مجاني ضمن حصة استخدام محدودة | مفتاح بيئي غير مرفوع في Git؛ خاضع لحدود RPM/RPD | مراجعة محلية عبر Ollama |

### إجابات أسئلة الاعتماد الستة الإلزامية
1. **هل يمكن بناء هذا الجزء بتكلفة صفر؟** نعم، بالكامل باستخدام SQLite وأدوات Python وTesseract مفتوحة المصدر.
2. **هل جميع الخدمات المقترحة مجانية فعلاً؟** نعم، 100% مجانية ومفتوحة المصدر محلياً، مع خيار سحابي مجاني بشروط واضحة.
3. **هل توجد حدود أو قيود للحصة المجانية؟** نعم: في Render Free الذاكرة محدودة (512MB) والقرص مؤقت يُمسح عند السكون؛ وفي Turso المجاني الحد 5GB تخزين.
4. **هل يمكن تشغيل الجزء محلياً عند انقطاع الخدمات الخارجية؟** نعم، بالكامل 100% دون الحاجة لأي اتصال بالإنترنت.
5. **هل توجد تكلفة مخفية أو اعتماد على خدمة مدفوعة؟** لا، ولا يُشترط أي اشتراك أو بطاقة دفع.
6. **هل يستطيع المالك تشغيل النظام دون دفع أي مبلغ؟** نعم، محلياً بلا حدود زمنية، وسحابياً ضمن قيود الطبقة المجانية المعلنة.

---

## Status reconciliation — 2026-12-26

For the current cross-plan implementation state, verified code evidence, CI boundaries, and remaining release gates, see [IMPLEMENTATION_STATUS_2026-12-26.md](IMPLEMENTATION_STATUS_2026-12-26.md). This status addendum supersedes older baseline/status statements in this document where they conflict; it does not mark the plan complete or certify production readiness.
