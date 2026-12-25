# Yemen AI — Operational Hardening Progress

**Date:** 2026-12-26  
**Base:** `main` at `5b5b67171942074ff45982e826ed413a915560a3`  
**Working branch:** `feat/operational-hardening-2026-12-26`  
**Policy:** zero-cost changes only; no production deployment or secret changes from this work session.

This record distinguishes code changes from checks that still need to run. A commit on this branch is not evidence that the application or deployment has passed its tests.

## Changes made on this branch

| Area | Change | Evidence / boundary |
|---|---|---|
| Continuous indexing privacy | Default watcher now scans only repository-managed `knowledge_seed/`; it no longer scans `data/uploads/courses/` and labels those uploads public. | `backend/training/continuous_worker.py` |
| Symlink boundary | Files resolving outside an explicitly watched directory are skipped. | `backend/training/continuous_worker.py` |
| Worker lifecycle | Automatic background indexing is opt-in through `YEMEN_AI_AUTO_TRAIN=true`; default is off. Authenticated manual status/run/start/stop endpoints remain. | `backend/api/training.py` |
| Portal access | Unauthenticated protected-portal requests now redirect to `/login?next=...` rather than the public assistant route. | `app/main.py` |
| HTTP response hardening | Adds `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and a restrictive `Permissions-Policy`; HSTS is emitted only in production when HTTPS is visible to the app/proxy. | `app/main.py` |
| Container health | Docker image now has a health check against `/api/health`, honoring the configured `PORT`. | `Dockerfile` |
| Runtime documentation | README Python badge now matches the Docker base image (Python 3.11). | `README.md` |
| CI static sanity | CI compiles `app/`, `backend/`, and `tests/` before running pytest. | `.github/workflows/ci.yml` |
| Regression tests | Added tests for worker default scope, empty watch lists, symlink escape, explicit opt-in, portal redirect target, and response headers. | `tests/test_continuous_worker_safety.py`, `tests/test_access_gate.py` |

## Important operational boundary

The background worker remains an in-process thread, not a durable queue. Its file modification checkpoints are stored in SQLite and survive process restarts while the SQLite file persists. They are still lost with an ephemeral filesystem reset/redeploy; durable queue semantics, distributed coordination and a shared persistent store remain open work.

The current Render Free deployment uses ephemeral local storage. This branch does not introduce a paid database, paid disk, external broker, or any new service. Consequently, persistent user data, uploaded files, and learned knowledge still require a separately approved zero-cost persistence and backup design before production reliance.

The `knowledge_seed/` directory is treated as repository-managed public knowledge. User uploads and course uploads are intentionally excluded from the automatic public indexer. Private/user-scoped ingestion must use the authenticated ingestion path and its access-control metadata, not this public seed worker.

## Verification status

- [ ] Run full pytest suite on this branch.
- [ ] Run Docker build and verify the container health check and unprivileged runtime.
- [ ] Verify `/api/health` in the deployed environment after an explicitly approved deployment.
- [ ] Test portal redirect and security headers against the running app.
- [ ] Verify Arabic OCR with actual Tesseract Arabic language data in the built image.
- [ ] Verify that user/course uploads never enter public retrieval.
- [ ] Verify worker behavior across process restart and repeated ingestion.
- [ ] Review HSTS behavior behind the actual Render proxy.
- [ ] Run security review for authentication/bootstrap password policy, provider URL validation, session isolation, and secret handling.
- [ ] Add browser E2E coverage and Arabic/English retrieval-quality benchmarks.

## Not changed

- `main` was not modified.
- No production deployment was triggered.
- No Render environment variables or secrets were read or changed.
- No paid service, database, disk, or API was added.
- No claim is made that the branch is production-ready until CI and deployment verification pass.
