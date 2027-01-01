# Cyber Execution Runtime — First Isolated Execution Release

## Delivered scope

This first runtime slice executes real, product-owned command profiles in a separate container. It does not expose a general-purpose terminal and does not execute user-submitted source code.

The current scenarios are:
- `python_sast_basics`: Bandit and Ruff scan bundled Python training files.
- `linux_permissions_basics`: `stat` and `find` inspect bundled sample files.
- `log_detection_bruteforce`: `grep` searches synthetic authentication logs.
- `juice_shop_guided_sqli`: a fixed HTTP request exercises the SQL injection login challenge against the private OWASP Juice Shop container (`lab:juice-shop-01`). The response reports HTTP status and whether authentication succeeded; any token is redacted.

The deliberately vulnerable Python sample is scanned as text; it is never imported or run. Log IPs are reserved documentation addresses.

## Request lifecycle

1. Authenticated user requests the scenario catalog.
2. User reviews the case, exact command profile and safety scope.
3. User explicitly confirms the run.
4. API evaluates the fail-closed offline or isolated-lab policy.
5. API sends only a scenario ID and actor ID to the separately configured worker.
6. Worker checks a bearer token and resolves the ID against its immutable allowlist.
7. Worker launches fixed executable argument arrays with `shell=False`, a fixed read-only case directory, a minimal environment, process timeout and OS resource limits.
8. Worker returns actual stdout/stderr, exit code, duration and SHA-256 evidence digests. For the SQLi lab, the worker executes a fixed Python probe against `http://juice-shop:3000`; the request target and payload are not caller-controlled, redirects are disabled, and response tokens are never emitted.
9. API records a platform activity event and returns the result.

No endpoint accepts a shell string, executable path, arbitrary working directory, URL, IP address, port, or uploaded code for execution.

## Local deployment

Set a unique secret in the shell before starting Compose:

```bash
export CYBER_EXECUTOR_TOKEN="$(openssl rand -hex 32)"
docker compose up --build
```

The API connects to `http://cyber-executor:8080` on an internal Docker network. The worker has no Internet route, no host mounts, no Docker socket, a read-only root filesystem, a non-root user, dropped Linux capabilities, no-new-privileges, and CPU/memory/process limits. The Juice Shop target is pinned to `bkimminich/juice-shop:v20.5.0`, has no published host port or persistent data volume, uses disposable anonymous storage for its SQLite database plus tmpfs for writable logs/FTP/temp paths, runs on an internal-only network, and is resource-limited. The image's seeded data is retained when Docker initializes the anonymous data volume. Only the worker joins both internal networks; the API cannot address the vulnerable app directly.

To list cases, authenticate to Yemen AI and call:

```http
GET /api/cyber/execution/scenarios
```

To run a reviewed offline case:

```http
POST /api/cyber/execution/run
Content-Type: application/json

{"scenario_id":"python_sast_basics","confirm":true}
```

If the worker URL or token is absent, the API returns service unavailable and explicitly reports that no command was run.

## Important limits

- This is synchronous execution, not live streaming.
- Results are returned to the caller; durable evidence/report storage is not yet implemented.
- Structured worker logs and the platform activity event are initial audit signals, not a complete tamper-resistant audit ledger.
- The first release now includes one active scenario against the isolated Juice Shop target. It is not a general-purpose scanner: only `juice_shop_guided_sqli` is accepted, with a fixed lab identity, fixed endpoint and fixed training payload. WebGoat, network tools, active testing of user assets, arbitrary uploaded repository scans and a user-facing interactive terminal are not enabled.
- Docker Compose is a local/reference deployment. The production Render service has not been connected to this worker and no production infrastructure has been changed.
- Never expose the worker port publicly or reuse its token for another service.

## Isolated Juice Shop SQL injection lab

Start the local stack with the same Compose command above. The lab target is a disposable OWASP Juice Shop container with no published port, no persistent volume, and no Internet egress. The executor is the only service attached to its private network. The API creates a short-lived internal grant for the exact target ID `lab:juice-shop-01` and checks explicit per-run confirmation before forwarding the scenario ID. The worker independently checks its own scenario allowlist.

The real integration test in CI starts the pinned Juice Shop image on an internal Docker network, mounts disposable writable data storage and writable runtime paths without replacing the image's seed data, runs the fixed SQLi probe from the executor image, and asserts that the exact seeded identity `admin@juice-sh.op` authenticates while the token remains redacted. HTTP 200 or a non-empty token alone is not considered success. A failed login is a failed lab assertion, not a successful demonstration.


## SOC authentication triage scenario

- Added `soc_auth_timeline` as an offline, synthetic-data case.
- The worker runs a fixed Python analyzer against the bundled `auth.log`; it parses failed and successful SSH authentication events, groups them by source IP, and emits a structured timeline with source line numbers.
- The illustrative rule `AUTH-BRUTEFORCE-001` flags three or more failures from one source. The report explicitly labels this as a triage signal, not proof of compromise.
- The scenario performs no network requests, account lockout, IP blocking, or host changes.
- CI executes the case inside the network-isolated worker container and checks for the expected rule ID and documentation-range source address.


## Unified evidence reports and persistence

Every worker result now carries a versioned `yemen-ai.cyber-evidence` manifest with job/scenario/actor/target identity, UTC start/end timestamps, status, per-command duration/exit code, output digests and a canonical SHA-256 manifest digest. Command output is bounded and common credential patterns are redacted before it is returned, hashed or stored.

The API verifies both the manifest digest and each output digest before persistence. Reports are stored per authenticated actor, exposed through `GET /api/cyber/execution/reports` and `GET /api/cyber/execution/reports/{job_id}`, and downloadable from the execution UI as JSON with the command outputs. Access is scoped to the owning account. Retention is bounded to the newest 50 execution reports and 200 academy attempts per actor.

**Integrity limitation:** SHA-256 detects changes to the stored manifest/output bundle when re-verified. It is not a digital signature, trusted timestamp authority, or independent proof of who created the evidence. Signing and external immutable evidence storage remain future hardening work.

## Extended static analysis

The extended Python SAST case combines Bandit, Ruff and a product-owned AST rule set for dynamic evaluation, shell execution, unsafe pickle/YAML deserialization, weak hashes, disabled TLS verification and hardcoded credentials. Training fixtures are parsed as source and are never imported or executed. The worker runs with no network route.

The dependency gate continues to audit the maintained runtime/E2E, automation, geospatial and media requirement profiles using `pip-audit`. CI now emits one raw JSON report and one metadata file with a SHA-256 digest per profile, and uploads them as test evidence.

## SOC correlation and incident candidates

The synthetic SSH analyzer preserves raw timestamps, assigns deterministic event IDs, builds an event timeline, and correlates failures/successes by source address. It contains versioned rules `AUTH-BRUTEFORCE-001` and `AUTH-FAILURE-THEN-SUCCESS-002`, maps the findings to ATT&CK references, and creates review-only incident candidates with related event IDs and recommended investigation steps. No containment or account action is automated.

## WebGoat lab status

The optional Compose profile `cyber-labs` starts the pinned WebGoat image with loopback-only browser ports 8080/9090 and an internal lab network. The executor scenario `webgoat_lab_readiness` performs a fixed readiness check only. It does not authenticate, submit lesson answers, or send exploit payloads. Lesson-specific execution is not yet enabled.

## Academy paths and practical gates

Four structured paths are available: Foundations, Secure Software Development, SOC Analyst Operations and Web Application Security. Each module has objectives, three deterministic assessment questions and linked practical scenario IDs. Assessment answer keys are not returned by the catalog endpoint.

A quiz score of at least 67% is required to pass the knowledge check; a module is marked complete only when every linked practical scenario has a successful per-user execution report. Attempts and progress are persisted per actor using additive SQLite/Turso-compatible tables. These are internal learning assessments, not professional certifications.
