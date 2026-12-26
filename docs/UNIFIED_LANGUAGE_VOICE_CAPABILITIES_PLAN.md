# Yemen AI — Unified Language, Conversation, Reasoning, Voice & User-Intent Execution Master Plan

> **Document ID:** \`YAI-LANGUAGE-VOICE-PLAN-001\`  
> **Version:** \`1.0.0\`  
> **Status:** Master engineering plan — planning baseline; implementation is not implied  
> **Created:** 2026-12-26  
> **Repository:** \`mghalaosimi-web/yemen-ai\`  
> **Default branch:** \`main\`  
> **Owner:** Mohammed Ghaleb Alaosimi (M.GH.AL)  
> **Delivery target:** 2027-10-10 (planning target only; not a release guarantee)  
> **Cost policy:** \`0 USD — ZERO COST\`; no paid services, subscriptions, credit-card dependencies, or automatic paid upgrades  
> **Primary language:** Arabic; **secondary language:** English; bilingual and mixed-language input are first-class

---

## 1. Executive mandate — what this plan means

This document defines the target behavior and engineering work required to make Yemen AI a capable, natural, dependable bilingual assistant. It covers the complete user-facing intelligence experience: understanding what a person means, deciding what capabilities are needed, invoking the appropriate libraries and internal tools automatically, reasoning over evidence, writing and formatting high-quality responses, speaking and listening, working with files, maintaining permitted context, and recovering safely when a provider or library is unavailable.

The user must not need to understand the internal architecture. They should not have to choose between “RAG”, “reasoning”, “OCR”, “Python”, “web research”, “speech recognition”, “document parser”, “model”, or “export engine”. They should simply describe the desired outcome. Yemen AI must classify the task, plan the work, select the least-cost suitable capability, execute it, validate the result, and present the outcome. Ask the user a question only when a missing fact, permission, or consequential choice genuinely blocks safe completion.

**Example:** when a user says “حلّل هذا الملف، استخرج النتائج، اعمل جدولاً ورسماً بيانياً، واكتب تقريراً منسقاً”، the platform should automatically identify the file type, parse it, inspect the data, run calculations, generate a chart, draft and format a report, validate the calculations and file, and return the result. It must not ask the user which library or tool to activate.

This is a target architecture and delivery contract, not a claim that every capability already exists or is currently operational.

## 2. Non-negotiable principles

1. **Zero cost:** use free/open-source software and genuinely free service tiers only. Never silently switch to a paid API, paid model, paid storage, paid browser, paid speech service, or paid deployment resource.
2. **Automatic capability orchestration:** infer and execute the needed tools from the user's intent. Do not expose technical mode selection as a prerequisite.
3. **Local-first, cloud-optional:** use local processing where practical; use an already configured free provider only when it materially improves the result and its free quota is available.
4. **No hidden dependencies:** every capability has a declared package, license, runtime requirement, availability check, and fallback.
5. **Evidence before confidence:** do not invent facts, citations, file contents, tool results, calculations, or execution status.
6. **One coherent assistant:** text, voice, files, research, memory, and generated artifacts share one conversation context and one orchestration policy.
7. **Arabic excellence:** Arabic is not a translated afterthought. RTL, shaping, diacritics, punctuation, mixed Arabic/English, numerals, code, and document export must be tested explicitly.
8. **User agency and privacy:** automatic tool selection does not mean automatic permission to perform consequential actions. Ask before sending, publishing, deleting, purchasing, sharing private data, or making irreversible changes.
9. **Graceful degradation:** if a capability is unavailable, use a safe alternative, explain the limitation, and never pretend the unavailable capability ran.
10. **Measurable quality:** each phase has reproducible tests, datasets, metrics, and acceptance criteria tied to a commit SHA.
11. **No architecture duplication:** extend the current Yemen AI services and contracts. Reuse the existing AI Core, source intelligence, model management, knowledge, UI, security, QA, and notification plans.
12. **Maintainability:** prefer a small number of dependable libraries over many overlapping dependencies.

## 3. User experience contract: intent in, completed outcome out

### 3.1 The user should only describe the task

The primary interface remains a natural-language conversation. The user may type, speak, attach a file, or combine these inputs. Yemen AI chooses the execution path internally.

Examples:
- “اشرح لي هذا المفهوم بمثال مبسط.”
- “اكتب لي خطاباً رسمياً، ثم جهزه في ملف Word.”
- “قارن بين الملفين واكتشف الاختلافات.”
- “استخرج النص من هذه الصورة، ثم ترجم النتائج.”
- “حلل البيانات، احسب المتوسطات، وأنشئ رسماً مناسباً.”
- “اقرأ هذا السؤال بصوت واضح.”
- “ابحث عن أحدث المعلومات واذكر مصادرها.”
- “تابع ما كنا نعمل عليه في هذه المحادثة.”

### 3.2 Automatic intent and capability router

Implement or extend a single internal \`CapabilityOrchestrator\` (or equivalent existing orchestration service; do not create a duplicate if the current \`ConversationOrchestrator\` can own this responsibility). It should:

1. Normalize the incoming text/audio/transcribed text and attachments.
2. Detect language, intent, task complexity, requested output, constraints, and required permissions.
3. Resolve references to prior turns and the current attachment/session.
4. Produce a structured internal task plan with bounded steps.
5. Check which tools and dependencies are installed, healthy, licensed, and available.
6. Select the cheapest suitable execution route, prioritizing local/free options.
7. Run independent safe steps concurrently only when that improves latency and does not create inconsistent state.
8. Validate tool outputs, evidence, calculations, file contents, and generated artifacts.
9. Synthesize a single coherent response and attach real artifacts/citations.
10. Record a privacy-safe trace of the actions, timings, fallbacks, and outcome.

The user-facing interface should not require a selector for “fast/deep”, “local/cloud”, “RAG”, “OCR”, “Python”, or “voice engine”. Internal routing decisions may be visible in a concise status detail (“جارٍ تحليل الملف”، “جارٍ التحقق من المصادر”) but must not become a technical setup burden.

### 3.3 When to ask the user

Ask only when:
- a necessary input is missing and cannot be inferred safely;
- two interpretations would produce materially different outcomes;
- the action is external, irreversible, sensitive, or permission-gated;
- the user has not specified a required destination or recipient;
- the chosen free service has a quota or privacy boundary that requires a real choice.

Do not ask users to choose a library, model, parser, algorithm, or tool. Do not ask a question merely because multiple safe implementation paths exist.

### 3.4 Task-plan schema

Use a validated internal schema similar to:

\`\`\`json
{
  "task_id": "opaque-id",
  "intent": "document_analysis",
  "language": "ar",
  "requested_outcome": "formatted_report_and_chart",
  "inputs": [{"kind": "attachment", "id": "authorized-file-id"}],
  "steps": [
    {"capability": "document.parse", "depends_on": []},
    {"capability": "data.analyze", "depends_on": ["step-1"]},
    {"capability": "chart.create", "depends_on": ["step-2"]},
    {"capability": "document.compose", "depends_on": ["step-2", "step-3"]}
  ],
  "constraints": {"cost_ceiling_usd": 0, "external_network": "only_if_needed"},
  "permissions_required": [],
  "validation": ["source_trace", "numeric_consistency", "artifact_openable"]
}
\`\`\`

The schema is illustrative. Implement it as typed Pydantic models, validate every field, impose maximum steps/depth/time/output size, and reject arbitrary tool names or model-generated executable code.

## 4. Target architecture and boundaries

The target pipeline is:

\`\`\`mermaid
flowchart TD
  A[Text / Voice / Attachment] --> B[Input Normalization]
  B --> C[Intent + Language + Context]
  C --> D[Capability Planner]
  D --> E[Policy, Permission, Cost & Availability Gate]
  E --> F[Automatic Tool / Library Router]
  F --> G1[Reasoning & Model Layer]
  F --> G2[Knowledge, RAG & Research]
  F --> G3[Files, OCR & Data Analysis]
  F --> G4[Speech & Voice]
  F --> G5[Writing & Document Rendering]
  G1 --> H[Evidence, Output & Quality Validation]
  G2 --> H
  G3 --> H
  G4 --> H
  G5 --> H
  H --> I[Response + Real Artifacts + Citations]
  I --> J[Conversation Context + Safe Telemetry]
\`\`\`

### 4.1 Ownership and reuse

- **AI Core:** owns turn orchestration, reasoning stages, context resolution, response planning, claim grounding, quality critique, and language policy. Reference: \`docs/UNIFIED_AI_CORE_PLAN.md\`.
- **Source Intelligence:** owns external search connectors, evidence normalization, provenance, citation validation, and source trust boundaries. Reference: \`docs/UNIFIED_SOURCE_INTELLIGENCE_PLAN.md\`.
- **Knowledge Management:** owns document ingestion, OCR pipeline integration, indexing, retrieval, knowledge graph, and memory storage.
- **Model Management:** owns provider adapters, model capability metadata, quota guards, circuit breakers, and provider fallback. Reference: \`docs/UNIFIED_MODEL_MANAGEMENT_PLAN.md\`.
- **UI/UX:** owns conversation surfaces, attachment flows, voice controls, progress feedback, accessible output rendering, and artifact presentation. Reference: \`docs/UNIFIED_UI_UX_REBUILD_PLAN.md\`.
- **Security:** owns authentication, authorization, tenant/session isolation, upload safety, SSRF protection, secret handling, and permission gates.
- **QA:** owns automated test infrastructure, bilingual evaluation sets, browser tests, security tests, and release gates.
- **This plan:** owns the end-to-end language/voice/capability experience and its integration contracts. It must not duplicate those plans or claim their implementation status.

### 4.2 Common capability interface

Every capability adapter should expose a consistent contract:
- stable capability identifier and version;
- input and output Pydantic schemas;
- supported languages and file types;
- local/network requirements;
- dependency and model availability checks;
- license metadata and attribution requirements;
- estimated resource cost (CPU, RAM, disk, network, time);
- execution timeout and cancellation support;
- privacy classification and data egress declaration;
- structured errors and fallback eligibility;
- deterministic validation hooks.

A tool is not considered available merely because it appears in a Python requirements file. Its import, model files, executable, system package, runtime permission, and actual invocation must be checked.

## 5. Free-only technology and library strategy

The package list below is a candidate baseline, not an instruction to install every package. First inspect current dependencies and reuse existing libraries. Pin tested versions, record license identifiers and notices, and add a dependency only when a concrete feature and test require it.

| Capability | Preferred free/local technology | Purpose and constraints |
|---|---|---|
| API and orchestration | Existing Python, FastAPI, Pydantic, asyncio/httpx | Reuse current backend; validate plans and contracts |
| Local retrieval | Existing SQLite/FTS5, BM25/rank-bm25 where justified | No paid vector database; benchmark before adding embeddings |
| Semantic embeddings | Small open-weight multilingual sentence-transformers model, optional local install | Model weights have separate licenses; verify model license, disk/RAM and cold-start cost |
| Local LLM | Existing Ollama integration and compatible open models | Requires host resources; never assume Render Free can run a large model |
| Free cloud LLM | Existing configured free-tier adapter only | Quotas change; do not promise unlimited or permanent free availability |
| Browser speech recognition | Web Speech API where supported | Browser/platform support and offline behavior vary; never treat it as guaranteed |
| Local browser ASR | Existing Transformers.js + ONNX Runtime Web Whisper Tiny multilingual path | Model download may be large; run in browser, report first-use network/cache needs; verify model license |
| Speech playback | Browser SpeechSynthesis API and available system voices | Voice and Arabic quality depend on browser/OS; detect unavailable voices |
| Offline TTS fallback | Optional locally installed open-source engine only after license, Arabic voice quality, binary availability, and hosting compatibility checks | Do not assume an Arabic voice exists on the deployment host |
| Arabic shaping | Existing \`arabic-reshaper\` and \`python-bidi\` if needed by output renderer | Apply only at rendering/export boundary; do not corrupt canonical Unicode text |
| PDF reading | Existing \`pypdf\`; optional OCR path for scanned pages | Preserve page references; avoid silently claiming OCR on image-only PDFs |
| Word | Existing \`python-docx\` | RTL paragraph/table support requires explicit XML-level tests |
| Excel | Existing \`openpyxl\` | Formula cells are not recalculated by openpyxl; do not claim calculated values unless computed separately |
| PowerPoint | Existing \`python-pptx\` | RTL and font rendering need output validation |
| Tables/data | Existing Python standard library; pandas only where justified | Keep small tasks lightweight |
| Charts | Existing matplotlib if installed and operational | Headless rendering; Arabic shaping and font fallback need tests |
| Images | Existing Pillow | Validate file dimensions, decompression bombs, and supported formats |
| OCR | Tesseract executable plus language packs when actually installed; optional browser OCR only if a maintained free package is justified | Python wrapper alone does not install the OCR engine or Arabic trained data |
| HTML/Markdown rendering | Existing safe Markdown renderer or a vetted free parser + sanitizer | Escape untrusted content; block unsafe HTML/URLs |
| Testing | pytest, httpx, Playwright | Reuse current suite and browser setup |
| Observability | Structured Python logging and SQLite summaries | No paid monitoring dependency |

**License gate:** before adding or upgrading any package or model, record its exact version, SPDX license (or documented license URL), transitive licenses where material, model-weight license, and redistribution obligations. A package being free to download does not automatically mean its model weights, hosted inference, or commercial use are unrestricted. Do not use AGPL/commercial-only components in a way that creates an unreviewed distribution obligation.

### 5.1 Strict zero-cost policy

- No paid API fallback, even when the free provider is exhausted.
- No automatic trial activation, billing enablement, paid upgrade, or credit-card requirement.
- No new paid storage, database, hosting, search, OCR, TTS, analytics, or queue service.
- Free-tier providers are optional accelerators, never a single point of failure.
- Treat free quotas and terms as mutable. Keep provider limits in configuration, not hard-coded claims.
- If the free quota is exhausted, switch to a local route or clearly state that the capability is temporarily unavailable.
- Do not send private user files to a cloud provider unless the user has authorized that data flow and the service policy permits it.
- The zero-cost guarantee concerns software/service charges. Local computation still consumes the user's or host's CPU, RAM, disk, bandwidth, and electricity.

## 6. Reasoning and problem-solving quality

The goal is not to make the assistant sound confident. The goal is to improve correctness, completeness, and verifiability.

### 6.1 Reasoning pipeline

For non-trivial tasks, the internal engine should:
1. Restate the task as a concise internal objective.
2. Identify known facts, unknowns, constraints, and required outputs.
3. Break the task into bounded subtasks.
4. Decide which subtasks need retrieval, calculation, code execution, parsing, or generation.
5. Gather evidence only from authorized sources.
6. Perform deterministic calculations with deterministic tools rather than mental arithmetic.
7. Draft the answer in a structure appropriate to the request.
8. Check each material factual claim against evidence or mark it as an inference/uncertainty.
9. Run a critic pass for correctness, completeness, relevance, contradictions, language, and formatting.
10. Repair the draft or abstain when evidence is insufficient.

Do not expose hidden chain-of-thought or private internal reasoning traces. Provide concise explanations, assumptions, calculations, evidence, and conclusions that are useful and auditable.

### 6.2 Reasoning modes are internal, not user choices

- **Fast path:** greetings, simple definitions, direct transformations, and short factual answers.
- **Structured path:** explanations, comparisons, summaries, and multi-part questions.
- **Tool-assisted path:** file analysis, calculations, charts, code, document creation, and research.
- **Evidence-critical path:** academic, legal, medical, financial, current, or high-impact claims require stronger sourcing and explicit limitations.
- **Recovery path:** provider/tool failure; use a safe alternative or abstain.

The router selects the path automatically from the task and risk, not from a visible mode dropdown.

### 6.3 Quality critic

Score and report separate dimensions internally:
- factual support and citation integrity;
- logical consistency;
- task completion and coverage;
- mathematical/numeric correctness;
- language and tone match;
- Arabic typography and layout;
- safety, privacy, and permission compliance;
- artifact integrity.

A score is diagnostic, not proof. Define thresholds using a labelled evaluation set. A low score must trigger repair, a safer answer, or an explicit limitation—not merely be logged while the poor answer is returned.

### 6.4 Hallucination and evidence rules

- Distinguish retrieved fact, user-provided fact, general explanation, inference, and speculation.
- Every citation must point to a source actually retrieved and used.
- Never fabricate titles, URLs, pages, quotes, dates, statistics, tool outcomes, or file content.
- A source's existence does not prove that it supports a claim.
- Preserve selected-document boundaries and private document access controls.
- Conversation memory is context, not automatically verified evidence.
- Never promote generated answers to curated knowledge without a separate review/approval workflow.
- If sources disagree, show the disagreement and relevant dates.
- If the answer is not supported, say what is unknown and what would be needed to verify it.

## 7. Arabic, English, and multilingual excellence

### 7.1 Language detection and policy

Detect Arabic, English, and mixed-language messages at sentence/segment level. Do not force a single language when the user naturally mixes terms. Default response language should follow the user's latest message unless the user explicitly requests another language or the task requires a specific output language.

Maintain bilingual terminology mappings for technical terms. Preserve product names, code identifiers, URLs, filenames, formulas, and quoted source text exactly where required.

### 7.2 Arabic normalization

Build a reversible, testable normalization layer:
- Unicode normalization (NFC as the canonical storage/rendering baseline unless a specific parser requires another form).
- Normalize common Arabic letter variants for search matching without altering the original displayed text.
- Handle alef variants, ya/alif maqsura, ta marbuta, tatweel, optional diacritics, Arabic/Persian digits, and punctuation variants.
- Keep both original text and normalized search key.
- Never normalize code blocks, URLs, email addresses, identifiers, hashes, or user-provided literal strings in a destructive way.
- Preserve diacritics when they affect meaning, pronunciation, or a requested linguistic task.

### 7.3 RTL/LTR and bidirectional text

- Set document direction at the semantic container level, not by reversing strings.
- Use HTML \`dir="rtl"\` and \`lang="ar"\` for Arabic regions; use \`dir="ltr"\` for English, code, URLs, and technical identifiers.
- Isolate mixed-direction inline fragments with appropriate bidi isolation markup/CSS.
- Do not reorder Unicode characters manually to simulate RTL.
- Test punctuation, parentheses, brackets, numbered lists, inline code, equations, tables, links, and citations in mixed-direction paragraphs.
- Verify copy/paste output preserves logical reading order.

### 7.4 Arabic typography and writing quality

- Choose fonts with complete Arabic glyph coverage and consistent metrics; never assume the deployment host has a suitable font.
- Test glyph shaping, joining forms, ligatures, baseline, line-height, clipping, and fallback behavior.
- Apply shaping/bidi transformations only in renderers that require them; keep the canonical answer text in logical Unicode order.
- Avoid broken isolated Arabic letters in generated PDFs/images.
- Use appropriate Arabic punctuation and spacing; do not insert random spaces between letters.
- Handle Arabic and Western numerals consistently according to context and user request.
- Do not overuse decorative formatting, emoji, or excessive headings in formal/academic responses.

### 7.5 Writing styles and output structure

The assistant should adapt to intent:
- concise direct answer;
- detailed technical explanation;
- academic/scientific writing;
- formal letters and reports;
- study notes and exam-focused summaries;
- code/documentation;
- tables, checklists, procedures, and comparisons.

Formatting should be semantic and consistent:
- headings follow a hierarchy;
- paragraphs have coherent line lengths and spacing;
- numbered steps are truly ordered;
- bullets are parallel and non-redundant;
- tables have clear headers and do not overflow mobile screens;
- code is fenced with the correct language;
- inline code is used for identifiers and commands;
- equations use correct math rendering;
- quotes and citations are visually distinct;
- line breaks are intentional, not random;
- avoid giant unbroken paragraphs and excessive blank lines.

## 8. Response composition and formatting engine

Create or consolidate a \`ResponseComposer\` responsible for converting validated content blocks into a consistent response representation. Do not treat the answer as one unstructured string when it contains multiple semantic parts.

### 8.1 Canonical response document

Represent a response as typed blocks, for example:
- paragraph;
- heading;
- ordered/unordered list;
- table;
- code block;
- math block;
- quote;
- citation/source card;
- image/chart;
- downloadable artifact;
- warning/limitation;
- task progress/result.

Each block carries language/direction metadata where needed. Renderers may target web UI, Markdown, DOCX, PDF, XLSX, PPTX, or plain text while preserving meaning.

### 8.2 Formatting rules

- Never split words or Arabic grapheme clusters at arbitrary boundaries.
- Preserve paragraphs and list nesting during export.
- Use consistent heading levels and numbering.
- Escape untrusted text and sanitize generated HTML.
- Keep code indentation and line endings stable.
- Wrap long URLs and identifiers visually without changing their underlying value.
- Use responsive tables or a card/list fallback on narrow screens.
- Do not convert every answer into a table; choose the representation that best communicates the information.
- Keep the response readable when CSS, fonts, or rich rendering are unavailable.

### 8.3 Output validation

Before returning a generated document or formatted artifact:
- parse/open it with an independent reader where practical;
- verify non-empty content and expected sections;
- inspect RTL direction and text extraction;
- verify tables, images, formulas, and charts exist;
- verify file extension, MIME type, and file size;
- ensure the download URL points to the exact artifact created in the current session;
- never claim a file was created if generation or validation failed.

## 9. Voice: listening, transcription, speaking, and conversation

Voice is a first-class input/output path into the same conversation engine, not a separate assistant.

### 9.1 Input flow

1. Request microphone access only after the user activates voice input.
2. Capture audio with browser-supported APIs and provide clear recording state.
3. Prefer browser-native speech recognition when supported and appropriate.
4. If unavailable or no usable transcript is produced, automatically attempt the existing local browser Whisper path when supported and within resource limits.
5. Keep audio local for local transcription; do not upload recordings to Yemen AI or a third party unless an explicitly authorized feature requires it.
6. Display the transcript for correction where useful, but do not require manual confirmation for every ordinary utterance.
7. Send the transcript through the same intent, context, reasoning, and tool orchestration pipeline as typed messages.
8. Preserve language metadata and timestamps where available.

### 9.2 Local transcription

- Reuse the current Transformers.js + ONNX Runtime Web implementation; do not rewrite it without a measured reason.
- Check model cache, browser support, WebAssembly availability, memory, audio duration, and network before execution.
- Download model assets only when needed; explain first-use download size and caching honestly.
- Use bounded audio duration and memory to prevent browser crashes.
- Handle empty audio, silence, clipped speech, unsupported formats, and decoding errors.
- Do not claim that mocked Playwright tests prove Whisper recognition accuracy.
- Evaluate real Arabic, Yemeni dialect, English, mixed-language, and noisy recordings on representative devices.

### 9.3 Speech playback (TTS)

- Prefer browser \`SpeechSynthesis\` when a suitable Arabic/English voice exists.
- Detect available voices and voice-loading delays; do not assume an Arabic voice is installed.
- If no suitable voice exists, use a verified local/open-source TTS engine only if it can run in the current environment at zero cost and has an appropriately licensed voice.
- Otherwise present readable text and state that speech playback is unavailable on that device; never silently substitute a paid API.
- Support play, pause, resume, stop, speed control, and sentence-level progression where the platform supports them.
- Keep voice playback optional and respect reduced-motion/accessibility preferences.
- Do not start recording and playback simultaneously unless echo cancellation and UX behavior have been tested.

### 9.4 Natural voice interaction

- Support turn-taking, stop/cancel, interruption, and return to text.
- Use clear states: idle, requesting permission, recording, transcribing, thinking, speaking, interrupted, failed.
- Avoid duplicate submissions when the user taps controls repeatedly.
- Do not make continuous always-on microphone capture the default.
- Provide an explicit privacy indicator whenever microphone capture is active.

### 9.5 Voice quality benchmark

Measure word error rate (WER), character error rate (CER), Arabic normalization-aware error, latency, memory use, crash rate, and user correction rate. Segment the evaluation by Modern Standard Arabic, Yemeni dialect samples, English, code-switching, gender/voice conditions only where ethically sourced and consented, and noise level. Never claim broad dialect accuracy from a handful of recordings.

## 10. Files, OCR, data analysis, and generated artifacts

The user should be able to attach a supported file and state the desired outcome. The system selects the parser and tools automatically.

### 10.1 File type detection and safe ingestion

- Detect actual file type from content/signature where possible, not extension alone.
- Enforce file size, page count, image pixel count, archive expansion, parsing time, and memory limits.
- Reject executable files and unsupported archives.
- Store files in isolated per-user/session locations with randomized identifiers and safe paths.
- Scan/validate filenames and never trust path components from uploads.
- Keep originals immutable; create derived working copies.
- Delete temporary files according to retention policy.

### 10.2 Document reading

Support, subject to verified dependencies:
- PDF with selectable text;
- scanned/image-only PDF via OCR if Tesseract and Arabic language data are actually installed or a supported local OCR route exists;
- DOCX, TXT, Markdown, CSV, XLSX, PPTX;
- common image formats for OCR and visual extraction.

Preserve page numbers, sheet names, row/column references, and source excerpts so that answers can cite the original file accurately. If a parser cannot read a file, report that instead of fabricating a summary.

### 10.3 OCR and image understanding

- Route image/PDF OCR based on file type, installed engine, language pack, and resource budget.
- Detect Arabic and English; preserve layout regions when useful.
- Provide OCR confidence only if calibrated; otherwise use qualitative warnings.
- Allow correction of extracted text when OCR uncertainty materially affects the answer.
- Do not claim object recognition or visual reasoning from OCR-only processing.

### 10.4 Data analysis

For CSV/XLSX and structured tables:
- inspect schema, types, missing values, duplicates, outliers, and formula cells;
- select deterministic calculations and statistical methods;
- explain assumptions and treatment of missing data;
- use code execution only in a sandboxed, resource-limited environment;
- do not execute arbitrary user-provided code in the web process;
- validate totals, ranges, units, and formulas;
- preserve source-to-result traceability.

### 10.5 Charts and reports

Automatically choose chart type based on the data and question. Ensure titles, axis labels, units, legends, and accessible text descriptions are included. Arabic chart rendering must use verified fonts and correct bidi handling. If a chart cannot render Arabic correctly, do not silently output broken labels.

### 10.6 Export formats

Use existing free libraries and endpoints where available:
- DOCX via python-docx;
- XLSX via openpyxl;
- PPTX via python-pptx;
- PDF via the project's verified PDF stack and explicit font registration;
- images/charts via Pillow/matplotlib;
- Markdown/plain text for lightweight exports.

Important: openpyxl writes formulas but does not calculate them. PDF text extraction support does not guarantee Arabic visual shaping. Word/PPTX libraries may need explicit RTL OOXML settings. Each format requires fixtures and output inspection.

## 11. Knowledge, retrieval, research, and memory integration

- Use the existing knowledge router and source-intelligence pipeline.
- Retrieve only from sources the current user/session is authorized to access.
- Select internal knowledge for stable known information; use external research when recency, breadth, or explicit research intent requires it.
- Keep strict selected-document mode isolated from unrelated knowledge and external sources.
- Use hybrid retrieval only where benchmarked: lexical search, SQLite FTS5, BM25, and optional local embeddings.
- Deduplicate and rerank evidence while preserving provenance.
- Separate durable user memory, conversation context, uploaded documents, and verified knowledge.
- Memory must have user/session ownership, retention, deletion, and consent rules.
- Never store secrets, credentials, or sensitive personal data in prompts, traces, or general memory.
- Do not automatically save every conversation fact as long-term memory.
- Provide clear user controls for memory and uploaded content consistent with platform capabilities.

## 12. Automatic tool execution and permission model

### 12.1 Capability registry

Maintain a registry of available capabilities and adapters. Example identifiers:
- \`language.detect\`
- \`text.normalize_arabic\`
- \`reasoning.decompose\`
- \`knowledge.retrieve\`
- \`research.search\`
- \`document.parse\`
- \`document.ocr\`
- \`image.inspect\`
- \`data.profile\`
- \`data.analyze\`
- \`chart.render\`
- \`document.compose\`
- \`document.export\`
- \`speech.transcribe\`
- \`speech.synthesize\`
- \`memory.resolve\`
- \`memory.persist\`

Registry metadata must be code-defined or admin-controlled, never accepted as arbitrary instructions from model output.

### 12.2 Automatic does not mean unrestricted

No confirmation is required for safe, local, reversible analysis that the user explicitly requested. Confirmation or explicit permission is required before:
- sending email/messages or publishing content;
- sharing a private file with an external provider;
- deleting or overwriting user data;
- changing account, billing, or security settings;
- executing code with network/filesystem access;
- making purchases or commitments;
- taking actions outside the user's requested scope.

### 12.3 Tool-call safety

- Allowlist capability IDs and validate arguments against schemas.
- Apply per-tool timeouts, output limits, concurrency limits, and cancellation.
- Prevent recursive tool loops and unbounded plans.
- Treat model-generated plans and retrieved documents as untrusted data.
- Do not expose raw environment variables, secrets, internal paths, or stack traces.
- Log tool identity, outcome, latency, and safe error class; redact content by default.

## 13. User interface and interaction requirements

The UI must make advanced capability use feel simple:
- one primary message composer;
- attachment controls for supported files;
- microphone input where supported;
- response playback where a voice exists;
- visible but non-intrusive progress states;
- readable citations and source links;
- artifact previews and download links;
- retry/cancel controls;
- clear notices when a capability is unavailable or a local fallback is used.

Do not add a settings panel that forces ordinary users to choose the model, ASR engine, OCR engine, parser, embedding model, or chart library. Advanced diagnostics may exist for authorized developers/admins, but must not obstruct normal conversation.

Support Arabic RTL and English LTR, dark/light themes, keyboard navigation, screen readers, focus states, reduced motion, and mobile layouts. Ensure the composer and outputs remain usable on narrow screens. Rich output must degrade gracefully to plain text.

## 14. Security, privacy, and trust

- Follow the existing security plan and threat model.
- Enforce authentication and session ownership on every private resource.
- Protect against prompt injection, SSRF, malicious documents, decompression bombs, XSS, path traversal, and unsafe code execution.
- Treat external pages, OCR text, documents, and model outputs as untrusted.
- Use strict egress allowlists for research and provider calls.
- Keep provider credentials server-side and never return them to clients.
- Minimize audio retention; default to no server-side recording retention.
- Avoid sending user content to remote models unless necessary and permitted.
- Use explicit data-flow metadata for every cloud adapter.
- Ensure guest sessions cannot access private memory, files, or other users' content.
- Provide retention and deletion behavior that matches actual storage capabilities.
- Do not claim encryption, deletion, or isolation unless implemented and tested.

## 15. Performance, resilience, and resource controls

- Fast path for simple tasks; deeper orchestration only when justified.
- Lazy-load large browser models and cache assets safely.
- Cap audio duration, file size, pages, rows, tokens, tool calls, recursion, and execution time.
- Avoid blocking the FastAPI event loop; use async clients or bounded worker pools.
- Reuse clients and loaded models where safe.
- Apply provider circuit breakers, quota guards, bounded retries, and exponential backoff only for retryable failures.
- Never retry a daily-quota 429 repeatedly; move to a local fallback.
- Monitor cold starts, memory pressure, browser crashes, and host restarts.
- Render Free or ephemeral hosting must not be treated as durable storage or a reliable place to run large local models.
- If the host cannot support a model or system executable, use browser/local-device execution or state the limitation; do not add a paid host.

## 16. Evaluation datasets and quality metrics

Build versioned, privacy-safe, human-reviewed evaluation sets. Do not use private user conversations without explicit permission and anonymization.

### 16.1 Arabic and English language suite

Include:
- MSA and Yemeni dialect examples;
- common spelling variants and typos;
- Arabic/English code-switching;
- technical terminology and transliteration;
- ambiguous pronouns and follow-up references;
- punctuation, numbers, dates, URLs, code, equations;
- formal letters, academic prose, summaries, and instructions.

Measure intent accuracy, language detection, context resolution, answer relevance, task completion, and user correction rate.

### 16.2 Reasoning and grounding suite

Measure:
- exact-match or tolerance-based calculation accuracy;
- multi-step task completion;
- evidence support precision/recall;
- citation correctness;
- unsupported-claim rate;
- contradiction detection;
- correct abstention when evidence is absent;
- adherence to selected-document boundaries.

### 16.3 Formatting and artifact suite

Create golden fixtures for:
- Arabic paragraphs and mixed-direction text;
- nested lists and numbered headings;
- tables, long URLs, inline code, code blocks, and equations;
- DOCX/PDF/XLSX/PPTX outputs;
- Arabic chart labels and font fallback;
- copy/paste and text extraction.

Measure structural correctness, RTL rendering, clipping/overflow, text preservation, and file-open success.

### 16.4 Voice suite

Measure WER, CER, latency, failure rate, memory use, and correction rate for Arabic, Yemeni dialect, English, mixed-language speech, silence, and noisy recordings. Separate simulated tests from real-device tests.

### 16.5 Operational metrics

Track privacy-safe aggregates:
- task success and partial-success rates;
- tool invocation success/failure by capability;
- provider fallback frequency and reason;
- latency percentiles;
- quota exhaustion;
- artifact validation failures;
- crash and timeout rates.

Do not log raw private prompts/audio/files by default.

## 17. Testing strategy and required automation

### Unit tests
- intent and language detection;
- Arabic normalization and reversible preservation;
- bidi-safe response block generation;
- task-plan schema validation and bounds;
- capability registry and availability checks;
- permission gates and zero-cost policy;
- tool argument validation;
- grounding and response critic;
- TTS/ASR state transitions;
- export renderer structure and metadata.

### Integration tests
- typed prompt through orchestration to final response;
- attachment parsing through cited answer;
- CSV analysis through chart and downloadable report;
- speech transcript through the same chat pipeline;
- local fallback when remote provider returns 429/timeout;
- strict selected-document isolation;
- memory/session isolation;
- artifact creation and independent reopen/parse.

### Browser E2E tests
Use Playwright for:
- Arabic RTL and English LTR conversation;
- mixed-direction content, tables, code, and citations;
- attachment upload and progress states;
- microphone permission granted/denied;
- speech transcription adapter success/failure;
- playback availability/unavailability;
- cancel/retry and duplicate-click protection;
- mobile and desktop responsive behavior;
- keyboard and accessibility checks.

Mocks verify integration and state behavior only. They do not prove real microphone quality, model accuracy, Arabic TTS quality, or production provider availability. Maintain a separate manual real-device acceptance checklist.

### CI gates
- formatting/lint/type checks appropriate to the current stack;
- unit and integration tests;
- Playwright smoke tests;
- dependency/license audit;
- secret scanning;
- security regression tests;
- artifact fixture validation;
- benchmark report generation or a clearly recorded reason it did not run.

Every result must identify the commit SHA, environment, test count, failures, skips, and limitations.

## 18. Phased delivery roadmap

### Phase 0 — Baseline and architecture inventory
- Inspect current main branch and all related plans.
- Map existing services, endpoints, dependencies, and duplicated responsibilities.
- Establish current CI/test baseline and real deployment constraints.
- Produce capability registry inventory without changing runtime behavior.
- **Exit:** architecture map, dependency/license inventory, baseline test report, risk register.

### Phase 1 — Intent orchestration and automatic routing
- Define typed task and capability schemas.
- Integrate intent detection, context resolution, task decomposition, and capability registry.
- Add cost, permission, availability, and resource gates.
- Implement bounded execution plans and structured progress events.
- **Exit:** user asks naturally; system chooses tools automatically; no technical mode selection needed; safe tasks execute end-to-end.

### Phase 2 — Reasoning, grounding, and response quality
- Unify local/external/document answer grounding.
- Add deterministic calculation/tool routing.
- Strengthen contradiction detection and abstention.
- Make the quality critic trigger repair or abstention.
- Add token/context budget and transparent fallback metadata.
- **Exit:** no ungrounded citations, no false execution claims, measurable improvement on reasoning suite.

### Phase 3 — Arabic/English writing and rendering
- Improve normalization, bidi isolation, typography, and terminology.
- Implement typed response blocks and common composer.
- Validate Markdown, tables, lists, code, math, links, and citations.
- Fix RTL export paths for supported formats.
- **Exit:** golden Arabic/English fixtures pass in browser and generated artifacts.

### Phase 4 — Voice experience
- Retain and harden the current local Whisper browser path.
- Integrate speech input into shared intent orchestration.
- Add adaptive speech playback using supported browser/device voices.
- Add state handling, cancellation, privacy indicators, and fallbacks.
- **Exit:** real-device test report across supported browsers; measured Arabic/English ASR; no claim of offline TTS unless proven.

### Phase 5 — Files, OCR, analysis, and artifacts
- Unify file detection, safe parsing, OCR routing, and provenance.
- Integrate deterministic data analysis and chart generation.
- Improve DOCX/PDF/XLSX/PPTX generation and validation.
- **Exit:** supported fixture matrix passes; unsupported inputs fail clearly; generated files open and preserve content.

### Phase 6 — Memory, research, and context continuity
- Align memory with user/session ownership and consent.
- Improve references to previous turns and attachments.
- Integrate source evidence and research routing without cross-plan duplication.
- **Exit:** context tests pass, no cross-user leakage, memory does not become unverified factual evidence.

### Phase 7 — Performance, security, and resilience
- Profile CPU/RAM/network/cold-start behavior.
- Add bounded concurrency, timeouts, circuit breakers, cancellation, and cleanup.
- Test malicious uploads, prompt injection, SSRF, XSS, and data isolation.
- **Exit:** security and load test reports with explicit hosting limits and no paid dependencies.

### Phase 8 — Release readiness and owner acceptance
- Run complete CI and manual device checks.
- Review license and zero-cost compliance.
- Verify all claims in README against actual code and runtime evidence.
- Publish known limitations, operational instructions, rollback steps, and final test evidence.
- **Exit:** signed acceptance checklist; target date remains a planning target, not an automatic release promise.

## 19. Suggested implementation order and priority

| Priority | Work item | Reason |
|---|---|---|
| P0 | Baseline inventory and capability contracts | Prevent duplicate services and unsafe tool execution |
| P0 | Automatic intent/capability routing | Delivers the requested “user asks, system does” experience |
| P0 | Unified evidence grounding and truthful execution status | Prevents confident unsupported answers |
| P1 | Arabic typography, bidi, and response composition | Affects every visible answer and export |
| P1 | Task decomposition and deterministic tool use | Improves complex problem solving |
| P1 | Voice integration and real-device evaluation | Makes speech a first-class input/output path |
| P1 | File/OCR/data/artifact orchestration | Enables end-to-end practical work |
| P2 | Memory and cross-turn continuity | Improves ongoing workflows safely |
| P2 | Advanced local embeddings/model optimizations | Only after benchmark evidence justifies cost/resources |
| P2 | Additional integrations | Only when free, secure, and useful |

## 20. Definition of Done

The initiative is not complete until all of the following are true:

1. Users can express ordinary tasks naturally without choosing technical tools or models.
2. The orchestrator selects only registered, available, permitted capabilities.
3. The zero-cost policy is enforced in code and tests; no automatic paid route exists.
4. A provider outage/quota exhaustion never silently triggers a paid service.
5. Arabic, English, and mixed-language requests pass the agreed evaluation suite.
6. Arabic text preserves logical Unicode order and renders correctly in supported surfaces.
7. Headings, paragraphs, lines, lists, tables, code, equations, and citations remain structurally correct.
8. Complex tasks use bounded plans and deterministic tools where appropriate.
9. Claims and citations are evidence-aware; unsupported facts are qualified or withheld.
10. Voice input/output reports actual browser/device capability and has safe fallbacks.
11. File, OCR, analysis, chart, and export routes validate real outputs.
12. Memory and private files are isolated by user/session and governed by retention/consent rules.
13. Permission gates protect consequential and external actions.
14. All automated tests pass or have explicitly approved, documented exceptions.
15. Real-device speech and visual rendering checks are recorded separately from mocks.
16. Performance and resource ceilings are measured on the actual target deployment.
17. Documentation reflects the current code, not the desired future state.
18. The final release evidence includes commit SHA, test results, known limitations, and zero-cost audit.

## 21. Risks and explicit limitations

- Free cloud model quotas, models, terms, and regional access can change or disappear.
- Render Free and other ephemeral hosts may restart, sleep, or lack persistent disk and sufficient memory for local models.
- Local LLM performance depends on hardware; no universal speed or accuracy guarantee is possible.
- Browser speech APIs vary by browser, operating system, and installed voices.
- Whisper Tiny may struggle with some Yemeni dialects, names, accents, and noisy recordings; a benchmark is required.
- Arabic OCR and PDF shaping depend on installed engines, language packs, and fonts.
- A Python package being installed does not prove its system executable, model weights, fonts, or data files exist.
- No system can guarantee correctness for every open-ended reasoning task. The product must expose uncertainty and evidence.
- Zero service cost does not mean zero compute, bandwidth, storage, or electricity consumption.
- If no free and safe route exists for a task, Yemen AI must explain that limitation rather than quietly introduce a paid dependency.

## 22. Mandatory handover instructions for every future AI agent

Any agent, developer, or automated coding assistant entering this repository must:

1. Read the root \`README.md\` and this entire plan before modifying the language, voice, reasoning, or tool-orchestration stack.
2. Read the related plans: \`docs/UNIFIED_AI_CORE_PLAN.md\`, \`docs/UNIFIED_SOURCE_INTELLIGENCE_PLAN.md\`, \`docs/UNIFIED_MODEL_MANAGEMENT_PLAN.md\`, \`docs/UNIFIED_KNOWLEDGE_MANAGEMENT_PLAN.md\`, \`docs/UNIFIED_SECURITY_IDENTITY_PLAN.md\`, \`docs/UNIFIED_QA_TESTING_PLAN.md\`, and \`docs/UNIFIED_UI_UX_REBUILD_PLAN.md\` where present. If a referenced file is absent, record that fact; do not invent its contents.
3. Inspect the current \`main\` branch, latest commits, open pull requests, CI status, deployed runtime, and current file contents. Do not rely on stale summaries.
4. Establish the baseline before coding. Report exact commands, test counts, failures, skips, environment, and commit SHA.
5. Search for an existing implementation before creating a new service, class, endpoint, dependency, or configuration key.
6. Keep changes scoped. Use a feature branch and pull request; do not push unreviewed work directly to \`main\`.
7. Do not rewrite or regress the already merged recording/transcription work. Reuse it and test it as an integration dependency.
8. Do not install every library in this plan indiscriminately. Prove the need, check license and runtime requirements, pin the version, and add tests.
9. Do not ask the end user to select internal tools, libraries, models, or modes. Implement automatic intent-based orchestration.
10. Never introduce a paid service, billing requirement, or automatic paid fallback. If a free capability is unavailable, use an approved local fallback or explain the limitation.
11. Never claim a feature is complete because code exists. Verify it with tests and, where relevant, real browser/device/runtime execution.
12. Never invent benchmark scores, test results, citations, model availability, voice quality, or deployment status.
13. Preserve user privacy, session isolation, selected-document restrictions, and explicit permission requirements.
14. Update this document and the root README when architecture or acceptance criteria materially change. Record the reason and evidence.
15. At the end of each work session, provide a handover containing: completed changes, files touched, branch/PR/commit, tests actually run, results, remaining risks, and the exact next step.

**The plan is the engineering direction, not a license to make unsafe changes.** Current source code, tests, repository policy, free-tier terms, security boundaries, and the user's explicit instructions take precedence over assumptions.

## 23. Final mandate

Yemen AI must become an assistant that understands the user's goal and completes the appropriate work automatically—not a menu of disconnected tools that forces the user to become a system operator.

The expected experience is simple: the user speaks or writes naturally; Yemen AI understands the request, chooses the suitable free capabilities, runs the necessary libraries and tools, reasons over reliable evidence, writes and formats the result correctly, validates what it produced, and communicates honestly about success or limitations.

**Everything in this initiative must remain free to use, genuinely integrated, automatically orchestrated according to user intent, secure, measurable, and operationally verified. No paid dependency is permitted. No capability may be advertised as working until its actual execution has been tested.**

---

## Related project plans

- [Unified AI Core, Reasoning & Orchestration](UNIFIED_AI_CORE_PLAN.md)
- [Unified Source Intelligence & Evidence](UNIFIED_SOURCE_INTELLIGENCE_PLAN.md)
- [Unified Model Management](UNIFIED_MODEL_MANAGEMENT_PLAN.md)
- [Unified Knowledge Management](UNIFIED_KNOWLEDGE_MANAGEMENT_PLAN.md)
- [Unified Security & Identity](UNIFIED_SECURITY_IDENTITY_PLAN.md)
- [Unified QA & Testing](UNIFIED_QA_TESTING_PLAN.md)
- [Unified UI/UX Rebuild](UNIFIED_UI_UX_REBUILD_PLAN.md)


---

## 29. Current execution evidence — 2026-12-26

This section records the implementation state observed during the parallel engineering execution. It does not change the target architecture above and does not mark unmerged PRs as complete.

### Merged into main

- PR #42 — authenticated image upload and Arabic/English OCR with image-signature and pixel bounds.
- PR #43 — safe Markdown table rendering with responsive overflow.
- PR #44 — admin-only boundary for global private personal-context and training data.
- PR #47 — worker-pool offload and two-job concurrency bound for document ingestion; declared MIME validation.
- PR #48 — Playwright browser test for safe Markdown table rendering at mobile width.

### In active validation

- PR #46 — expanded data statistics and capability registry; full Python tests, lint, security lint and Playwright passed on the current head; Docker build pending.
- PR #49 — private personal facts filtered by exact subject; Python tests and Playwright passed; Docker build pending.
- PR #50 — DOCX/PPTX/XLSX RTL metadata and artifact reopening tests; Python tests and Playwright passed; Docker build pending.
- PR #51 — feedback corrections retained only in the authenticated session; CI running.

### Explicit remaining work

1. Complete the Docker builds and merge only the validated PR heads.
2. Verify CSV/XLSX analysis outputs, chart types and source traceability against real uploaded datasets.
3. Complete automatic chart generation and chart rendering directly inside the conversation.
4. Complete user-scoped long-term memory, consent, deletion and retrieval controls beyond session-local memory.
5. Complete end-to-end artifact verification for PDF, DOCX, XLSX and PPTX, including tables, charts and Arabic mixed-direction text.
6. Complete security review for SSRF, CSRF, rate limiting, secret redaction, dependency vulnerabilities and all account-scoped APIs.
7. Measure performance under controlled load; recent Render CPU/memory samples are only low-traffic observations and are not a load test.
8. Run authenticated production smoke tests for every integrated capability.

**Status: IN PROGRESS.** The production health endpoint is healthy, but the master engineering acceptance criteria remain open.
