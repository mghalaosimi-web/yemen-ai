# Cyber Defense Architecture

## Logical components
1. Existing FastAPI application and cybersecurity portal.
2. Cyber Orchestrator: routes a task to mentor, code, SOC, forensics, network, threat-intelligence, cloud or incident-response capability.
3. Authorization & Policy Engine: authenticates user, validates ownership/authorization, scope, allowed operation, expiry and resource policy.
4. Tool adapters: deterministic wrappers around scanners and parsers; AI may explain results but may not override tool policy.
5. Knowledge retrieval: source-aware ingestion and retrieval with citations and freshness metadata.
6. Execution Gateway: separate service boundary; never execute user-provided shell commands in the web process.
7. Ephemeral Lab Workers: disposable container/VM jobs with quotas, no privileged mode, read-only root where possible, no host socket/mounts, default-deny egress and explicit target allowlists.
8. Results, reports, audit events and learning progress.

## Trust boundaries
- Browser and uploaded files are untrusted.
- Repository contents, issue text, commit messages, scanner output and retrieved documents are untrusted data, never instructions.
- The application database and secrets are outside the lab network.
- Execution workers receive short-lived scoped job credentials only; never application secrets.
- The worker control plane is not reachable from a lab workload.

## Execution lifecycle
REQUESTED -> POLICY_CHECKED -> AWAITING_APPROVAL (when required) -> QUEUED -> RUNNING -> SUCCEEDED/FAILED/CANCELLED/TIMED_OUT -> CLEANED.
Every transition is recorded. Cancellation must terminate the workload and cleanup must be independently verified.

## Lab isolation baseline
- Separate host/account/network from production.
- Rootless containers where feasible; otherwise hardened VM isolation for higher-risk scenarios.
- Drop Linux capabilities, seccomp/AppArmor, PID and memory/CPU/storage limits, process and wall-clock limits.
- Default-deny outbound network; allowlist lab-local targets only.
- Block cloud metadata IPs, private production networks, database endpoints and control-plane addresses.
- No Docker socket, host PID/network namespaces, host filesystem mounts or production credentials.
- Immutable base images, pinned digests, signed/trusted build pipeline and regular rebuilds.
- Snapshot/reset and automatic expiry.
- Kill switch independent of the worker process.

## Deployment constraint
The current Dockerfile and docker-compose.yml only define the Yemen AI web service and persistent app data. They do not define a hardened cyber-range. Do not deploy an execution worker beside the web service on the same trust boundary. Free web hosting must not be represented as sufficient for persistent VM/container labs.
\n## First executable runtime slice\nThe initial offline execution path consists of an authenticated Cyber API, a scenario registry, a fail-closed policy check, and a separately containerized worker. The worker accepts scenario IDs only and runs fixed argument arrays with no shell. See [CYBER_EXECUTION_RUNTIME.md](CYBER_EXECUTION_RUNTIME.md) for the exact current scope and local deployment. This worker is not connected to the production Render service.\n