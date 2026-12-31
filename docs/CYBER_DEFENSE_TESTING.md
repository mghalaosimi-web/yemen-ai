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
