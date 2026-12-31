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
