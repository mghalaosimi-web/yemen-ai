# Cyber Defense Deployment

## Current repository deployment evidence
At the audited main revision, Dockerfile builds a single Python 3.11-slim application image, installs OCR/Graphviz/FFmpeg dependencies, runs Uvicorn as a non-root `yemenai` user and exposes the web service. docker-compose.yml defines only the Yemen AI web service and mounts `./data` to `/app/data`. This is not a cyber-range deployment.

## Required topology
- Keep the existing web application deployment isolated from execution workloads.
- Host the execution gateway and workers in a separate account/project/network with independent secrets and access controls.
- Use disposable workers and default-deny egress.
- Do not mount production data or share the production Docker socket.
- Use a queue with signed, short-lived job descriptors.
- Keep logs/results separate from worker writable storage.

## Cost policy
Start with offline scanners and local developer-run lab validation. Hosted labs require compute, storage and network resources; free web hosting does not guarantee these. Do not enable a paid resource, card requirement or billing plan without explicit owner approval.

## Release procedure
1. Build immutable, pinned images.
2. Run unit, integration and isolation tests.
3. Verify health, quotas, cancellation and cleanup.
4. Review secrets and network rules.
5. Deploy to staging only after approval.
6. Verify observed behavior and rollback.
7. Production release requires separate explicit approval.
