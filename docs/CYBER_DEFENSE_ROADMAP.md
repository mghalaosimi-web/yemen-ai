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


## Practical cases, command books and scenario curriculum (cross-cutting requirement)

Every PRACTICE/ANALYZE/DEFEND capability must ship with at least one end-to-end case, not just a tool card or chatbot prompt. Each case definition must include: case ID/version, difficulty, prerequisites, authorized target profile, setup/reset, learning outcomes, exact command steps, expected evidence (not fabricated output), verification checks, remediation, cleanup, hints, scoring and report template.

### Initial case catalogue

| Case | Track | Real work performed | Required evidence |
|---|---|---|---|
| WEB-001 Security headers review | Beginner / DEFEND | Inspect a deliberately configured local training web app with a bounded passive profile | Captured response headers, missing-control findings, re-check |
| WEB-002 Guided SQL injection | Intermediate / PRACTICE | Reproduce a lesson only in the user's assigned Juice Shop lab using the scenario runner | Scenario steps, lab response, explanation and safe remediation |
| WEB-003 Guided XSS | Intermediate / PRACTICE | Execute the approved training challenge in the isolated lab | Input/output evidence, context analysis, remediation and retest |
| LNX-001 Linux permissions | Beginner / LEARN | Run read-only permission and ownership commands inside a disposable Linux lab | Actual command output, least-privilege recommendation, verification |
| SOC-001 Brute-force detection | Beginner / ANALYZE | Parse synthetic auth logs and run a Sigma rule against the sample events | Timeline, matched events, false-positive discussion |
| CODE-001 Python SAST | Intermediate / ANALYZE | Run pinned Bandit/Ruff profiles against an uploaded or selected source snapshot | Tool versions, rule IDs, file/line evidence and remediation |
| DEP-001 Dependency exposure | Intermediate / DEFEND | Run pip-audit/OSV-Scanner with controlled advisory access | Package/version/advisory references and upgrade verification |
| IR-001 Incident timeline | Intermediate / DEFEND | Build a timeline from provided synthetic logs and evidence metadata | Hashes, timestamps, event sequence and uncertainty notes |

### Delivery sequence
1. Publish the case schema and scenario registry; all command profiles are named and versioned, never user-supplied shell strings.
2. Build the first disposable Juice Shop lab on a separate execution host. Demonstrate one complete guided case, real command output, scoped authorization, cancellation, audit and reset.
3. Add offline Linux/log/SAST cases that can run without a network target.
4. Add WebGoat and additional Red/Purple/Blue Team exercises only after the first lab passes isolation and abuse tests.
5. Add case authoring/review workflow so new scenarios are tested, versioned and signed off before publication.

A command book may expose safe, concrete commands (for example `bandit -r ./sample-app -f json`, `ruff check ./sample-app`, `pip-audit -r requirements.txt`, `stat ./training-file`, `find ./training-root -maxdepth 2 -type f -printf '%M %u:%g %p\\n'`, and `grep -E 'Failed password|authentication failure' ./fixtures/auth.log`) only with a defined lab working directory and bounded input. Network-active commands must be generated from a fixed scenario profile and target assigned by the lab broker; never accept an arbitrary host/URL/port or arbitrary shell command from the model or user.

### Runtime delivery gates
- Scenario registry and command profiles are code-reviewed and immutable per run.
- Executor runs outside the web/API process on disposable workers; no Docker socket, host mounts, platform secrets, app DB credentials or production network.
- Default-deny egress, explicit lab-only network allowlist, per-run authorization, hard quotas, out-of-band kill and verified teardown.
- Stream genuine output; persist redacted output and a digest; record tool/image versions and exit status.
- A scenario is not marked available until an end-to-end integration test proves execution against a disposable target. No mock output presented as a real result.
\n### Implementation progress — offline executor foundation\n- Added a scenario registry and authenticated API for three offline cases: Python SAST, Linux permissions and synthetic authentication-log detection.\n- Added a separate non-root worker image with fixed Bandit/Ruff/stat/find/grep profiles, bounded output, per-process timeout and OS resource limits.\n- Added a Docker Compose internal network with no Internet route for the worker and a CI smoke-test plan that executes the Python SAST scenario inside a network-isolated container.\n- Not yet delivered: live streaming, durable evidence reports, interactive terminal, user-supplied repository execution, Juice Shop/WebGoat and active network testing.\n- Production remains unchanged; the worker is not deployed to Render.\n

## Execution progress — 2027-01-01

### Verified code changes
- Offline execution slice exists for Python SAST, Linux permissions and synthetic authentication-log review, with a separate non-root worker and fixed command profiles.
- The first active lab remains limited to one fixed SQLi exercise against the private Juice Shop service. No arbitrary target or shell input is accepted.
- CI run 765 passed compile, lint, dependency audit, full pytest, bilingual RAG benchmark, both Playwright suites, both Docker builds and the offline SAST smoke test. It failed only at the Juice Shop integration step.
- Run 765 logs identify the current lab startup blocker: the Juice Shop process exits because its SQLite database path is read-only (SQLITE_CANTOPEN), and its i18n restore path cannot write to /juice-shop/ftp (EROFS).
- Follow-up commits add a disposable anonymous Docker volume for /juice-shop/data (preserving image-seeded files), writable tmpfs for /juice-shop/ftp, and force-remove the disposable container/volume on CI cleanup. Docker Compose receives the equivalent local setup.
- The SQLi probe now considers the case successful only when the returned identity is exactly admin@juice-sh.op; a non-empty token or HTTP 200 alone is insufficient. A unit regression test covers an unexpected identity.

### Not yet verified / next gates
- No CI run has yet been observed for the latest follow-up commit. The Juice Shop startup fix and SQLi exercise remain unverified until a new Docker integration run passes.
- Do not add XSS, WebGoat, Nmap, Nuclei, or user-asset active testing until the SQLi lab passes end-to-end.
- Next implementation priorities after that gate: durable redacted evidence records, bounded streaming/cancellation, verified lab teardown/reset, then the next isolated scenario.
- No production Render deployment, merge, paid service, billing change or infrastructure change has been performed.

### Additional offline SOC case — 2027-01-01
- Added `soc_auth_timeline`: a structured authentication-event triage case over bundled synthetic SSH logs.
- The worker now returns parsed event counts, a chronological evidence list, grouped source-IP findings, source line numbers, and explicit confidence/limitations.
- Added a regression test for threshold correlation and the "not proof of compromise" caveat.
- Added the scenario to the network-isolated Docker smoke test; CI must pass on the latest branch head before this case is considered verified.
- This is a defensive offline scenario; the Juice Shop active-lab gate remains unchanged.


## Delivery update — 2027-01-01 (evidence, SOC, academy and WebGoat)

- Corrected the SOC fixture line separators that caused the earlier full pytest failure. Added separate worker allowlist registration for the SOC timeline and extended Python SAST case.
- Extended SOC analysis with deterministic event IDs, raw timestamps, rule versions, related-event correlation, ATT&CK references and review-only incident candidates.
- Added extended offline Python SAST (Bandit + Ruff + AST rules) and included its expected rule IDs in the network-isolated Docker smoke test.
- Added per-profile dependency audit JSON and metadata with SHA-256 digests to the CI evidence artifact.
- Added a canonical evidence manifest, credential redaction, command-output hashes, manifest verification, UTC timestamps, per-user report persistence and owner-scoped report retrieval. SHA-256 is explicitly not represented as a digital signature.
- Added an opt-in WebGoat container profile and a readiness-only probe on a private internal network. This is not yet a lesson execution engine.
- Added four academy paths, eight modules, deterministic quizzes, per-user attempt persistence, and practical completion gates backed by successful scenario evidence.
- Added additive database tables only; no existing tables were dropped or altered. Execution report retention is bounded per actor.
- Latest changes remain in the open Draft PR. Full CI and the SQLi/WebGoat Docker integration gates must pass on the current PR head before these capabilities are called verified. No merge or production deployment has occurred.


### Implementation status clarification — 2027-01-01
- Implemented: offline SAST (Bandit/Ruff/AST), dependency auditing in CI with hashed JSON artifacts, SOC correlation/incident candidates, per-user evidence reports, practical-gated academy paths, and WebGoat readiness-only integration.
- Not yet implemented: general interactive terminal, WebGoat lesson execution, XSS lab actions, automatic snapshots/restore/expiry controls, digital signatures or external immutable evidence storage, and durable multi-step incident case management.
- Active lab authorization currently allows only the two fixed targets in the security policy. Planned scenario IDs remain non-executable until separately implemented and tested.

### Platform completion update — 2027-01-01 (Agents, Threat Intel, Forensics, SAST, SOC & Bilingual UI)
- Fixed CI lint/syntax blockers (`cyber_academy.py` choice validation, `analyze_auth.py` raw regexes and Ruff `UP012`, `test_cyber_execution_policy.py` allowlisted scenario ID).
- Added specialist security agent routing (`app/services/cyber_agents.py` & `GET /api/cyber/agents`) integrated into `/api/cyber/chat`.
- Added unified Threat Intelligence (`app/services/cyber_threat_intel.py` & `GET /api/cyber/threat-intel/lookup`) covering NVD CVE 2.0, CISA KEV (with offline fallback), MITRE ATT&CK, and OWASP Top 10:2021.
- Added Digital Forensics & IOC/Timeline/Chain-of-Custody analyzer (`app/services/cyber_forensics.py` & `POST /api/cyber/tools/forensics`) plus Markdown evidence export.
- Expanded Python AST SAST rules (`PYSEC001`–`PYSEC012`) and added `POST /api/cyber/tools/sast` and `POST /api/cyber/tools/dependencies`.
- Added per-user SOC Incident Case Management (`cyber_incidents` table + `GET/POST/PATCH /api/cyber/incidents`) and offline `soc_web_attack_triage` scenario.
- Added read-only isolated lab probes `juice_shop_rest_security_audit` and `webgoat_lesson_catalog_probe`.
- Added bilingual AR/EN UI toggle and workbench panels in `app/static/cybersecurity.html`, plus bilingual Arabic/English academy questions and new `web_attack_triage` module.

