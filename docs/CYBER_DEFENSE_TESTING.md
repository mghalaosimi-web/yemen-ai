# Cyber Defense Testing Strategy

## Existing baseline
The repository contains `tests/test_cybersecurity_portal.py`, covering subscription gates, progress ownership, HTTP headers, log analysis, JWT inspection, password evaluation and mentor source grounding. Existing CI includes Python lint/security checks, pytest, Playwright and Docker build steps (verify workflow files and latest run before release).

## Required test layers
1. Unit tests for parsers, normalizers, policy decisions and redaction.
2. API tests for authentication, ownership, authorization and input bounds.
3. Cross-user tests for every report, job, note, upload and progress record.
4. Prompt-injection tests for uploaded files, retrieved documents, repository files and tool output.
5. SSRF tests including redirects, IPv4/IPv6, DNS rebinding, private/link-local and metadata destinations.
6. Archive/file parser tests for traversal, decompression bombs, malformed content and oversized files.
7. Execution integration tests using a disposable local target only.
8. Isolation tests proving no access to host mounts, app DB, secrets, metadata service or production network.
9. Cancellation, timeout, resource exhaustion, cleanup and reset tests.
10. Bilingual, RTL/LTR, mobile and WCAG 2.2 AA tests.

## Execution acceptance evidence
A lab feature is accepted only with recorded evidence of a real command in the isolated target, captured output, enforced policy, denied out-of-scope network access, cancellation, audit record, cleanup/reset and passing CI. Mock outputs are never presented as real execution.

## Release gate
All tests pass; no unresolved critical/high security findings; docs and rollback exist; production deployment remains separately approved.


## Practical case and command acceptance tests

For every published case, CI and/or the isolated lab integration suite must verify:
- The case has a stable ID/version, objective, difficulty, prerequisites, scope, target profile, command profile, expected evidence, remediation and cleanup.
- Commands are assembled as argument arrays from reviewed profiles; no shell interpolation, arbitrary executable, arbitrary URL/host, path traversal or command injection.
- The displayed command exactly matches the invocation recorded by the executor (with secrets redacted).
- A successful run displays real stdout/stderr, exit code, timestamps and tool version; a failed or unavailable runtime is never converted into simulated success.
- The assigned target is the only reachable lab target; public, private-infrastructure, metadata and production destinations are denied by default.
- Per-run approval, quota enforcement, cancellation, audit, teardown and reset are tested.
- Retest evidence demonstrates whether the remediation changed the result.

The first release candidate must demonstrate WEB-002 or another approved web lab case end-to-end against a disposable target, plus at least one offline case (CODE-001 or SOC-001). Unit tests or mocked executor responses alone do not satisfy this gate.
\n## Isolated executor checks\nThe CI pipeline now compiles the worker, lints its code, builds its dedicated image and runs the bundled Python SAST scenario in a container with `--network none`, read-only root filesystem, tmpfs-only temporary storage, dropped capabilities, no-new-privileges and CPU/memory/process limits. The smoke test asserts that both Bandit and Ruff completed and emits the real evidence digest. This validates the local offline slice only; it does not prove production isolation or active-lab security.\n

## Added regression and integration coverage

- Corrected the SOC fixture to use actual line breaks; verifies 4 parsed events and three failed attempts.
- Verifies repeated failures followed by a success create two correlated detection findings and an incident candidate with stable event IDs.
- Verifies the extended AST scanner flags shell=True, pickle deserialization, weak MD5, disabled TLS verification and hardcoded token patterns without executing source.
- Verifies evidence redaction, canonical manifest hashing and detection of modified command output.
- Verifies WebGoat target binding and fixed readiness probe behavior.
- Verifies academy catalog answer-key secrecy, quiz grading, authenticated API access, per-user attempt isolation and practical-scenario completion gates.
- Verifies execution report persistence, manifest/output digest validation and per-user report access isolation.
- CI additionally runs the extended SAST and SOC scenarios in a network-isolated Docker worker, and starts WebGoat on a separate internal-only network for a readiness check.
