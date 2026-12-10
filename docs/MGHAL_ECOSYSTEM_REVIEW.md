# Yemen AI — Technical Review & Evidence Register

**Review date:** 2026-12-10  
**Product status:** IN DEVELOPMENT  
**Target delivery date:** 2027-10-10  
**Documentation status:** READY FOR PUBLICATION  
**Scope:** Documentation-only review of repository architecture, implementation areas and release planning. No application code, database, migrations, secrets, environment variables or deployment configuration were changed.

## Executive assessment

Yemen AI is an AI platform under active development. The target date of **2027-10-10** is a project planning target, not a guarantee of delivery or a statement that the product is already complete.

The repository contains a Python/FastAPI application with a local provider abstraction, document ingestion, a local JSON-backed retrieval store, hybrid lexical/semantic candidate scoring, reranking, memory, graph services and role-gated API routes.

The source-level version is **10.2.0** in `app/core/version.py`.

## Evidence reviewed

| Area | Repository evidence | Finding |
|---|---|---|
| Runtime version | `app/core/version.py` | 10.2.0 |
| Python dependencies | `requirements.txt` | FastAPI, Uvicorn, Pydantic, pytest and httpx declared |
| Container runtime | `Dockerfile` | Python 3.13 slim; Uvicorn entry point |
| Application startup | `app/main.py` | SQLite initialization, demo-user bootstrap, intelligence singleton, seed import and routers |
| Configuration | `app/core/config.py`, `.env.example` | Development fallback secret; production validation |
| Authentication | `app/services/auth_service.py` | HMAC-signed tokens; PBKDF2 password hash implementation |
| Data | `app/data/database.py` | SQLite tables for users, conversations, knowledge, memories, jobs, graph and feedback |
| RAG | `backend/rag/service.py` | Local candidate store, Arabic-aware normalization/expansion, lexical scoring, deduplication and reranking |
| Memory | `backend/services/memory_service.py` | Conversation context, relevance ranking and time decay |
| API routers | `backend/api/intelligence.py`, `training.py`, `models.py`, `graph.py` | Chat, memory, ingestion, model-control, training and graph routes |
| Tests | `requirements.txt`, README | pytest declared; historical 186-test claim is not treated as a current run result |

## Implementation classification

- FastAPI application and API router structure — implemented in source.
- Local provider abstraction — implemented in source.
- Document ingestion and local retrieval store — implemented in source.
- Hybrid lexical/semantic retrieval and reranking — implemented in source.
- Conversation memory and graph services — implemented in source.
- Arabic-oriented normalization and query expansion — implemented in source.
- Production retrieval quality, model integrations and bilingual acceptance — require evaluation and integration testing.

## Confirmed findings and issue register

| ID | Evidence | Category | Severity | Classification | Required action |
|---|---|---|---|---|---|
| Y-01 | `app/main.py` bootstraps demo users using a hard-coded shared password value | Security | Critical | Verified | Remove shared credentials, provision unique admin credentials securely, disable demo accounts in production and rotate previously used credentials |
| Y-02 | `app/services/auth_service.py` uses PBKDF2-HMAC-SHA256 with a constant salt | Security | High | Verified | Migrate to Argon2id or bcrypt with per-user salts and safe hash migration |
| Y-03 | `app/core/config.py` contains a development fallback secret | Security | High | Verified | Require a high-entropy production secret and fail closed on invalid configuration |
| Y-04 | Dependency ranges use lower bounds and no lockfile was verified | Supply chain | Medium | Verified | Add reproducible dependency locking and automated dependency review |
| Y-05 | RAG uses a local JSON-backed store and custom lexical scoring/reranking | Architecture / Quality | Medium | Verified | Build Arabic/English retrieval evaluation and measure recall, precision and latency |
| Y-06 | Session ownership/isolation across all user-facing paths is not fully established | Security | High | Potential | Add user-bound ownership checks and cross-user authorization tests |
| Y-07 | README previously stated 186 passing tests without a matching current run | QA / Docs | Medium | Documentation gap | Publish a count only with a reproducible CI result tied to a commit |
| Y-08 | Previous README exposed demo login details | Security / Docs | High | Verified | Keep credentials out of public docs; rotate deployed demo credentials and remediate bootstrap code |

## RAG and knowledge workflow

The inspected retrieval service:
1. Normalizes Arabic query text.
2. Expands queries using local helpers.
3. Filters local candidates by metadata.
4. Merges candidate results with lexical token scoring.
5. Computes evidence scores and provenance metadata.
6. Deduplicates candidates.
7. Applies reranking and a minimum-score threshold.

This establishes a source-level retrieval pipeline. Retrieval accuracy and production-grade vector search are not claimed without evaluation evidence.

## Memory and context

The memory service loads conversation history and recent memories, calculates a 72-hour half-life decay score, ranks memories by effective importance, and records selected stable user statements. Session ownership, retention, export and deletion controls remain release acceptance areas.

## Arabic and English support

Arabic normalization and semantic expansion components are present in source. Full Arabic/English UI parity, answer quality, OCR quality and locale-specific behavior must be measured through a defined bilingual acceptance suite.

## Roadmap to the target date

| Phase | Target window | Deliverable |
|---|---|---|
| Security baseline | Q1 2027 | Remove demo credentials, modernize password hashing, validate secrets and enforce session ownership |
| Retrieval evaluation | Q1–Q2 2027 | Arabic/English benchmark corpus, source-grounding checks and latency baselines |
| Document pipeline | Q2 2027 | PDF/DOCX/OCR validation, file limits and malformed-file/resource-exhaustion tests |
| Memory and privacy | Q2–Q3 2027 | Retention, export/delete, ownership and memory-correctness controls |
| Deployment readiness | Q3 2027 | Dependency lock, hardened container, persistent storage, backup/restore and observability |
| Release candidate | By 2027-10-10 target | Full CI, security assessment, load tests, operational runbook and owner acceptance |

The target date remains a planning target and will be revised if technical acceptance gates require it.

## Verification boundary

The documentation does not assert a current pytest pass count, coverage percentage, RAG benchmark, production deployment, external provider connectivity, load test or multi-user security test unless supported by a committed test report.

## Owner declaration and responsibility

I, **Mohammed Ghaleb Alaosimi**, approve this project description, development status and target date as the current project record, and accept responsibility for the owner-level project declarations published here. This documentation package is ready for publication. Yemen AI itself remains **IN DEVELOPMENT**; the target date is not a completion guarantee.

---

**Part of the M.GH.AL Ecosystem**  
Developed and maintained under the M.GH.AL technology ecosystem by Mohammed Ghaleb Alaosimi.
