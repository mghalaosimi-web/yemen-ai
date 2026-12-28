# Yemen AI — Frontend UX and Authentication E2E Report

**Date:** 2026-12-28  
**Repository:** `mghalaosimi-web/yemen-ai`  
**Base:** `main` at `13e6dec4ef1cc718af3c5cd477e41da13f3458ff`  
**Branch:** `feat/frontend-auth-ux-e2e-2026-12-28`  
**Branch HEAD at report creation:** `010c9cccc3984f66702ba87a71659687ca45cdca`

## Scope completed

- Aligned `reference/yemen-ai.html` with the production authentication implementation in `app/templates/yemen-ai-production-auth.js`. The canonical reference no longer falls back to a fake local-only sign-in / simulated email-OTP flow.
- Converted the dynamic sign-in / registration controls into a semantic HTML form. Enter-key submission now uses the form submit event; labels are explicitly associated with their inputs.
- Removed the hidden duplicate username field from registration mode, avoiding a duplicate/inactive control and keeping one username input in the active registration form.
- Kept the registration rules consistent with merged PR #79: username length/character checks, minimum password length, confirmation match, lowercased registration username, API-backed duplicate rejection, and disabled submit while a request is in flight.
- Added focus recovery to the first invalid field and mode-specific progress copy for sign-in versus account creation.
- Added a Playwright journey that starts a dedicated server process with a temporary SQLite database path. It does not use production credentials, production cookies, or production data.

## PR #79 consistency review

PR #79 is merged into `main` as merge commit `13e6dec4ef1cc718af3c5cd477e41da13f3458ff`.

The frontend now follows the backend contract established by that PR:

- Registration sends the canonical lowercase username.
- Case-variant duplicate registration is surfaced from the API as an error; the frontend does not pretend it succeeded.
- Sign-in preserves the user's typed casing, relying on the backend's case-insensitive lookup.
- Password confirmation and duplicate-submit prevention are enforced before/during the request.
- Email verification and password recovery remain explicitly unavailable because no corresponding API flow is present. No fake verification code or recovery success is presented.

PR: https://github.com/mghalaosimi-web/yemen-ai/pull/79

## Playwright coverage added

Integrated into `e2e/test_public_chat_playwright.py` so the existing public-assistant CI command executes it.

The new test uses the real registration and login endpoints against an isolated temporary SQLite database and checks:

1. Invalid username is rejected in the UI before an API request.
2. Mismatched password confirmation is rejected before an API request.
3. A valid account is created through the real API.
4. Two rapid submit attempts produce only one registration request.
5. A second registration using a case-variant username is rejected by the API.
6. Login succeeds using a case-variant form of the stored username.
7. The authenticated account view is available after registration and login.
8. The browser runs at a narrow mobile viewport and reports no uncaught page errors.

Existing E2E coverage in `e2e/test_public_chat_playwright.py` already exercises the canonical template, real chat request integration, mode selection and unavailable modes, file upload, visible API failures, voice transcription behavior, supported viewport widths, RTL/LTR and theme switching, authentication endpoint wiring, Google/recovery unavailable states, conversation deletion, PWA behavior, and rich Markdown rendering.

Existing portal E2E coverage in `e2e/test_portals_e2e.py` includes role isolation, responsive overflow, keyboard focus/text spacing, RTL/LTR reflow, and automated axe checks for WCAG 2.2 AA.

## Validation status and limitations

- GitHub comparison confirms this branch is **8 commits ahead and 0 commits behind at the initial report commit** `main`.
- The branch diff contains four files:
  - `app/templates/yemen-ai-production-auth.js`
  - `reference/yemen-ai.html`
  - `e2e/test_public_chat_playwright.py`
  - `docs/FRONTEND_UX_AUTH_E2E_REPORT_2026-12-28.md`
- Local Playwright execution was **not completed in the authoring environment** because it could not resolve `github.com` for a repository clone. This limitation is superseded for branch validation by the successful GitHub Actions run documented below; do not describe the tests as locally passing.
- No manual screen-reader session, real-device test, or full visual audit at every viewport was performed in this run. Existing automated axe and responsive E2E tests provide regression coverage but do not replace manual accessibility verification.
- No backend, API, database source, CI, Docker, workflow, secret, hosting, or production-data files were modified.
- No merge or deployment was performed.

## Commit evidence

- Authentication form semantics / keyboard submit: `d236b8b029734cf8425569b7900cc3edda27f1d9`
- Canonical reference alignment: `63aa6763e1438ff26ec1665eefc4aeba9385103f`
- Isolated real-API Playwright journey: `635ff6ff3a2e4c981219cd3f763766073467962c`
- Validation focus recovery: `5467400167400d74b8588f28ac9760ad22cd6a7c`
- Reference alignment follow-up: `a2f3385d4ec8511df379b0d21e38baa3d01e1ba0`
- Playwright request assertions: `3a23bcb01b0e97eafca61287188d1b04305a3c83`
- Deterministic navigation waits: `010c9cccc3984f66702ba87a71659687ca45cdca`


## Pull-request CI validation — 2026-12-28

The branch HEAD `07f7e85f6644ed2e86065abf9d239e99d1fec3ad` was validated by GitHub Actions workflow run **#582** (run ID `52328447697`), triggered for the pull request. The workflow completed with conclusion **success**.

Evidence from the workflow job log:

- Python test suite: **378 passed, 43 skipped, 21 subtests passed**, zero failures, in 38.12 seconds. The skipped cases include tests requiring explicitly enabled external credentials or legacy integrations; CI did not invoke paid external model APIs.
- Bilingual RAG benchmark: **1 passed**; 60 samples / 6 queries, Precision@3 0.333, Recall@3 1.000, MRR 1.000, average latency 2.20 ms, P95 2.54 ms.
- Public assistant Playwright E2E: **24 passed** in 48.72 seconds. This includes the newly added real registration/login journey using the temporary SQLite test database.
- Portal authorization, isolation and accessibility Playwright E2E: **16 passed** in 15.87 seconds.
- Docker image build: **completed successfully**.
- Ruff lint, security lint, and dependency vulnerability audit: completed successfully.
- Workflow artifact `yemen-ai-ci-evidence` (artifact ID `18064956492`) contains `pytest-results.xml` and `rag-benchmark.txt`; SHA-256: `ac155f0ca41090056191fdd064f315594c55f936f000a8b06dbd582e679498e0`.

Links:
- Workflow: https://github.com/mghalaosimi-web/yemen-ai/actions/runs/52328447697
- Artifact: https://github.com/mghalaosimi-web/yemen-ai/actions/runs/52328447697/artifacts/18064956492
- Validated HEAD: https://github.com/mghalaosimi-web/yemen-ai/commit/07f7e85f6644ed2e86065abf9d239e99d1fec3ad

A fresh comparison against `main` at `13e6dec4ef1cc718af3c5cd477e41da13f3458ff` reports **13 commits ahead, 0 behind**. No PR review submissions or inline review threads were present at the time of this check.

The automated axe checks are part of the portal E2E run; this is not a substitute for manual screen-reader and real-device validation. The 43 skipped tests remain explicit limitations and should not be represented as passing.
