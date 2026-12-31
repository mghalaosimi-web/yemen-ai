# Cyber Defense GitHub Integration

## Two distinct integrations
1. Developer access to the official Yemen AI repository for this project.
2. Product feature allowing a Yemen AI user to connect their own repositories for security review.

Never conflate their permissions or authorization.

## Product integration design
- Prefer a GitHub App with repository selection and least-privilege permissions.
- Default to read-only Contents and Metadata permissions; request additional permissions only for a demonstrated feature and explain why.
- User chooses repository, branch and immutable commit SHA.
- Clone/fetch into a disposable isolated workspace; scan without executing repository code.
- Treat source, workflow files, issue text and commit messages as untrusted prompt-injection content.
- Redact detected secrets; do not persist their values.
- Findings identify path, line, rule, severity, confidence, commit SHA and remediation.
- No branch creation, commit, push, PR, merge or deployment without a separate explicit user approval.
- Support installation removal, token revocation and data deletion.
- Validate webhook signatures and replay protection if webhooks are introduced.

## Authorization boundary
Connecting a repository grants only the GitHub permissions explicitly approved by the user. It does not authorize scanning the deployed application, its infrastructure, its users or third-party dependencies at runtime.

## Audit
Record installation/repository identity, selected ref, scan job, actor, permissions, timestamps and result digest. Never log access tokens.
