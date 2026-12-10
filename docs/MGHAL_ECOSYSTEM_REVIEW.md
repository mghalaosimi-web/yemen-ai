# Yemen AI — Technical Review & Evidence Register

**Review date:** 2026-12-10  
**Owner-approved status:** IN DEVELOPMENT  
**Owner target date:** 2027-10-10 (target only; not a guarantee)  
**Scope:** Static review of README, requirements, Docker files, application entry point, configuration, SQLite initialization, authentication service, intelligence service, RAG service, memory service, and API routers. Documentation-only changes; no application code or data was changed.

## Executive assessment

The repository contains a Python/FastAPI application with a local provider abstraction, document ingestion, a local JSON-backed retrieval store, hybrid lexical/semantic candidate scoring, reranking, memory, graph services, and role-gated API routes.

The source-level version is **10.2.0** in `app/core/version.py`, while the previous README advertised v9.5. This documentation now uses the source version and distinguishes implemented code from verified runtime behavior.

The product remains **IN DEVELOPMENT**. A critical security concern is present in the application bootstrap and password-hashing implementation; this review does not claim production readiness.

## Evidence reviewed

| Area | Evidence | Finding |
|---|---|---|
| Runtime version | `app/core/version.py` | 10.2.0 |
| Python dependencies | `requirements.txt` | FastAPI >=0.115, Uvicorn >=0.30, Pydantic >=2.7; pytest/httpx listed |
| Container runtime | `Dockerfile` | Python 3.13 slim; Uvicorn app entry |
| Application startup | `app/main.py` | SQLite initialization, demo-user bootstrap, intelligence singleton, seed import and API routers |
| Configuration | `app/core/config.py`, `.env.example` | Development secret fallback; production rejects the unchanged development default |
| Authentication | `app/services/auth_service.py` | HMAC-signed tokens; PBKDF2 password hash uses a constant salt |
| Data | `app/data/database.py` | SQLite tables for users, conversations, knowledge, memories, jobs, graph and feedback |
| RAG | `backend/rag/service.py` | Local candidate store, Arabic-aware normalization/expansion, lexical scoring, deduplication and reranking |
| Memory | `backend/services/memory_service.py` | Conversation context, relevance ranking and time decay |
| API routers | `backend/api/intelligence.py`, `training.py`, `models.py`, `graph.py` | Chat, memory, ingestion, model-control, training and graph routes |
| Tests | `requirements.txt`, previous README | pytest is declared; the prior 186-pass claim was not verified |
| Repository CI | Expected workflow path not found in this review | Current CI configuration and run history not established |

## Confirmed findings and issue register

| ID | Evidence | Category | Severity | Status | Impact | Recommended fix | Effort |
|---|---|---|---|---|---|---|---|
| Y-01 | `app/main.py` bootstraps demo users using a hard-coded shared password value | Security | Critical | Verified | If reachable in a deployed environment, predictable bootstrap credentials can permit account takeover | Remove hard-coded shared credentials; provision one-time unique admin credentials from a secure secret channel; disable demo accounts in production; rotate any credentials previously used | 1–2 days |
| Y-02 | `app/services/auth_service.py` uses PBKDF2-HMAC-SHA256 with a constant salt | Security | High | Verified | Identical passwords produce reusable hashes and reduce resistance to offline cracking | Migrate to Argon2id or bcrypt with per-user salts; implement safe hash migration and rate limits | 1–3 days |
| Y-03 | `app/core/config.py` contains a development-only fallback secret; production guard checks only the known fallback value | Security | High | Verified | Weak or misconfigured secrets may persist outside the intended environment | Require a high-entropy secret in production; validate length/entropy and fail closed; add secret rotation procedure | 0.5–1 day |
| Y-04 | `requirements.txt` uses lower-bound version ranges and no lockfile was verified | Supply chain | Medium | Verified | Rebuilds can resolve different dependency versions | Add a reproducible lock/constraints file and automated dependency/security review | 0.5–1 day |
| Y-05 | RAG uses a local JSON-backed store and custom lexical scoring/reranking; no managed vector service is established by inspected code | Architecture / Quality | Medium | Verified | Retrieval scale and semantic quality need measured evidence | Publish a retrieval evaluation set, recall/precision metrics, latency profile and scaling limits before selecting infrastructure | 2–5 days |
| Y-06 | Session and memory endpoints accept a session identifier; route-level role checks exist, but object ownership/isolation across users was not fully verified | Security | High | Potential | Cross-user session access could expose conversation or memory data if ownership is not enforced in all call paths | Add user-bound session ownership checks and cross-user authorization tests | 1–3 days |
| Y-07 | Previous README stated 186 passing tests; no corresponding run was executed during this review | QA / Docs | Medium | Verified documentation gap | Readers may treat a stale/unverified count as current quality evidence | Remove static pass-count badge until CI artifacts prove the count for a specific commit | 0.5 day |
| Y-08 | README previously exposed demo login details | Security / Docs | High | Verified documentation exposure | Public documentation can facilitate access attempts against deployments using unchanged demo accounts | Remove all default passwords from docs; rotate any deployed demo credentials and remediate bootstrap code | Immediate + 1–2 days |

## RAG and knowledge workflow

The inspected RAG service:
1. Normalizes Arabic query text.
2. Expands queries using local reasoning and semantic expansion helpers.
3. Filters local store candidates by metadata.
4. Merges candidate results with lexical token scoring.
5. Computes evidence scores and provenance metadata.
6. Deduplicates candidates.
7. Applies a second-stage reranker and minimum-score threshold.

This is a real source-level retrieval pipeline. The code inspected does not establish a production-grade external embedding/vector database or prove retrieval accuracy. Evaluation data and benchmark results are still required.

## Memory and context

The memory service loads conversation history and recent memories, calculates a 72-hour half-life decay score, ranks memories by effective importance, and records selected stable user statements. The SQLite schema includes conversation, memory, feedback and knowledge tables. Session isolation and user-level data ownership require additional security tests.

## Bilingual support

Arabic normalization, semantic expansion and language-policy components are imported by the intelligence service. This demonstrates Arabic-oriented processing in source. Complete Arabic/English UI parity, answer quality, document OCR quality, and locale-specific behavior remain acceptance-test items.

## Roadmap and release gates

1. **Security baseline:** remove shared bootstrap credentials, migrate password hashes, enforce production secret validation, and test role/session isolation.
2. **Retrieval evaluation:** create Arabic and English test corpora, source-grounding checks, retrieval metrics and latency baselines.
3. **Document pipeline:** validate PDF/DOCX ingestion, OCR behavior, file limits, malformed files and resource exhaustion handling.
4. **Memory controls:** session ownership, retention, export/delete behavior and memory correctness.
5. **Deployment:** dependency lock, hardened container, persistent data, backups, restore drills, observability and controlled provider configuration.
6. **Release candidate:** full CI, security assessment, load tests, operational runbook and owner acceptance.

The owner target of **2027-10-10** remains a planning date. The roadmap is proposed sequencing, not a promise of delivery.

## What was not verified

- No pytest run, coverage report, or current CI run was executed.
- No local Ollama model or remote OpenAI-compatible endpoint was contacted.
- No RAG precision/recall benchmark was run.
- No production deployment, concurrency, load or recovery test was performed.
- No complete scan of every route's user/session ownership was completed.
- No real multi-user security test was performed.

## Required security action before public production

The shared demo-account bootstrap and constant-salt password hashing are confirmed code findings. They are not fixed by this documentation PR. Do not treat a README update as remediation. A separate code change, credential rotation, migration, and security regression suite are required.
