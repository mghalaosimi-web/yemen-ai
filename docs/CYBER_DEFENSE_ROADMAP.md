# Cyber Defense Roadmap

## Phase 0 — repository and product audit
Status: initial remote-source audit recorded 2026-12-31; local clone, full test run and runtime verification remain outstanding.
- Confirm official repository, main SHA, PR/Actions state.
- Map existing API, tools, database, UI and tests.
- Threat-model existing endpoints, user isolation, uploads, SSRF and password handling.
- Produce file-level implementation plan before feature work.

## Phase 1 — secure core
- Define typed task/result/policy contracts and audit event model.
- Add explicit task routing and specialist capability registry around existing mentor.
- Add per-user ownership checks and tests to every new read/write path.
- Preserve existing APIs and database; use additive, reversible migrations only when justified.
- Add source provenance and tool-vs-AI result labels.

## Phase 2 — code security
- Start with upload/repository read-only analysis.
- Integrate Semgrep CE, Bandit, Ruff, pip-audit and OSV-Scanner as pinned, isolated jobs.
- Normalize findings (rule ID, severity, file, line, evidence, confidence, remediation).
- Redact secrets from output; never persist secret values.
- Re-scan by immutable commit SHA; no push or patch without explicit approval.

## Phase 3 — threat intelligence
- Add NVD, CISA KEV, MITRE ATT&CK, CWE and FIRST CVSS adapters.
- Cache with source timestamps and expiry; preserve canonical source URLs.
- Distinguish published severity from Yemen AI contextual prioritization.

## Phase 4 — SOC and log analysis
- Extend existing log analyzer with parsers, normalization, timeline and Sigma rule matching.
- Support bounded uploads and safe parsing of untrusted files.
- Build evidence-linked incident reports and false-positive feedback.

## Phase 5 — academy
- Reuse existing modules/labs/progress tables and UI.
- Add curriculum metadata, learning objectives, quizzes and lab linkage incrementally.
- Completion records must be derived from verified activity.

## Phase 6 — isolated cyber range
- Prototype one disposable Juice Shop lab on a separate host/network.
- Implement job policy, scoped approval, live output, timeout, resource caps, cancellation, audit and reset.
- Add WebGoat only after isolation tests pass.
- Do not expose arbitrary shell; expose scenario-specific command profiles.

## Phase 7 — forensics and incident response
- Add read-only parsers for metadata, timelines and approved evidence formats.
- Preserve hashes, acquisition metadata and chain-of-custody events.
- State analytical limitations; no automated claim of legal proof.

## Phase 8 — cloud security
- Begin with offline IaC/config review and least-privilege analysis.
- Add provider integrations only with explicit scopes and secret-handling review.

## Phase 9 — release readiness
- Isolation penetration tests, cross-user authorization tests, abuse tests, performance tests, accessibility and bilingual QA.
- Verify actual production deployment and worker separation.
- Publish limitations, resource quotas, costs and rollback procedure.

## Gate policy
No phase is complete because code exists. Each phase requires passing tests, reviewable evidence, docs and a rollback path. No production deploy, paid service, billing change or infrastructure change without owner approval.
