# Yemen AI — CI & E2E Verification Report

- Baseline commit: `70811e39a51c3fffe14b2b2b554e94d17e609bed`
- Merged implementation commit: `b2cd5230929161b168fe9135dd5440fa9229b538`
- Verification branch: `fix/ci-e2e-rag-verification-2026-12-27`
- Final verification: GitHub Actions run [#375](https://github.com/mghalaosimi-web/yemen-ai/actions/runs/52022245905)
- Run conclusion: **success**
- Evidence artifact: `yemen-ai-ci-evidence` (artifact ID `17940944061`)

## Verification status

The implementation was merged to `main` in commit `b2cd5230929161b168fe9135dd5440fa9229b538`. The GitHub Actions run for that commit completed successfully.

| Check | Result | Evidence |
|---|---|---|
| Python compilation | Passed | CI #375 |
| Ruff lint | Passed | CI #375 — “All checks passed!” |
| Security lint | Passed | CI #375 — “All checks passed!” |
| Full Pytest suite | Passed | 337 passed, 5 subtests passed; JUnit XML: 342 tests, 0 failures, 0 errors, 0 skipped |
| Public assistant Playwright E2E | Passed | 19 passed |
| Portal role authorization, API boundaries, private-document isolation and automated accessibility E2E | Passed | 14 passed |
| Docker image build | Passed | CI #375 |
| Test evidence upload | Passed | Artifact `yemen-ai-ci-evidence` |

## Test counts

From the CI job log:
- Pytest: **337 passed**, **5 subtests passed**, **1 warning**, completed in 69.15s.
- JUnit XML summary: **342 tests**, **0 failures**, **0 errors**, **0 skipped**.
- Public assistant Playwright: **19 passed** in 33.24s.
- Portal Playwright: **14 passed** in 13.20s.

The single pytest warning is a Starlette/httpx deprecation warning. The CI log also contains Node.js deprecation warnings for `punycode` and `url.parse()`, plus a GitHub Actions Node.js 20 deprecation notice. None caused the run to fail.

## RAG benchmark

The bilingual RAG benchmark test passed as part of the full Pytest suite. The implementation samples 10 latency measurements for each of 6 golden queries (60 samples), uses a fixed denominator of 3 for Precision@3, and asserts thresholds for Precision@3, Recall@3, MRR, p95 latency, and maximum latency.

**Numeric benchmark values are not available in the retained CI evidence.** The uploaded JUnit artifact records the benchmark test as passed but does not include captured stdout, and the available workflow log does not expose the printed metric line. Therefore, do not infer or publish Precision@3, Recall@3, MRR, mean latency, p95, or max latency values from the passing test status.

## Accessibility

The portal E2E job passed its automated axe-core scan on representative authenticated portals using WCAG 2.0 A/AA, WCAG 2.1 A/AA, WCAG 2.2 AA, and best-practice tags.

Automated scanning is not a complete WCAG conformance audit. The following manual checks have **not been attested** in the retained evidence and remain required before claiming full WCAG 2.2 AA conformance:

- Keyboard-only traversal, logical focus order, visible focus, and absence of keyboard traps.
- Screen-reader names, roles, states, headings, landmarks, dialogs, and live regions.
- Zoom/reflow at 200% and 400%, text spacing, and content without two-dimensional scrolling.
- Contrast of text, controls, focus indicators, and states in light and dark themes.
- Touch target sizing and pointer cancellation/alternative input.
- Arabic RTL and English LTR reading order, labels, and form validation.

Manual review status: **Not yet attested**.

## Final disposition

- **Code and automated CI/E2E verification:** merged to `main`; CI #375 succeeded on the merge commit.
- **RAG benchmark execution:** passed; numeric measurements were not retained in the available evidence.
- **Manual WCAG 2.2 AA review:** outstanding; no human conformance claim is made.

The earlier pre-merge/pending template language has been replaced with the verified post-merge state. This report does not claim complete manual accessibility sign-off.
