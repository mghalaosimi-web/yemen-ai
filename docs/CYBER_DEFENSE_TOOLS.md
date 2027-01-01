# Cyber Defense Tooling

| Capability | Initial tool candidates | Execution mode | Notes |
|---|---|---|---|
| Python SAST | Bandit, Ruff | Isolated offline job | Pin versions; preserve rule IDs |
| Multi-language SAST | Semgrep CE | Isolated offline job | Review CE rule coverage and licensing |
| Dependency audit | pip-audit, OSV-Scanner | Isolated job with controlled advisory access | Cache advisories; no secret-bearing manifests |
| Web training target | OWASP Juice Shop, WebGoat | Disposable isolated lab | Lab-only targets |
| Web assessment | OWASP ZAP | Passive first; active only in authorized lab | Scope and rate limits |
| Network inventory | Nmap | Lab-only scenario profile | No arbitrary Internet scans |
| Packet analysis | TShark/Wireshark | Offline PCAP parser | File size and parser sandbox |
| Detection engineering | Sigma, YARA | Offline rules against sample data | Treat rules and samples as untrusted |
| Network monitoring | Zeek, Suricata | Lab sensor / offline PCAP | Resource-intensive; evaluate separately |
| Adversary emulation | Atomic Red Team, MITRE Caldera | Dedicated isolated range | Scenario allowlist and cleanup required |

## Integration requirements
- Pin image/package versions and verify provenance.
- Run each tool as a non-root worker with bounded resources.
- Normalize output to a common finding schema.
- Store tool version, invocation profile, timestamps and raw-output digest.
- Separate tool evidence from AI explanation.
- Validate licensing and current free-tier/hosting terms before deployment.
- Do not claim an integration is available until a real end-to-end test passes.


## User-facing command books and practical workflows

Tools must be exposed through reviewed, versioned command profiles with fixed arguments and bounded working directories. The user should see the command, its purpose, prerequisites, flags, expected evidence and cleanup instructions before execution. The server—not the LLM—selects the executable and constructs the final argument vector. Do not pass user/model text to a shell.

Examples for offline/sample-workspace cases:
- Python static analysis: `bandit -r ./sample-app -f json`
- Python lint: `ruff check ./sample-app`
- Dependency audit: `pip-audit -r ./sample-app/requirements.txt`
- Linux permissions: `stat ./training-file`
- Bounded training-tree inventory: `find ./training-root -maxdepth 2 -type f -printf '%M %u:%g %p\\n'`
- Synthetic auth-log review: `grep -E 'Failed password|authentication failure' ./fixtures/auth.log`

These are command examples, not claims that they have already been run by the platform. Pin tool versions, validate paths against the mounted case workspace, cap output and redact secrets. Network tools (including ZAP, Nmap and Nuclei) must not accept arbitrary targets: the lab broker supplies the target and a pre-approved profile. Active scans remain disabled outside an isolated lab or a separately authorized scope.
\n## Currently wired offline commands\nThe first isolated worker currently runs real fixed profiles for Bandit, Ruff, stat, find and grep against bundled training fixtures. The scenario registry exposes Python SAST, Linux permissions and synthetic authentication-log detection. These are wired through the authenticated API and the separate worker; they do not accept arbitrary user commands or execute uploaded code. See [CYBER_EXECUTION_RUNTIME.md](CYBER_EXECUTION_RUNTIME.md).\n

## WebGoat integration — 2027-01-01
- Added the official `webgoat/webgoat:v2026.5` image as an opt-in Docker Compose profile named `cyber-labs`.
- Local browser ports are bound to loopback only (8080 for WebGoat, 9090 for WebWolf); the container is also attached to the internal-only lab network.
- Added a fixed readiness-only worker scenario for `lab:webgoat-01`; it sends no login, lesson answer, or exploit payload.
- CI starts the pinned image on a Docker internal network and checks readiness through the isolated worker. Lesson-specific active exercises remain gated until the lab lifecycle and CI checks are proven.
- Official setup reference: https://owasp.org/projects/webgoat and https://hub.docker.com/r/webgoat/webgoat.


## Expanded execution and analysis tools

- Python SAST: Bandit + Ruff + AST-only checks for unsafe dynamic execution, subprocess shell usage, pickle/YAML deserialization, weak hashes, TLS verification disabled and hardcoded secrets.
- Dependency audits: `pip-audit` across the four maintained requirement profiles, with JSON evidence and SHA-256 metadata generated in CI.
- SOC: deterministic event IDs, raw timestamp preservation, source correlation, versioned detection rules, ATT&CK mappings and incident candidates requiring analyst review.
- WebGoat: optional isolated training image; current worker integration checks readiness only. Lesson payload execution is not enabled.
- Evidence: bounded/redacted command output, output digests, canonical manifest hash, UTC timestamps, per-user retrieval and JSON/Markdown export.

## Cost & Open-Source Tooling Matrix (Zero-Cost Target)

| Feature | Tool / Engine | Data Source | OSS | API / Key Needed | Free Limits | Card Required | Local Capable | Offline Fallback |
|---|---|---|---|---|---|---|---|---|
| Python SAST | Bandit, Ruff, Python AST (`PYSEC001–012`) | Local source / uploaded snippet | Yes | No | Unlimited locally | No | Yes | Built-in AST |
| Dependency Audit | `pip-audit` & `audit_requirements_manifest` | PyPI / OSV / local manifest | Yes | Optional | Public OSV/PyPI rate limits | No | Yes | Manifest pinning check |
| SOC & Log Triage | `analyze_security_logs`, `analyze_auth.py`, `analyze_web.py` | Uploaded / synthetic logs | Yes | No | Unlimited locally | No | Yes | Built-in |
| Digital Forensics | `cyber_forensics.py` (SHA-256/512, IOC, Timeline) | Local artifacts | Yes | No | Bounded 100 KB/req | No | Yes | Built-in |
| IaC / Docker Audit | `audit_iac_manifest` (`IAC001–007`) | Dockerfile / Compose / `.env` | Yes | No | Unlimited locally | No | Yes | Built-in |
| Threat Intelligence | NVD CVE 2.0, CISA KEV, MITRE ATT&CK, OWASP | NVD/CISA/MITRE/OWASP | Yes | Public REST (No key) | NVD public rate limit | No | Partial | Curated KEV/MITRE/OWASP |
| Web Headers & JWT | `audit_http_headers`, `inspect_jwt_token` | Public URL / raw headers / JWT | Yes | No | SSRF-guarded | No | Yes | Raw headers / JWT |
| Password Entropy | `evaluate_password_security` | Local memory only | Yes | No | Unlimited locally | No | Yes | Built-in |
| Isolated Labs | OWASP Juice Shop & WebGoat (Docker) | Private Docker network | Yes | No | Local/CI container RAM | No | Yes | Offline worker cases |

