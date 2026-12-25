# Yemen AI — Public Free Chat Trial & Subscription Roadmap

**Status:** Public free-preview implementation branch  
**Date:** 2026-12-25  
**Scope:** Public landing experience, guest chat, self-registration, and future plan documentation.

## 1. Current product decision

Yemen AI is free for everyone during the current testing phase. There is no payment flow, paid subscription, billing integration, or paid-tier enforcement in this release. The subscription system is a later engineering phase and must not block current public testing.

The public homepage opens the AI chat directly. A visitor can try the assistant without creating an account. Account creation and login are available inside the chat interface.

## 2. Current free-preview limits

| Audience | Daily message limit | Short-window limit | Extra access |
|---|---:|---:|---|
| Guest visitor | 8 messages / day | 3 messages / minute | Create a free account |
| Registered free user | 30 messages / day | 3 messages / minute | Personal document upload and account features |
| Self-registration | Free | 5 registration attempts / hour / IP | New accounts are always created with role `user` |

All limits are enforced in the API, not only in the browser. Guest visitors cannot upload or access personal documents until they create an account and sign in. Administrative, developer, and trainer portals retain their existing role restrictions.

## 3. Technical implementation notes

- `/` serves the public assistant interface.
- `/assistant` is the same public chat experience.
- `/login` remains as a legacy login route for compatibility.
- `POST /api/chat` supports both authenticated users and guests.
- Guests receive an HTTP-only `yemen_ai_guest` cookie and a separate anonymous conversation identity.
- `POST /api/auth/register` creates a normal `user` account only. The client cannot select an elevated role.
- Existing login, logout, document ownership, and administrative authorization remain in place.
- Chat preferences in the interface currently influence the submitted prompt; they do not change the server's configured model provider.
- The visible usage counter is a convenience display. The API is authoritative for enforcement.

## 4. Important preview limitation

The current free-preview counters are intentionally implemented in process memory to avoid introducing Redis, a paid database, or another service. Therefore:

1. Counters reset when the application process restarts or redeploys.
2. Counters are not shared across multiple application instances.
3. This is acceptable only as a temporary preview guard, not as a durable production quota ledger.
4. Before a broad public launch, replace these counters with durable, atomic quota accounting using the existing database or another already-approved free resource.
5. Review trusted-proxy handling for client IP extraction before relying on IP-based limits as a production abuse-control boundary.

## 5. Later subscription and entitlement phase — not implemented

The later engineering plan should cover the following without changing the current free-preview decision:

- A plan and entitlement model that separates product plans from role-based authorization.
- A usage ledger for messages, tokens, file uploads, storage, document processing, and other metered features.
- Durable daily/monthly quotas with atomic increments, reset windows, and audit history.
- Configurable free-plan limits managed by administrators.
- A clear distinction between account roles (admin, developer, trainer, user) and commercial entitlements.
- A future billing integration only if explicitly approved by the owner; no provider, price, or paid service is selected by this document.
- Graceful quota-exhaustion UI with reset time and account guidance.
- Abuse prevention, privacy retention, data export/deletion, and quota observability.
- Migration tests proving that the free preview remains free and existing accounts/roles are preserved.

## 6. Acceptance criteria for this phase

- [ ] Anonymous visitor can open the homepage and see the chat immediately.
- [ ] Anonymous visitor can send messages within the server-enforced free limit.
- [ ] Anonymous visitor sees a clear free quota notice.
- [ ] Visitor can create an account without leaving the chat experience.
- [ ] Self-registration cannot create admin, developer, or trainer accounts.
- [ ] Registered free users receive the larger preview quota.
- [ ] Guest document upload is blocked until authentication.
- [ ] Existing protected portals remain protected.
- [ ] Automated tests cover public routes, guest chat, registration, role assignment, and rate limiting.
- [ ] CI and deployment are verified before calling the feature live.

## 7. Cost policy

This phase must not add a paid service, paid infrastructure, payment processor, or paid subscription. The existing hosting and AI provider configuration remain unchanged. Free access is subject to the configured provider's own availability and limits; this application change does not make third-party model usage inherently cost-free.
