# Yemen AI — CI & E2E Verification Report

- Baseline commit: `70811e39a51c3fffe14b2b2b554e94d17e609bed`
- Merged implementation commit: `b2cd5230929161b168fe9135dd5440fa9229b538`
- Verification branch: `fix/ci-e2e-rag-verification-2026-12-27`
- Implementation merge verification: GitHub Actions run [#375](https://github.com/mghalaosimi-web/yemen-ai/actions/runs/52022245905) — **success**
- Extended verification: GitHub Actions run [#384](https://github.com/mghalaosimi-web/yemen-ai/actions/runs/52026682645) on `main` — **success**
- Final main commit: `517563a023103192949c9de3ef47c81e2c5b7404`
- Latest evidence artifact: `yemen-ai-ci-evidence` (artifact ID `17942003779`)

## Verification status

The implementation was merged to `main` in commit `b2cd5230929161b168fe9135dd5440fa9229b538`. The GitHub Actions run for that commit completed successfully.

| Check | Result | Evidence |
|---|---|---|
| Python compilation | Passed | CI #375 |
| Ruff lint | Passed | CI #375 — “All checks passed!” |
| Security lint | Passed | CI #375 — “All checks passed!” |
| Full Pytest suite | Passed | 337 passed, 5 subtests passed; JUnit XML: 342 tests, 0 failures, 0 errors, 0 skipped |
| Public assistant Playwright E2E | Passed | 19 passed (CI #382) |
| Portal role authorization, API boundaries, private-document isolation, axe scan, keyboard focus and text-spacing/reflow E2E | Passed | 15 passed (CI #382) |
| Docker image build | Passed | CI #382 |
| Test evidence upload | Passed | Artifact `yemen-ai-ci-evidence` |

## Test counts

From the CI job log:
- Pytest: **337 passed**, **5 subtests passed**, **1 warning**, completed in 69.15s.
- JUnit XML summary: **342 tests**, **0 failures**, **0 errors**, **0 skipped**.
- Public assistant Playwright: **19 passed** in 32.66s (CI #382).
- Portal Playwright: **15 passed** in 11.74s (CI #382), including keyboard focus and text-spacing/reflow checks.

The single pytest warning is a Starlette/httpx deprecation warning. The CI log also contains Node.js deprecation warnings for `punycode` and `url.parse()`, plus a GitHub Actions Node.js 20 deprecation notice. None caused the run to fail.

## RAG benchmark

The bilingual RAG benchmark test passed as part of the full Pytest suite. The implementation samples 10 latency measurements for each of 6 golden queries (60 samples), uses a fixed denominator of 3 for Precision@3, and asserts thresholds for Precision@3, Recall@3, MRR, p95 latency, and maximum latency.

The benchmark is now run as a dedicated CI step with stdout retained in the evidence artifact. Latest measured values from CI #384 (main):

| Metric | Measured value |
|---|---:|
| Samples | 60 (10 per query × 6 queries) |
| Precision@3 | **0.333** |
| Recall@3 | **1.000** |
| MRR | **1.000** |
| Mean latency | **1.43 ms** |
| p95 latency (nearest-rank) | **2.42 ms** |
| Maximum latency | **6.59 ms** |

These values describe the fixed local benchmark corpus and ephemeral CI runner only. They are not production latency or concurrent-load measurements.

## Accessibility

The portal E2E job passed its automated axe-core scan on representative authenticated portals using WCAG 2.0 A/AA, WCAG 2.1 A/AA, WCAG 2.2 AA, and best-practice tags. CI #384 also passed keyboard-focus traversal checks and WCAG 1.4.12 text-spacing/reflow stress checks at 640px and 320px viewport widths (200%/400%-equivalent widths from a 1280px baseline).

Automated scanning is not a complete WCAG conformance audit. The following manual checks have **not been attested** in the retained evidence and remain required before claiming full WCAG 2.2 AA conformance:

- Keyboard-only traversal, logical focus order, visible focus, and absence of keyboard traps.
- Screen-reader names, roles, states, headings, landmarks, dialogs, and live regions.
- Zoom/reflow at 200% and 400%, text spacing, and content without two-dimensional scrolling.
- Contrast of text, controls, focus indicators, and states in light and dark themes.
- Touch target sizing and pointer cancellation/alternative input.
- Arabic RTL and English LTR reading order, labels, and form validation.

Manual review status: **Not yet attested**.

## Final disposition

- **Implementation and initial automated CI/E2E verification:** merged to `main`; CI #375 succeeded on the merge commit.
- **Extended verification:** CI #384 succeeded on `main`; latest portal reflow fixes and expanded accessibility E2E coverage were subsequently merged in PR #60.
- **Latest full CI:** [run #406](https://github.com/mghalaosimi-web/yemen-ai/actions/runs/52035812831) succeeded on PR #60 head `ec28cd87282e40eeb90add70574c3dd945834c1a`; PR merge commit is `35a62979e8087f8de017aa5609911379705ddd18`.
- **Latest test results:** Pytest `340 passed, 1 warning, 21 subtests passed`; RAG benchmark `60 samples / 6 queries`, Precision@3 `0.333`, Recall@3 `1.000`, MRR `1.000`, average latency `1.57 ms`, P95 `2.10 ms`, maximum `3.67 ms`; assistant Playwright `19 passed`; portal Playwright `16 passed`; Ruff, security lint, Docker build, and evidence upload succeeded.
- **Responsive/accessibility regression:** the expanded authenticated-portal test now passes keyboard-focus checks, Arabic RTL/English LTR switching, and text-spacing/reflow checks at 640px and 320px for student, training, administration, and developer portals. Dense data tables remain independently horizontally scrollable inside labelled regions.
- **Manual WCAG 2.2 AA review:** outstanding; no human conformance claim is made.

Latest evidence artifact: `yemen-ai-ci-evidence` (artifact ID `17947100117`; retained until 2027-03-27).

This report distinguishes successful automated verification from the remaining human accessibility sign-off. It does not claim complete manual WCAG 2.2 AA conformance.
