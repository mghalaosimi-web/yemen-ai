# Cyber Execution Runtime — First Offline Release

## Delivered scope

This first runtime slice executes real, product-owned command profiles in a separate container. It does not expose a general-purpose terminal and does not execute user-submitted source code.

The current offline scenarios are:
- `python_sast_basics`: Bandit and Ruff scan bundled Python training files.
- `linux_permissions_basics`: `stat` and `find` inspect bundled sample files.
- `log_detection_bruteforce`: `grep` searches synthetic authentication logs.

The deliberately vulnerable Python sample is scanned as text; it is never imported or run. Log IPs are reserved documentation addresses.

## Request lifecycle

1. Authenticated user requests the scenario catalog.
2. User reviews the case, exact command profile and safety scope.
3. User explicitly confirms the run.
4. API evaluates the fail-closed offline policy.
5. API sends only a scenario ID and actor ID to the separately configured worker.
6. Worker checks a bearer token and resolves the ID against its immutable allowlist.
7. Worker launches fixed executable argument arrays with `shell=False`, a fixed read-only case directory, a minimal environment, process timeout and OS resource limits.
8. Worker returns actual stdout/stderr, exit code, duration and SHA-256 evidence digests.
9. API records a platform activity event and returns the result.

No endpoint accepts a shell string, executable path, arbitrary working directory, URL, IP address, port, or uploaded code for execution.

## Local deployment

Set a unique secret in the shell before starting Compose:

```bash
export CYBER_EXECUTOR_TOKEN="$(openssl rand -hex 32)"
docker compose up --build
```

The API connects to `http://cyber-executor:8080` on an internal Docker network. The worker has no Internet route, no host mounts, no Docker socket, a read-only root filesystem, a non-root user, dropped Linux capabilities, no-new-privileges, and CPU/memory/process limits.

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
- The first release contains offline scenarios only. Juice Shop, WebGoat, network tools, active testing, arbitrary uploaded repository scans and a user-facing interactive terminal are not enabled.
- Docker Compose is a local/reference deployment. The production Render service has not been connected to this worker and no production infrastructure has been changed.
- Never expose the worker port publicly or reuse its token for another service.
