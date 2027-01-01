# Cyber Defense Security Policy

## Authorization
Active testing is permitted only against a lab target owned/operated by Yemen AI or a target for which the user has recorded, current authorization. GitHub repository access is source-code access only; it is not authorization to scan a deployed service. Authorization is bound to target identifiers, permitted test profiles, time window and user identity.

## Approval tiers
- Tier 0: offline explanation, local parsing and static analysis; no external target interaction.
- Tier 1: read-only passive checks against explicitly selected owned assets; explicit scope confirmation.
- Tier 2: state-changing or active lab scenarios; per-run approval, bounded duration and named scenario.
- Deny: public-target exploitation, credential theft, persistence, stealth, malware deployment, uncontrolled phishing, lateral movement outside a range, or attempts to bypass the policy engine.

## Data handling
- Treat uploads, source files, retrieved pages and tool output as untrusted.
- Validate file type by content, size, archive expansion and parser limits.
- Redact credentials, tokens, private keys and sensitive values before persistence or model context.
- Do not send passwords or secrets to external AI providers.
- Apply owner-scoped authorization on the server for every record and operation.
- Encrypt tokens at rest and support revocation/deletion.

## SSRF and network policy
- Resolve and validate every address at connection time; pin the validated destination to prevent DNS rebinding.
- Reject loopback, link-local, private, multicast, reserved, metadata and internal control-plane destinations unless an isolated lab-specific allowlist explicitly requires them.
- Revalidate redirects and every resolved address.
- Enforce egress policy outside the application process.

## Execution safeguards
No untrusted code executes in the production app process. Workers are disposable and isolated. No privileged containers, host mounts, Docker socket, production credentials or unrestricted egress. Enforce CPU, memory, disk, process, file-size and wall-clock quotas. Provide out-of-band cancellation and verified cleanup.

## Audit
Record actor, task ID, policy decision, scope, approval, tool and version, scenario, timestamps, exit status, resource usage, output digest and cleanup result. Never log secret values or raw passwords.

## Reporting
Findings include evidence and confidence. AI summaries are clearly labeled and cannot fabricate tool output. A scan cannot prove absence of vulnerabilities.


## Command and case execution contract

- The platform provides concrete commands and guided case files, but commands are selected from a reviewed, versioned registry. No unrestricted terminal or arbitrary shell execution is exposed.
- The user can inspect the exact command/profile, target, expected effects and resource budget before approving a run.
- The backend constructs process argument arrays without shell evaluation; validates every path against the case workspace; uses fixed executables and sanitized environment variables.
- Network-active scenarios receive an opaque lab target ID from the broker. User/model-provided raw hosts, URLs, ports, CIDRs or redirect destinations cannot override that binding.
- Commands with state-changing effects require explicit per-run approval and disposable lab scope. Production systems are never a default target.
- Output is streamed from the real process, bounded, redacted and audited. A tool error, timeout or missing runtime must remain visible as such.
- Kill and cleanup operate independently of the web request lifecycle. The lab is destroyed or reset after expiry and the result records cleanup status.


## Additional controls for evidence and training labs

- Active lab targets are restricted to the currently implemented fixed IDs: `lab:juice-shop-01` and `lab:webgoat-01`. Planned XSS/authentication lessons are not executable until they have their own reviewed worker profile and tests.
- WebGoat is opt-in for local practice, attached only to the internal lab network, with browser ports bound to loopback. The current worker profile is a readiness probe only.
- Execution reports are stored per authenticated actor. The API binds the manifest to the actor, scenario, target and job ID, then verifies the canonical SHA-256 manifest and each bounded output digest before storage and again on retrieval.
- Common plaintext and JSON credential forms are redacted before output is hashed or persisted. Output is bounded per stream.
- SHA-256 is an integrity digest, not a digital signature or trusted timestamp. Do not present it as proof of provenance.
- `execution_ok` means the approved job completed according to its scenario contract; it does not mean the scanned code, host, or target is vulnerability-free.
- Academy module completion requires both a passing quiz and successful per-user evidence for every linked practical scenario. Attempts and execution reports are account-scoped and retention-bounded.
- No general-purpose shell, arbitrary target URL, user-supplied executable, uploaded code execution, Internet egress, host mount, or Docker socket is exposed to the worker.
