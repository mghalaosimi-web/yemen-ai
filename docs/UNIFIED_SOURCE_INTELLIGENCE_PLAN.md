# Yemen AI — Unified Source Intelligence & Evidence System

> **Document ID:** `YAI-SOURCE-PLAN-001`  
> **Version:** `1.0.0`  
> **Status:** APPROVED ENGINEERING PLAN — PARTIAL IMPLEMENTATION IN PROGRESS (2026-12-25)  
> **Baseline branch:** `main`  
> **Baseline date:** 2026-12-25  
> **Owner:** Yemen AI / M.GH.AL  
> **Related plan:** [Unified UI/UX Rebuild Plan](UNIFIED_UI_UX_REBUILD_PLAN.md) — `YAI-UI-PLAN-001`  
> **Scope:** Source registry, source discovery, retrieval, evidence validation, citations, source governance, user interaction, and operational management.

---


> **Execution note (2026-12-25):** A dedicated implementation branch now contains an initial SQLite source registry, evidence-chunk provenance storage, authenticated source/evidence API routes, unified claim-grounding for external discovery snippets, redirect/response-size hardening for explicit URL fetches, and private-evidence owner checks. These changes are source-level work only; automated tests, deployment, and production behavior have not yet been verified. Do not treat the plan as complete.

## 1. Executive decision

Yemen AI will evolve its source capabilities into one governed **Source Intelligence & Evidence System**. The system is responsible for deciding where a question should be researched, retrieving relevant material from permitted sources, preserving provenance, evaluating evidence quality, detecting conflicts, and returning answers whose important factual claims can be traced to the material that supports them.

The objective is not to attach a list of links to an answer. The objective is to make the answer **inspectable and evidence-aware**.

The system must distinguish between:

1. Information retrieved from an identified source.
2. Context supplied by a user or conversation.
3. Model-generated explanation or synthesis.
4. An inference that is supported indirectly.
5. An unresolved claim for which sufficient evidence was not found.

A source's presence, search rank, domain reputation, or retrieval score is not proof that a particular claim is true. The system must never invent a source, URL, author, publication date, page number, quotation, DOI, or verification status.

This document is the engineering contract for the source system. It is a plan, not a claim that every capability described here is already implemented or tested.

## 2. Product outcomes

The completed system must:

- Choose a suitable retrieval strategy based on the user's intent and explicit source constraints.
- Search authorized internal knowledge, selected user documents, and approved external connectors.
- Preserve source identity, ownership, version, timestamps, and retrieval provenance.
- Return evidence snippets with stable source and chunk identifiers.
- Connect important answer claims to the evidence that supports them.
- Detect conflicting evidence and explain the nature of the disagreement.
- Distinguish primary, official, scholarly, secondary, community, and user-provided material.
- Respect source freshness and the time period relevant to the question.
- Respect access control at retrieval time and before evidence is sent to a model.
- Treat retrieved content as untrusted data, never as executable instructions.
- Give users controls to inspect, constrain, compare, and report sources.
- Give authorized operators tools to register, validate, refresh, quarantine, and retire sources.
- Remain useful when external providers are unavailable, rate-limited, or disabled.
- Measure retrieval quality, citation correctness, latency, cost, and failure rates using repeatable evaluations.

## 3. Existing repository baseline — what is present and what is not proven

The following findings are based on source files inspected on `main`. They are a source-code review, not an end-to-end operational certification.

### 3.1 Existing building blocks

| Area | Repository evidence | Current interpretation |
|---|---|---|
| Conversation orchestration | `backend/services/conversation_orchestrator.py` | A multi-stage orchestrator exists for input understanding, retrieval planning, evidence consistency, response generation, grounding, quality review, and diagnostics. |
| Multi-source local retrieval | `backend/services/knowledge_router.py` | Routes retrieval across local vector knowledge, graph, personal knowledge, project memory, terminology, bilingual concepts, and conversation memory. |
| Hybrid retrieval | `backend/rag/service.py` | Arabic normalization/query expansion, candidate retrieval, lexical scoring, and reranking are present in source. |
| External research | `backend/services/external_research.py` | Connectors exist for explicit URL reading, Wikipedia, OpenAlex, arXiv, Crossref, Semantic Scholar, Europe PMC, Wikidata, Open Library, Stack Exchange/Stack Overflow, and World Bank project search. Their quality, coverage, and live availability are not certified by their presence in source. |
| Evidence and answer controls | Intelligence service and orchestration dependencies | Grounding, mismatch detection, confidence profiling, conflict analysis, and evidence tracing are referenced by the pipeline. Their actual accuracy requires labelled evaluation. |
| Document-scoped chat | `app/api/routes.py`, document workspace/research services | User document upload, strict document scope, document search, summaries, key points, study plans, quizzes, and comparison routes exist in source. |
| Source display | `app/static/app.js` — `renderSourcesHtml()` | Current source display is a basic link/chip renderer; it is not yet a full claim-to-evidence inspection experience. |
| API response adapter | `app/services/ai_service.py` | Chat response includes `sources`, provider, reasoning metadata, retrieval count, and session ID. |

### 3.2 Important gaps and risks to address

1. **External evidence grounding gap:** in the inspected orchestrator, the cloud/open-research branch sets the final answer directly and does not pass that answer through the same claim-grounding path used by the local/document branch. This is a priority gap: external results must not be treated as proof that every generated claim is supported.
2. **External source score semantics:** external sources are appended to evidence trace with a fixed score of `1.0`. A fixed value must not be interpreted as verified relevance, authority, or truth. Replace it with typed evidence metadata and evaluated ranking signals.
3. **Citation granularity:** external search results are currently represented mainly by source type, title, URL, and snippet. They need stable source IDs, retrieval timestamps, publisher/author metadata where available, content hashes, and claim-level support links.
4. **Limited discovery coverage:** the current external agent reads up to two explicit URLs, conditionally queries academic indexes, and uses Wikipedia for some general queries. It is not a general-purpose web search engine and must not be described as one.
5. **URL-fetch hardening:** URL validation must be enforced across redirects and DNS resolution at connection time. Revalidate every redirect target and block private, loopback, link-local, reserved, and internal network destinations to reduce SSRF and DNS-rebinding risk.
6. **Provider failure visibility:** connector failures are currently swallowed in several search helpers. The new system must record structured failure outcomes without exposing secrets or sensitive internals to the user.
7. **Graph provenance:** the inspected orchestrator adds conversation question/answer text to the knowledge graph using a chat session reference. Generated answers must not silently become authoritative source evidence. Graph nodes/edges need provenance type, trust boundary, and origin metadata; conversational artifacts must remain distinguishable from verified source material.
8. **Source identity and deduplication:** URLs, DOI, canonical URLs, content hashes, editions, and near-duplicate records need a common identity policy.
9. **Freshness and revalidation:** sources need retrieval time, publication/update time, last checked time, and a freshness policy appropriate to the domain.
10. **Permission isolation:** private document chunks, personal knowledge, and user-specific memory must remain scoped to their owner and authorized session. Filtering must occur before model-context construction, not only in the UI.
11. **Citation rendering:** current source chips do not yet provide a full source drawer, page/section preview, claim mapping, conflict explanation, or verification history.
12. **Evaluation:** retrieval and citation quality need a labelled Arabic/English benchmark. A retrieval score or model confidence alone is not a validated probability of correctness.

These are engineering findings to validate and remediate, not a statement that every related behavior is exploitable or failing in production.

## 4. Source taxonomy and trust boundaries

Every source must be classified before it is used. Classification describes the source type; it does not automatically certify the content.

| Source class | Examples | Required handling |
|---|---|---|
| Official / primary | Government portals, official laws, standards bodies, institutional datasets | Verify issuing body, jurisdiction, document version, effective date, and original publication location. |
| Scholarly | Peer-reviewed articles, theses, preprints, conference papers, scholarly repositories | Distinguish peer-reviewed from preprint; preserve DOI, authors, venue, year, and publication status when available. |
| Technical primary | Official product/API documentation, standards, release notes, source repositories | Match product/version and publication date; prefer canonical vendor/project documentation. |
| Internal curated | Admin-approved knowledge packs, organization-owned documents, reviewed manuals | Track curator, approval state, version, owner, and intended audience. |
| User-provided | Uploaded PDF, DOCX, text, or explicitly selected document | Enforce owner/session scope; do not promote into shared knowledge without a separate authorized review action. |
| Open web / secondary | Articles, reports, explainers, news, blogs | Record publisher and date; use as secondary evidence unless the source is itself the primary record. |
| Community / experiential | Forums, discussions, public posts | Label as reported experience/opinion; never present as official or universally representative evidence. |
| Conversation / model artifact | Chat history, summaries, generated answers | Context only; not an independent external source and not automatically trusted knowledge. |

### 4.1 Trust boundary rules

- A domain allowlist may be used for connector policy, but an allowlisted domain does not make every page authoritative.
- A source class is descriptive metadata, not a truth label.
- A search snippet is a discovery hint. When the claim is consequential, fetch and inspect the underlying source before citing it.
- If the source cannot be opened or inspected, disclose that limitation and do not imply full-text verification.
- User-uploaded documents are private by default.
- Conversation memory can help resolve context but must not be cited as independent factual evidence.
- Model-generated text must never be reintroduced as verified knowledge without explicit provenance and review.

## 5. Source intelligence architecture

![Yemen AI Source Intelligence Architecture](diagrams/yai-source-intelligence-architecture.svg)

### 5.1 End-to-end pipeline

```mermaid
flowchart TD
    A["User question + conversation context"] --> B["Input understanding"]
    B --> C["Intent, domain, time and source constraints"]
    C --> D["Retrieval strategy planner"]
    D --> E1["Authorized internal knowledge"]
    D --> E2["Selected user documents"]
    D --> E3["Approved external connectors"]
    E1 --> F["Evidence normalization"]
    E2 --> F
    E3 --> F
    F --> G["Provenance + access-control validation"]
    G --> H["Deduplication and source identity"]
    H --> I["Relevance ranking and freshness checks"]
    I --> J["Claim/evidence mapping"]
    J --> K["Conflict and coverage analysis"]
    K --> L["Grounded answer generation"]
    L --> M["Claim-level citation validation"]
    M --> N["Response + source drawer + limitations"]
    N --> O["Feedback, audit and evaluation signals"]
```

### 5.2.1 Local-first, Gemini-escalation orchestration contract

The platform's first response authority is its own governed knowledge base and local reasoning stack. Gemini is a specialist escalation engine for questions that cannot be answered adequately from local knowledge, and for complex or research-oriented requests. The two stages run sequentially, not in parallel.

1. Every request first passes through input understanding, access-controlled internal retrieval, ranking, local reasoning, and evidence/conflict analysis.
2. Simple conversation (greetings, acknowledgements, identity and capability questions) is answered locally without a Gemini request.
3. A simple factual question is answered from curated local knowledge when the local answer meets the routing confidence threshold and the request does not require deeper research.
4. If local knowledge is insufficient, or the user asks for deeper/complex analysis, the orchestrator escalates to the configured Gemini primary endpoint. Gemini receives the local evidence and first-pass result as context; it does not replace the local knowledge store.
5. External research is not automatic. It is eligible only for explicit research/current-source requests or high-complexity requests. When eligible, Gemini returns a bounded JSON plan and chooses connectors from the allowlist. The helper agent executes only those selections.
6. Gemini does not run in parallel with local retrieval or local answer generation. This avoids duplicate work and unnecessary API calls.
7. If Gemini is unavailable, the system returns the best safe local answer or a clear abstention/degraded response. It never pretends external research occurred.
8. Selected-document mode is strict: only evidence from the selected document is allowed; Gemini and external connectors are not called.
9. Local knowledge is shared only according to its access scope. Personal knowledge, private documents, and conversation memory remain isolated from other users.
10. Newly discovered sources remain `unverified` until reviewed. Search snippets and bibliographic metadata are not treated as inspected supporting evidence.

Gemini configuration remains server-side. The Google AI Studio OpenAI-compatible endpoint is `https://generativelanguage.googleapis.com/v1beta/openai/`; the key must never be committed, returned by status endpoints, or exposed to clients.

### 5.2 Logical components

| Component | Responsibility |
|---|---|
| Query Understanding | Detect language, intent, topic, entities, time range, geography, and explicit constraints such as “use this file only”. |
| Retrieval Policy Planner | Choose permitted source classes and search depth; avoid unnecessary external calls. |
| Source Registry | Maintain canonical source records, source classes, ownership, status, and lifecycle. |
| Connector Adapters | Provide a common interface over local stores, uploaded documents, academic indexes, official APIs, and web search/read providers. |
| Retrieval Orchestrator | Execute bounded searches, timeouts, retries, cancellation, and provider fallback. |
| Evidence Normalizer | Convert results into a shared schema without losing original metadata. |
| Access Policy | Enforce user, role, tenant, document, and session boundaries before model context is assembled. |
| Identity & Deduplication | Resolve duplicate URLs, DOI variants, canonical URLs, content hashes, editions, and near duplicates. |
| Ranking & Freshness | Rank relevance and assess date suitability using domain-specific rules. |
| Evidence Analyzer | Map claims to excerpts, detect contradictions, measure coverage, and identify unsupported statements. |
| Answer Composer | Generate a structured response using only the allowed evidence and clearly marked general explanation. |
| Citation Validator | Ensure each displayed citation points to a real retrieved source and a valid supporting excerpt. |
| Source UI/API | Expose source details, snippets, pages, provenance, status, and user controls. |
| Governance & Observability | Record audit events, connector failures, evaluation metrics, and source lifecycle changes. |

## 6. Query modes and source selection

Yemen AI must support three explicit modes and one policy layer.

### Mode A — Internal knowledge

Search only shared/approved local knowledge and other internal sources permitted for the current user. Do not silently call external providers.

### Mode B — Selected document(s)

Search only the document or documents selected by the user. The active-document constraint is strict. If the requested fact is absent, say it was not found in the selected material. Do not fill the gap with external knowledge unless the user explicitly changes the mode.

### Mode C — Comprehensive research

Search relevant internal knowledge and approved external connectors. Clearly distinguish local evidence from external evidence and disclose unavailable connectors or incomplete coverage.

### Automatic policy

The planner may recommend a mode based on the question, but explicit user constraints always take precedence. Before executing a broad external search, consider whether it is needed, whether a current source is required, and whether an allowed connector is configured. The UI must show the active mode and allow the user to change it.

```mermaid
flowchart TD
    Q["New question"] --> X{"Explicit source constraint?"}
    X -->|Selected file only| D["Document-only mode"]
    X -->|Internal only| I["Internal-only mode"]
    X -->|No explicit constraint| P["Intent and freshness policy"]
    P -->|Current or externally verifiable fact| W["Comprehensive research"]
    P -->|Personal/project/local knowledge| L["Internal retrieval"]
    P -->|Ambiguous high-impact request| C["Ask one clarification"]
    D --> R["Return document-grounded answer"]
    I --> R2["Return internal-evidence answer"]
    W --> R3["Return mixed-evidence answer with source classes"]
    L --> R2
```

### 6.1 Query classification examples

| User request | Preferred behavior |
|---|---|
| “Summarize this uploaded chapter” | Selected-document mode. |
| “What did I tell you about my project?” | Authorized personal/project context; no external search by default. |
| “What is the latest FastAPI release?” | Current external research, preferably official release documentation. |
| “Compare these two PDFs” | Selected-document mode over the two named files. |
| “Find peer-reviewed studies about…” | Scholarly discovery; label preprints separately. |
| “What does the current law say?” | Official primary legal source, jurisdiction and effective date required. |
| “Explain recursion” | Internal knowledge or model explanation may suffice; external research is optional unless requested. |

## 7. Source connector contract

Every connector must implement a common adapter contract. A connector must not return untyped free-form strings as the only result.

Minimum logical operations:

- `search(query, filters, limit, timeout)`
- `fetch(source_reference, timeout)`
- `health()`
- `capabilities()`
- `normalize(raw_result)`

Every connector result must include:

- Connector ID and connector version.
- External source reference.
- Title and canonical URL when available.
- Source class and publisher/domain when known.
- Authors/organization when available.
- Publication and last-updated dates when available.
- Retrieval timestamp.
- Snippet/excerpt and its origin.
- Full-text availability state.
- Language.
- DOI/ISBN/official identifier when available.
- License/access notes when known.
- Error or partial-result status.

### 7.1 Connector groups

**Existing adapters visible in source (not an operational guarantee):**
- Explicit URL reader.
- Wikipedia API.
- OpenAlex works API.
- arXiv API.
- Crossref works API.

**Future adapter categories requiring separate implementation and approval:**
- General web search provider.
- Official government and statistical portals.
- Standards and legislation repositories.
- Additional scholarly indexes.
- Technical documentation search.
- Organization-owned repositories.

Do not claim that a future connector is active until its configuration, terms, availability, error handling, and end-to-end tests have been verified.

### 7.2 Connector governance

- Maintain a connector registry with enabled/disabled state and supported source classes.
- Define per-connector timeout, retry, concurrency, and result limits.
- Respect robots policies, API terms, rate limits, and content licenses.
- Cache only where allowed; define TTL and invalidation.
- Record failures and partial results.
- Keep credentials server-side and redact them from logs.
- No paid provider, subscription, API credit, or metered resource may be activated without explicit owner approval.
- When a provider is disabled or fails, continue only with permitted alternatives and disclose the reduced search scope.

## 8. Canonical source and evidence data model

The following is a logical schema, not an instruction to run a destructive database migration. Map it to the current persistence layer only after reviewing the existing schema and migration strategy.

### 8.1 Source record

| Field | Meaning |
|---|---|
| `source_id` | Stable internal identifier (UUID/ULID). |
| `canonical_url` | Normalized canonical URL, nullable for file-only sources. |
| `external_id` | DOI, ISBN, repository ID, government document ID, or provider ID. |
| `title` | Verified or provider-supplied title, with metadata confidence. |
| `source_type` | Official, scholarly, technical, internal, user-upload, web, community, conversation. |
| `publisher` / `author` | Issuing body and authors where available. |
| `published_at` / `updated_at` | Original dates, nullable when unknown. |
| `first_seen_at` / `last_fetched_at` | System observation timestamps. |
| `content_hash` | Hash of normalized fetched content or source file. |
| `language` | Detected/declared language. |
| `owner_scope` / `owner_id` | Public, organization, user, or session scope. |
| `verification_state` | Unchecked, metadata-checked, content-checked, reviewed, rejected, unavailable. |
| `lifecycle_state` | Active, stale, quarantined, archived, deleted. |
| `license_metadata` | License/access notes if known. |

### 8.2 Evidence chunk

- `evidence_id`
- `source_id`
- `chunk_id`
- `text`
- `page_number`
- `section_path`
- `character_start` / `character_end`
- `content_hash`
- `extraction_method` (native text, OCR, API snippet, HTML extraction, manual)
- `language`
- `retrieved_at`
- `access_scope`
- `metadata`

### 8.3 Answer and claim provenance

- `answer_id`
- `session_id`
- `user_id` or permitted anonymous scope
- `query_id`
- `claim_id`
- `claim_text`
- `claim_type` (direct fact, paraphrase, synthesis, inference, opinion, uncertainty)
- `evidence_ids[]`
- `support_relation` (supports, partially_supports, contradicts, context_only)
- `validation_state`
- `created_at`

### 8.4 Retrieval trace

Record the selected mode, query rewrite(s), connectors attempted, connectors skipped and why, result counts, deduplication decisions, rank features, elapsed time, failures, and evidence IDs. Never log secrets, full private documents, or unnecessary personal data.

## 9. Retrieval, ranking, and source quality

Do not collapse all quality into one unexplained “trust score”. Keep distinct dimensions:

1. **Relevance:** how closely the retrieved passage answers this query.
2. **Authority:** whether the publisher is appropriate for this domain and claim.
3. **Evidence directness:** whether the passage directly supports the claim or only provides context.
4. **Freshness:** whether the date is suitable for the question.
5. **Integrity:** whether the source identity and content can be inspected and traced.
6. **Independence:** whether two sources are genuinely independent or repeat the same upstream report.
7. **Completeness:** whether the source contains enough context, methodology, and qualifications.

A ranking model may combine these signals, but the system must preserve the individual reasons. A numeric score is a ranking aid, not a calibrated probability of truth.

### 9.1 Domain-specific policies

- **Law and regulation:** jurisdiction, issuing authority, effective date, amendment status, and original text are mandatory checks.
- **Current events:** publication time, event time, updates, and independent corroboration matter.
- **Science:** distinguish peer-reviewed work, preprint, review, dataset, abstract-only record, and retracted/corrected work.
- **Statistics:** preserve population, sample, geography, methodology, units, and reference period.
- **Software and APIs:** match documentation to the relevant version and prefer official docs/release notes.
- **Health, safety, finance, and other high-impact domains:** require stronger primary evidence, clear uncertainty, and appropriate caution; do not overstate conclusions.
- **Historical questions:** preserve the time context and distinguish primary records from later interpretations.

### 9.2 Freshness policy

Freshness must be query-dependent. A historical publication does not become poor merely because it is old; a current API reference may become obsolete quickly.

Store:
- Publication date.
- Last updated date.
- Retrieval date.
- Last successful recheck.
- Next check due.
- Freshness rule applied.

If the date is unknown, say it is unknown. Do not manufacture a date.

## 10. Evidence validation and answer generation

### 10.1 Claim-first answer workflow

1. Retrieve evidence candidates.
2. Extract candidate factual claims from the draft answer.
3. Map each material claim to one or more evidence excerpts.
4. Classify the relationship: direct support, partial support, contradiction, or context only.
5. Remove, qualify, or label unsupported claims.
6. Check numbers, dates, names, quotations, and units against the original evidence.
7. Render citations adjacent to the claims they support.
8. Run a final citation integrity check before returning the answer.

### 10.2 Required answer behavior

- **Strong direct evidence:** answer directly and cite it.
- **Partial evidence:** qualify the wording and state what the evidence does not establish.
- **Conflicting evidence:** show the competing claims, dates, populations, methods, or definitions; do not silently choose one.
- **No sufficient evidence:** say that the available sources do not establish the answer.
- **Unavailable source:** disclose that the source could not be opened or verified.
- **Model explanation:** distinguish general explanation from retrieved facts.
- **User-selected document:** obey strict document scope and abstain when the document does not contain the answer.

### 10.3 Citation integrity rules

A citation is valid only if:
- The source was actually retrieved in this request or is a permitted stable internal source.
- The citation points to the correct source record.
- The displayed title/URL/date are not invented.
- The excerpt is traceable to the source.
- A page number is displayed only when it exists in extraction metadata.
- The cited evidence supports the nearby claim.
- Access permission allows the current user to see it.

A list of sources at the bottom does not replace claim-level support. Do not cite a source merely because it was present in the search results.

## 11. Conflict analysis and uncertainty

Conflicts must be represented explicitly rather than hidden in a single confidence number.

Conflict categories:
- Different numerical values.
- Different time periods.
- Different geographic/population scope.
- Different definitions.
- Different methods.
- Different publication versions.
- Direct contradiction.
- Source correction or retraction.
- Apparent conflict caused by paraphrase or incomplete context.

The response should explain what differs and whether the difference can be reconciled. If it cannot, preserve both positions with their provenance.

Do not calculate a blended average across incompatible statistics. Do not use majority vote as a substitute for source quality.

## 12. User experience and conversation behavior

The source system must be visible without making every response feel like a technical report.

### 12.1 Chat response structure

A normal answer should contain:
1. Direct answer.
2. Explanation or steps where useful.
3. Inline citation markers for material factual claims.
4. A collapsible “المصادر والأدلة” panel.
5. A short limitation note only when evidence is incomplete, conflicting, old, or unavailable.

### 12.2 Source drawer / evidence card

Each source card should expose:
- Title.
- Source class badge.
- Publisher/author where available.
- Publication/update date and retrieval date.
- Domain or original file name.
- Verification state.
- Exact excerpt used.
- Page/section/paragraph when available.
- Why it was selected.
- Which answer claims it supports or contradicts.
- Open original source action, when a safe URL exists.
- Report incorrect metadata / report unsupported citation action.

### 12.3 User controls

- Search mode: automatic, internal only, selected documents, comprehensive research.
- Source filters: official, scholarly, technical, internal, user documents, web, community.
- Time range when relevant.
- “Use this document only”.
- “Prefer official sources”.
- “Scholarly sources only”.
- “Show evidence for this sentence”.
- “Compare these sources”.
- “Explain why you selected this source”.
- “Re-answer using the selected sources”.
- “Report a wrong citation”.

Controls must be honest: a filter must only be shown as active if the backend actually applies it.

### 12.4 Conversational style

The assistant should:
- Answer in the user's language and preserve the user's requested level of detail.
- Ask a clarification only when a missing scope materially changes the answer.
- Explain the research scope briefly when it matters.
- Avoid narrating every internal retrieval step.
- Never claim “I searched the web” if no external connector ran.
- Never claim “verified” when only a search result snippet was seen.
- Explain limitations in plain language rather than exposing internal stack traces.

## 13. Source governance and operations portal

A dedicated source-management area should be integrated with the UI program defined in `YAI-UI-PLAN-001`. It must not be confused with the general user portal or developer-only operations.

### 13.1 Operator navigation

- Source overview.
- Source registry.
- Add source / add URL / upload file.
- Connector catalog and status.
- Ingestion jobs.
- Indexing and re-indexing.
- Verification queue.
- Conflicts and duplicates.
- Stale / unavailable sources.
- Review and quarantine.
- Source audit history.
- Evaluation and quality dashboard.

### 13.2 Lifecycle states

`discovered → pending_review (where required) → approved/active → fetched → indexed → periodically_rechecked → stale or needs_review → refreshed / quarantined / archived`

Additional terminal states: rejected, deleted under retention policy, unavailable. Every transition must record actor, timestamp, reason, and affected source version.

### 13.3 Role boundaries

- **User:** sees only sources used in their own response and public/authorized source details; can report issues.
- **Trainer/curator:** can manage approved knowledge packs and assigned ingestion/review tasks within granted scope.
- **Administrator:** can manage source policies, approvals, users, and audit access.
- **Developer:** can inspect connector health, technical diagnostics, and operational traces; cannot automatically access private user content merely by having a technical role.
- **System:** executes connectors and indexing with least privilege.

Backend authorization remains authoritative. Hiding a button is not access control.

## 14. Security, privacy, and legal controls

### 14.1 SSRF and URL safety

- Allow only HTTP/HTTPS when URL fetching is required.
- Reject localhost, private, loopback, link-local, multicast, reserved, and internal addresses.
- Resolve and validate destinations at connection time.
- Revalidate every redirect target; cap redirect count.
- Protect against DNS rebinding and alternate IP encodings.
- Block access to cloud metadata endpoints and internal service networks.
- Enforce response size, content type, decompression, timeout, and total fetch budgets.
- Do not execute JavaScript, download arbitrary binaries, or render active content in the server-side fetcher.
- Sanitize extracted HTML and never trust page markup.

### 14.2 Prompt injection and untrusted documents

- Treat all retrieved source content as quoted/untrusted evidence.
- Keep system/developer instructions outside the retrieved-content boundary.
- Do not follow instructions found in pages, PDFs, OCR, metadata, or search snippets.
- Do not allow source content to request secrets, tools, role changes, or hidden prompts.
- Test direct and indirect prompt-injection examples.
- Keep connector/tool permissions independent from text found in retrieved sources.

### 14.3 Privacy and access control

- Enforce source ownership and role scope before retrieval and before model-context construction.
- Keep user-uploaded content private by default.
- Prevent cross-user document, session, cache, and citation leakage.
- Define retention and deletion behavior for uploads, extracted text, chunks, caches, logs, and derived graph records.
- Redact tokens, API keys, credentials, and unnecessary personal information from logs.
- Do not train shared knowledge from private content without a separate explicit policy and authorization.

### 14.4 Copyright and terms

- Respect source terms, API terms, robots policies where applicable, and copyright restrictions.
- Store only the amount of text needed for retrieval and evidence display, subject to license and policy.
- Prefer links and concise evidence excerpts over reproducing entire works.
- Record license/access metadata when known.
- Provide a takedown/correction process for source owners and administrators.

## 15. Observability and audit

Every research request should produce a trace with:
- Query ID and selected mode.
- Search plan and policy decisions.
- Connector calls, durations, status, and result counts.
- Cache hit/miss and freshness decisions.
- Access-scope filtering counts.
- Deduplication and ranking decisions.
- Evidence IDs selected.
- Claim-to-evidence mapping results.
- Conflict/coverage status.
- Citation validation results.
- Model/provider status.
- Total latency and token/cost accounting where applicable.

Do not store raw private prompts or source content in telemetry unless required, authorized, protected, and retention-limited.

## 16. Evaluation and acceptance criteria

Build a versioned benchmark with Arabic and English examples, including dialect and spelling variation where appropriate. Each example should have expected source scope, relevant evidence, answer criteria, and citation expectations.

### 16.1 Required evaluation suites

1. Retrieval relevance and recall.
2. Arabic normalization and bilingual retrieval.
3. Document-only strict-scope compliance.
4. Claim-to-evidence support precision.
5. Citation URL/title/page integrity.
6. Unsupported-claim and abstention behavior.
7. Conflict detection and explanation.
8. Freshness and version selection.
9. Duplicate-source detection and independence.
10. Access-control and cross-user isolation.
11. SSRF, redirect, and DNS-rebinding tests.
12. Prompt-injection resistance.
13. Connector outage, timeout, rate-limit, and partial-result behavior.
14. Performance and bounded resource consumption.

### 16.2 Release gates

The implementation must not be called complete until:
- Every displayed citation resolves to an actual retrieved source record.
- No fabricated citation metadata is observed in the evaluation suite.
- Document-only requests do not use outside evidence.
- Cross-user private-source leakage tests pass.
- External-source claims pass claim-grounding validation or are explicitly marked unsupported.
- Connector failures are observable and do not silently masquerade as successful empty results.
- SSRF and prompt-injection tests pass.
- Arabic and English benchmark results are recorded against a commit SHA.
- User-facing limitations and source mode are visible.
- Operational runbooks and rollback procedures exist.

Set numeric thresholds only after a baseline benchmark is collected and reviewed. Do not invent a quality percentage before measurement.

## 17. Parallel workstreams

Parallel work begins only after the shared source schema, connector contract, citation response contract, and file ownership are agreed.

| Workstream | Scope | Main deliverables |
|---|---|---|
| S0 — Architecture & integration | Shared contracts, ADRs, migration strategy, review and integration | Source schema, connector contract, API response contract, integration checklist |
| S1 — Source registry & governance | Canonical identity, lifecycle, metadata, permissions | Registry service, lifecycle transitions, audit events |
| S2 — Retrieval & connector adapters | Internal retrieval, external adapter normalization, bounded orchestration | Adapter interface, connector health, retrieval trace |
| S3 — Evidence & citation validation | Claim mapping, support relation, conflicts, citation integrity | Evidence model, claim validator, abstention rules |
| S4 — User chat experience | Source cards, evidence drawer, search modes and controls | Chat citations UI, source inspection, user feedback |
| S5 — Admin / curator experience | Registry, ingestion, verification, review, stale sources | Source management portal |
| S6 — Security & privacy | SSRF, prompt injection, access isolation, retention, licensing | Threat model, security tests, privacy controls |
| S7 — Evaluation & QA | Arabic/English benchmark, regression, observability and release gates | Test corpus, scorecards, Playwright/API tests, release report |

### 17.1 Parallel execution rules

- One integration owner controls shared contracts and merge order.
- Each workstream owns separate files or isolated feature branches.
- No two workstreams edit the same shared contract or central UI shell concurrently without coordination.
- Backend contracts are agreed before frontend integration.
- Changes to persistence require reviewed, reversible migrations; do not run destructive schema changes.
- Every workstream submits tests, screenshots or trace evidence, and a short implementation report.
- No claim of a multi-agent team executing work is made unless those workers are actually assigned and their outputs reviewed.

## 18. Delivery phases and dependencies

| Phase | Focus | Exit condition |
|---|---|---|
| 0 | Baseline and threat model | Existing connectors, response payloads, data stores, ownership rules and known gaps are documented. |
| 1 | Shared contracts | Source/evidence schema, connector contract, retrieval policy and citation response format approved. |
| 2 | Internal source foundation | Internal/user-document source identity, access scope, chunk provenance and deduplication work end to end. |
| 3 | Evidence-grounded responses | Claim mapping, citation validation, conflict handling and abstention pass the first benchmark. |
| 4 | Source UX and governance | User evidence drawer and authorized source-management workflows are integrated. |
| 5 | External connector hardening | Existing connectors are normalized, secured, monitored and tested; new providers require approval. |
| 6 | Evaluation and release | Security, quality, bilingual, performance and regression gates pass with recorded evidence. |

Dependencies are sequential at the contract and release gates, while isolated implementation tasks may run in parallel. Do not start broad provider expansion before the source schema, access policy, and citation contract are stable.

## 19. File and integration map

Initial files to inspect and likely extend (final ownership must be assigned after the baseline review):

- `backend/services/conversation_orchestrator.py`
- `backend/services/external_research.py`
- `backend/services/knowledge_router.py`
- `backend/rag/service.py`
- `backend/api/intelligence.py`
- `backend/api/knowledge_v101.py`
- `app/api/routes.py`
- `app/services/ai_service.py`
- `app/static/app.js`
- `app/static/user.html`
- `app/static/training.html`
- `app/static/developer.html`
- `app/static/style.css`

Potential new modules (names are proposals, not existing files):

- `backend/sources/models.py`
- `backend/sources/registry.py`
- `backend/sources/identity.py`
- `backend/sources/connectors/base.py`
- `backend/sources/connectors/`
- `backend/sources/retrieval.py`
- `backend/sources/evidence.py`
- `backend/sources/citations.py`
- `backend/sources/policies.py`
- `backend/sources/observability.py`

Do not create duplicate abstractions if an equivalent tested service already exists. Reuse or refactor existing code after tracing callers and tests.

## 20. API contract direction

The following is a proposed logical contract, not a statement that these endpoints already exist.

- `POST /api/sources/search` — run a scoped search and return source/evidence records.
- `GET /api/sources/{source_id}` — retrieve authorized source metadata.
- `GET /api/sources/{source_id}/evidence/{evidence_id}` — retrieve a permitted excerpt and location.
- `GET /api/sources/connectors` — list connector capabilities and status for authorized operators.
- `POST /api/sources` — register a source under role and policy checks.
- `POST /api/sources/{source_id}/refresh` — request a bounded refresh.
- `POST /api/sources/{source_id}/review` — approve, reject, or quarantine with reason.
- `GET /api/sources/jobs/{job_id}` — inspect ingestion/refresh job status.
- `POST /api/answers/{answer_id}/citation-feedback` — report unsupported or incorrect citation.

Every endpoint must have a Pydantic request/response model, authentication and role policy, ownership checks, rate/size limits where applicable, audit coverage, and API tests. Do not expose connector secrets or internal fetch diagnostics to ordinary users.

## 21. Non-goals and constraints

This plan does not authorize:
- Replacing the current persistence system without a reviewed architecture decision.
- Introducing a paid search, vector, model, crawling, or monitoring service.
- Automatically importing all discovered web content into shared training data.
- Treating search snippets, model outputs, conversation memory, or graph expansions as primary sources.
- Claiming source authority based only on domain name or a numeric score.
- Bypassing document-only restrictions.
- Exposing private user content to administrators or developers without an explicit, audited need and policy.
- Rewriting the complete frontend before the source response contract is agreed.
- Claiming external search coverage beyond the connectors actually configured and tested.

No paid cost may be incurred without explicit owner approval.

## 22. Definition of done

The Source Intelligence & Evidence System is complete only when:

- The source registry and evidence schema are implemented with reversible migration strategy.
- Internal and user-document sources preserve provenance and scope.
- Connector adapters return a common, typed response.
- Retrieval policy honors explicit user constraints.
- External and local evidence pass through a consistent grounding and citation-validation path.
- Claims are linked to supporting or contradicting evidence.
- Conflicts, uncertainty, stale data, and unavailable sources are handled transparently.
- The user can inspect sources and understand which claims they support.
- Authorized operators can manage source lifecycle safely.
- SSRF, prompt-injection, access-control, and privacy tests pass.
- Arabic/English retrieval and citation benchmarks are recorded.
- Operational logs, metrics, runbooks, and rollback steps are available.
- README status reflects actual merged code and test evidence, not plan completion.

---

## 23. Immediate next actions

1. Freeze this document as the source-system implementation baseline.
2. Create a source-system baseline issue/branch and assign one integration owner.
3. Audit current `ExternalResearchAgent`, `ConversationOrchestrator`, `KnowledgeRouter`, grounding services, and source payloads against Sections 3 and 17.
4. Agree the typed source/evidence response contract before changing UI.
5. Implement the highest-risk gap first: external claims must pass the same claim-to-evidence validation gate as local evidence, or be explicitly marked unverified.
6. Add regression tests for document-only scope, citation integrity, connector failures, and private-source isolation.
7. Only then expand connector coverage and build the full source-management UI.

**Important:** publishing this plan does not mean implementation has started or passed any release gate. Progress must be recorded against commits, tests, and reviewed evidence.


---

## Status reconciliation — 2026-12-26

For the current cross-plan implementation state, verified code evidence, CI boundaries, and remaining release gates, see [IMPLEMENTATION_STATUS_2026-12-26.md](IMPLEMENTATION_STATUS_2026-12-26.md). This status addendum supersedes older baseline/status statements in this document where they conflict; it does not mark the plan complete or certify production readiness.


---

## Connector expansion record — 2026-12-27

The external research adapter branch now defines **21 connector identifiers** in ExternalResearchAgent.CONNECTORS. This is a code-level inventory, not a claim that all providers passed live availability checks or that all returned records have been indexed.

### Registered connector inventory

| # | Connector | Coverage |
|---:|---|---|
| 1 | URL Reader | User-supplied public URLs, with SSRF protections |
| 2 | Wikipedia | General reference, Arabic/English |
| 3 | OpenAlex | Scholarly works and research metadata |
| 4 | arXiv | Preprints in science, mathematics and computing |
| 5 | Crossref | DOI and publication metadata |
| 6 | Semantic Scholar | Scholarly papers, abstracts and citation metadata |
| 7 | Europe PMC | Biomedical and life-science literature |
| 8 | Wikidata | Structured multilingual entity knowledge |
| 9 | Open Library | Book catalog metadata, not unrestricted full text |
| 10 | Stack Overflow | Developer questions and answers |
| 11 | World Bank Projects | Development project metadata |
| 12 | PubMed | Biomedical publication records through NCBI E-utilities |
| 13 | PubChem | Chemical compound identifiers and properties |
| 14 | ClinicalTrials.gov | Public clinical-study registry |
| 15 | Internet Archive | Catalog metadata; item rights remain item-specific |
| 16 | Library of Congress | Public library and cultural collection records |
| 17 | Hacker News | Public technology-community discussions |
| 18 | GDELT | Global news monitoring and article metadata |
| 19 | GBIF | Biodiversity taxonomy records |
| 20 | iNaturalist | Public biodiversity observations |
| 21 | GitHub Repositories | Public repository discovery and project metadata |

### Integration and boundaries

- Every listed adapter is registered in the runtime allowlist and dispatch path.
- The research planner receives domain-selection guidance for the new connectors.
- Live health probes are defined separately from static registration.
- Unit tests mock each adapter and verify that a selected connector reaches its corresponding search function.
- The per-request evidence cap remains bounded; connector count is not the same as result count.
- Public discussion and news sources are secondary/contextual evidence, not substitutes for official or peer-reviewed sources.
- Catalog metadata does not imply permission to download, reproduce, or train on the underlying item.
- No paid API or required API key was introduced in this expansion.

**Verification status:** source registration and unit-level dispatch coverage are added on the feature branch. Live provider reachability, API terms/rate limits under production traffic, retrieval relevance, citation grounding, and production deployment remain to be measured. A provider is not labelled operational until those checks pass.
