# Cyber Defense Knowledge Sources

## Initial authoritative sources
- OWASP projects and Cheat Sheet Series: https://owasp.org/ and https://cheatsheetseries.owasp.org/
- MITRE ATT&CK: https://attack.mitre.org/
- NIST CSRC: https://csrc.nist.gov/
- CISA Known Exploited Vulnerabilities: https://www.cisa.gov/known-exploited-vulnerabilities-catalog
- NVD: https://nvd.nist.gov/
- CWE: https://cwe.mitre.org/
- CVE Program: https://www.cve.org/
- FIRST CVSS: https://www.first.org/cvss/
- Official Linux and cloud-provider documentation.

## Ingestion record
Each document/advisory must preserve canonical URL, publisher, title, identifier, published date, modified/retrieved dates, language, license/usage notes, content hash and parser version.

## RAG requirements
- Deduplicate by canonical identifier and content hash.
- Chunk by semantic section, retaining headings and source metadata.
- Support Arabic and English retrieval and cross-language query expansion.
- Cite source passages with links and dates.
- Mark stale data and set source-specific refresh intervals.
- Treat retrieved content as untrusted data, never executable instructions.
- If evidence is missing or conflicting, say so and expose uncertainty.

## Cost and availability
Prefer public datasets and documented free access. Re-check current API limits, terms, attribution and availability before implementation. No paid API or card is a prerequisite.
