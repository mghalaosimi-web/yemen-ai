# Platform, CI and delivery audit — 2026-12-28

## Scope and evidence

Audited the repository's delivery layer after PR #79 was merged. The merge commit is
`13e6dec4ef1cc718af3c5cd477e41da13f3458ff`. The CI run for that exact push commit
was run #576 (ID `52319453267`) and reported `completed / success`. Its recorded
steps all succeeded: compile, Ruff lint, Ruff security lint, pip-audit gate, full
pytest, bilingual RAG benchmark, Playwright public assistant, portal authorization /
isolation / accessibility E2E, Docker build and artifact upload.

Sources: [PR #79](https://github.com/mghalaosimi-web/yemen-ai/pull/79) and
[CI run #576](https://github.com/mghalaosimi-web/yemen-ai/actions/runs/52319453267).

## Changes in this audit

- Added a root `.dockerignore` to keep Git metadata, CI/test files, local Python
  environments/caches, workstation runtime data, SQLite files, logs and local
  environment files out of the image build context. `.env.example` remains allowed.
- Tightened the Docker health check: an HTTP response alone is no longer treated as
  healthy; the JSON response must contain `status: ok`, matching the existing
  repository smoke-test contract.
- Changed the container command to `exec uvicorn` so the server becomes PID 1 and
  receives container stop signals directly.
- Restricted the workflow token to `contents: read` and disabled persisted checkout
  credentials. No deploy, registry push, secret, Render or DNS operation was added.

## Findings retained as explicit follow-up work

1. **Build reproducibility is not yet guaranteed.** The Docker base is the moving
   `python:3.11-slim` tag; apt packages are resolved from live repositories; Python
   requirements use lower-bound ranges rather than a complete hash-locked runtime
   lock. Pinning an image digest and introducing a tested lock/snapshot requires
   verifying the target platform and rebuilding the full native dependency stack;
   this audit did not guess those values.
2. **Image size was not measured in the initial run.** This PR adds a CI step that
   records the built image's Docker-reported virtual size in bytes and layer count
   in `docker-image-metrics.txt` within the test-evidence artifact. These are
   runner measurements, not registry-compressed download sizes.
3. **Optional dependency audit coverage was missing and is now addressed in this PR.**
   `scripts/pip_audit_gate.py` audits runtime + E2E requirements and each optional
   automation, geospatial and media profile independently. Independent resolution
   avoids artificial conflicts between intentionally separate profiles. All
   findings remain blocking except the pre-existing, narrowly scoped, time-limited
   Pillow advisory exception. Regression tests cover the exception boundary,
   expiry, malformed reports and profile inclusion.
4. **GitHub Actions are now pinned to verified release commit SHAs.** The workflow
   pins checkout v4.2.2, setup-python v5.6.0 and upload-artifact v4.6.2. Each SHA
   was resolved from the corresponding upstream Git tag reference rather than guessed.
5. **CI is not enforced by branch protection.** The GitHub branch metadata reported
   `main.protected=false`; therefore a green workflow is not evidence that GitHub
   blocks merges when checks fail. Enabling repository rules was outside this
   requested code-only scope.
6. **Secret scanning is not a CI gate.** This audit did not run a complete historical
   secret scan or inspect repository secrets. The new ignore rules prevent local
   `.env` files entering future Docker contexts, but do not remove secrets already
   committed or rotate credentials.
7. **Readiness is process/API-level only.** The container health check validates the
   existing `/api/health` contract. It does not prove that external providers,
   model APIs, or every optional integration is ready.

## Validation status for this branch

The post-PR-79 baseline and initial hardening run are measured from GitHub Actions.
The optional-profile audit gate, its regression tests and Docker image metrics need
the latest pull-request CI run for execution evidence. No local Docker daemon or
local repository checkout was used; no local image size or local build duration is
claimed.

No production environment, secrets, DNS, paid resources, or application/backend/
frontend source files were changed. No deployment or merge was performed.
