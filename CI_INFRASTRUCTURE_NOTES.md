# CI and Infrastructure Notes

## Scope

This change isolates container-image build verification from the existing Python and browser end-to-end test job. It does not change application code, UI selectors, E2E assertions, runtime services, deployment settings, or production resources.

## Container build workflow

`.github/workflows/container-build.yml` builds both the application image and the isolated cyber-executor image on relevant pull requests and pushes to `main`. It uses the repository's existing full-SHA-pinned checkout action, read-only repository permissions, a bounded job timeout, and explicit image metadata inspection.

This is an independent signal: a browser E2E failure in the existing `Yemen AI CI` job will not prevent this separate workflow from attempting the Docker builds. It does not make the overall CI green and does not replace the existing security or functional tests.

## Dependency update proposals

`.github/dependabot.yml` enables weekly proposals for Python dependencies and GitHub Actions. Dependency updates must still be reviewed and pass the repository's audit and test gates before merge.

## Verified repository state at audit time

- Main commit inspected: `de038eda42dd0a44147a5e706487a4b9ff73e5f9`.
- Existing CI run inspected: [run 53204732104](https://github.com/mghalaosimi-web/yemen-ai/actions/runs/53204732104).
- Python compilation, Ruff checks, dependency audit, and full pytest step completed successfully in that run.
- Public assistant Playwright step failed: 24 failed and 6 passed. The captured failures include mismatches between the E2E harness expectations and the currently served page markup, including missing expected element IDs and Markdown renderer hooks. This infrastructure-only change intentionally does not rewrite those selectors or modify UI files.
- Docker build and isolated lab steps in that run were skipped because they were later steps in the same job after the Playwright failure. The new workflow gives image builds an independent run path.

## Remaining hardening work

- `requirements.txt` currently uses version ranges rather than a complete hash-locked deployment set. Generate and maintain a tested lockfile before claiming fully reproducible Python dependency resolution.
- `Dockerfile` uses the mutable `python:3.11-slim` tag and installs OS packages from live repositories. Pin image digests and record/refresh OS package snapshots as a separate, reviewed reproducibility change.
- The new workflow completed successfully in [run 53208848192](https://github.com/mghalaosimi-web/yemen-ai/actions/runs/53208848192): both image builds and both metadata-inspection steps passed.
- Recorded image metadata: application image `858,962,098` bytes / 11 layers; cyber-executor image `73,498,489` bytes / 9 layers. The application image is large and merits a separate size-reduction review; no size threshold is asserted by this workflow.
- The build job log was reviewed for common high-confidence credential patterns (GitHub token prefixes, AWS access-key IDs, and PEM private-key headers); no matches were found. This is a narrow log-pattern check, not a complete secret scan and not an inspection of repository or deployment secrets.
- The independent build run does not resolve the main CI failure. [Run 53208848175](https://github.com/mghalaosimi-web/yemen-ai/actions/runs/53208848175) completed Python compilation, lint, security lint, dependency audit, full pytest, and the RAG benchmark successfully, then failed at public assistant Playwright (24 failed, 6 passed); later portal/lab steps were skipped in that legacy sequential job.
- Review workflow logs after each run for accidental secret disclosure; this audit did not inspect repository secrets or private deployment settings.
- The existing Playwright failures require coordination with the UI owner. Keep all assertions intact; update the harness only after the UI owner confirms the intended current DOM contract.

## Safety boundary

No production deployment, Render setting, secret, database migration, or merge was performed as part of this work.
