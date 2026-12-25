# Yemen AI — Cross-Plan Implementation Status

**Snapshot date:** 2026-12-26  
**Main baseline reviewed:** `5b5b67171942074ff45982e826ed413a915560a3`  
**Working branch:** `feat/operational-hardening-2026-12-26`  
**Current branch head at this snapshot:** `1a87ab8e0b4a32b4a8bf972380baef5b4b22a3a6`  
**Pull request:** [#12](https://github.com/mghalaosimi-web/yemen-ai/pull/12)  
**Cost constraint:** no paid services or new billing dependencies introduced.

This document is the cross-plan status index. It separates source-code presence, automated test evidence, and live production verification. A feature is not considered production-verified merely because a module or plan exists.

## Work completed in this execution branch

- Restricted the default continuous indexer to repository-managed `knowledge_seed/`; uploaded course directories are excluded from its public ingestion scope.
- Added an explicit symlink containment check for files found beneath configured watch roots.
- Changed automatic worker startup to opt-in using `YEMEN_AI_AUTO_TRAIN=true`; authenticated manual controls remain.
- Corrected protected portal redirects to `/login?next=...`.
- Added baseline security response headers and conditional HSTS for production HTTPS.
- Added a Docker health check using the configured `PORT` and changed the container runtime to an unprivileged `yemenai` user.
- Added Python source compilation to CI before pytest.
- Added regression tests for indexing scope, symlink escape, opt-in worker startup, login redirect and headers.
- Added `scripts/sqlite_backup.py`: online SQLite backup, integrity check, SHA-256 sidecar, restricted local file permissions, and verification command.
- Added a process-local circuit breaker for hybrid cloud-provider calls. It opens immediately on HTTP 429, honors numeric/date `Retry-After` values, and falls back to the local provider while the cloud circuit is open.
- Corrected the README runtime badge to match the Python 3.11 Docker image.

## Cross-plan status

| Plan / domain | Status at this snapshot | What is evidenced | Remaining work |
|---|---|---|---|
| AI Core & orchestration | Foundation present; not complete | Local reasoning/RAG/orchestration modules and provider abstraction exist. | End-to-end quality benchmark, timeout/cancellation behavior, and grounded-answer evaluation. |
| Model/provider lifecycle | Partial | Provider selection, configuration API, hot reload, and basic provider validation exist. | Persistent/distributed quota accounting, broader provider error classification, bounded retries/timeouts, provider health contracts, and free-tier usage tests. |
| QA & testing | Partial; CI baseline improved | Prior PR head `97488b8` completed compile + pytest successfully in Actions run #96. | Run latest head CI after backup additions; add Playwright, coverage threshold, dependency/security scanning, Docker build and bilingual golden-set evaluation. |
| Security & identity | Core controls exist; review remains | PBKDF2 salted passwords, token revocation, role gates, scoped memory/documents, provider URL checks, SSRF checks in source fetching. | Review URL validation/DNS behavior for model providers, rate-limit persistence, bootstrap-admin policy, secret rotation and multi-process revocation. |
| Knowledge management / RAG | Partial | Seed import, scoped retrieval, source metadata and evidence IDs exist. | Durable vector/source storage, restart-safe ingestion idempotency, deletion propagation and multi-user isolation tests across every retrieval path. |
| Source intelligence | Core implementation present; production quality unverified | Registry, provenance, lifecycle, evidence, connector adapters, claim grounding and retrieval modes exist in source/tests. | Live connector checks, DNS-rebinding/concurrency review, evidence-quality benchmark, source review governance and production telemetry. |
| Developer platform / Python tools | Core tools present; runtime coverage incomplete | Bounded record analysis, chart generation and image OCR functions are implemented. | Verify each advertised tool against installed optional dependencies; add contract tests, resource limits and safe error reporting. |
| Infrastructure & operations | Partial | Python 3.11 alignment, OCR system packages already present in Dockerfile, health endpoint, Docker health check, unprivileged container user, local SQLite backup/verification utility. | Persistent remote storage is unresolved on Render Free; test restore drills, Docker build, non-root runtime, pinned dependency lock and deployment rollback. |
| UI/UX | Not fully verified | Static portals and assistant UI exist. | Playwright coverage for Arabic RTL/English LTR, light/dark, 320–1440px, keyboard and WCAG 2.2 AA. |

## CI evidence and current status

- GitHub Actions run #96 for earlier PR head `97488b8fe80503afd2f03c625a22d667e2c4380e` completed successfully, including dependency installation, Python compilation and the full pytest command.
- The backup utility and its tests were added after that successful run. A new CI run was queued for head `1a87ab8e0b4a32b4a8bf972380baef5b4b22a3a6`; its result must be checked before treating the latest branch as green.
- No Docker image build or deployment is claimed by the pytest result.
- No live production deployment or secret change was performed by this branch.

## Critical operational boundaries

1. The continuous worker remains an in-process thread, but indexed-file checkpoints are now stored in SQLite and survive a process restart while that database file persists. This is not a durable job queue, and Render Free redeploys/ephemeral filesystem resets can still remove the database and its checkpoints.
2. The public seed worker now deliberately excludes user/course uploads. Private ingestion must remain behind authenticated, owner-scoped ingestion paths.
3. The SQLite backup utility writes a local backup and checksum. It does not make Render Free storage persistent; backups must be copied off the ephemeral instance by an operator or stored on an already-approved durable destination.
4. No new paid storage, database, broker, API plan, or card requirement has been introduced.
5. The system is not an LLM trained from scratch. Continuous indexing is knowledge ingestion/RAG, not model-weight training or fine-tuning.

## Release gate

Do not merge or deploy this branch until the latest CI run passes and the PR diff has been reviewed. Do not claim production readiness until Docker build/health, upload privacy, backup restore, provider fallback, and browser E2E checks are completed against a controlled environment.
