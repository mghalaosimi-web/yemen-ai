# Yemen AI — CI & E2E Verification Report

- Baseline commit: `70811e39a51c3fffe14b2b2b554e94d17e609bed`
- Verification branch: `fix/ci-e2e-rag-verification-2026-12-27`
- Scope: portal role authorization, private-document isolation, WCAG automation, bilingual RAG metrics, full Pytest, Playwright, and Docker image build.

## Verification status

This report is committed as a verification template. **Do not mark the task complete until the GitHub Actions run for the final branch commit is completed with conclusion `success`.** Populate the measured values below from that run; never infer them from the baseline run.

| Check | Result | Evidence |
|---|---|---|
| Full Pytest | Pending final CI | JUnit artifact `pytest-results.xml` |
| Public assistant Playwright E2E | Pending final CI | GitHub Actions job |
| Portal role matrix (admin/developer/trainer/user) | Pending final CI | GitHub Actions job |
| Portal API authorization boundaries | Pending final CI | GitHub Actions job |
| Private-document owner isolation | Pending final CI | Pytest benchmark suite |
| axe-core WCAG 2.2 AA scan | Pending final CI | Portal E2E job output |
| Docker build | Pending final CI | Docker Build job |

## Test counts

- Passed: Pending final CI
- Failed: Pending final CI
- Skipped: Pending final CI
- Errors: Pending final CI

## RAG benchmark

The benchmark now runs 10 latency samples for each of 6 bilingual golden queries (60 samples total). Precision@3 uses the fixed denominator (k=3); Recall@3, MRR, mean latency, nearest-rank p95 latency, and max latency are printed in the test output.

- Precision@3: Pending final CI
- Recall@3: Pending final CI
- MRR: Pending final CI
- Mean latency: Pending final CI
- p95 latency (60 samples): Pending final CI
- Max latency: Pending final CI

## Accessibility — manual review

Automated axe-core scanning is included for representative authenticated portals and uses WCAG 2.0 A/AA, WCAG 2.1 A/AA, WCAG 2.2 AA, and best-practice tags. This is not a substitute for a human WCAG conformance audit.

Manual review items to execute and record before claiming WCAG 2.2 AA conformance:

- Keyboard-only traversal, logical focus order, visible focus, and no keyboard traps.
- Screen-reader names, roles, states, headings, landmarks, dialogs, and live regions.
- Zoom/reflow at 200% and 400%, text spacing, and content without two-dimensional scrolling.
- Contrast of text, controls, focus indicators, and states in light and dark themes.
- Touch target sizing and pointer cancellation/alternative input.
- Arabic RTL and English LTR reading order, labels, and form validation.

Manual review status: **Not yet attested**.

## Known constraints

- The baseline workflow run #351 completed successfully, but it did not execute `e2e/test_portals_e2e.py`; that success is not evidence for this new test coverage.
- No merge to `main` is authorized by this task until all final-commit checks pass and the manual accessibility review is recorded.
