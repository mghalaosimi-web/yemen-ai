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
