# Yemen AI — Production Template Integration

## Canonical source

The owner-supplied `reference/yemen-ai.html` is the canonical assistant interface. The application serves this file from the existing `/`, `/login`, and `/assistant` routes through `app/main.py::_assistant_template_response`. The source file is not regenerated from fragments and is not visually redesigned by the integration.

At response time, the server applies the existing authentication-view patch and injects `app/static/js/yemen-ai-production-integration.js` into the template's existing application closure. The integration therefore uses the template's own state and render functions.

## Live API connections

| UI capability | Existing API | Integration behavior |
|---|---|---|
| Flash / Deep / Agent | `POST /api/chat` | Maps Flash to `fast`; sends the selected mode and session ID. |
| Mode availability | `GET /api/ai/modes` | Disables a mode when the backend reports it disabled or unconfigured. |
| File ingestion | `POST /api/chat/documents` | Requires an authenticated user; uploads the actual selected File and passes its `document_id` into chat. |
| Current account | `GET /api/auth/me` | Restores the server-authenticated identity; no local fake identity is trusted. |
| Login / registration / logout | `/api/auth/login`, `/api/auth/register`, `/api/auth/logout` | Uses the existing authentication patch and cookie-based session. |
| Google OAuth readiness | `GET /api/auth/google/status` | Enables the OAuth action only when the server reports it configured. |
| Conversation list / history / deletion | `GET /api/conversations`, `GET /api/conversations/{session_id}`, `DELETE /api/conversations/{session_id}` | Loads server-owned conversation history and refreshes the sidebar after chat. |
| Answer feedback | `POST /api/chat/feedback` | Sends positive/negative ratings for authenticated users. |

## Explicit boundaries

- Chat API responses are complete JSON responses; this integration does not claim token streaming.
- The backend does not expose a live tool-event stream to this UI.
- The execution-lab demo actions are left visible but disabled because they do not represent live backend tools.
- Rename/pin, email OTP, password recovery, and custom system-prompt execution are not represented as working server features.
- Browser speech recognition remains a browser capability, not a new server transcription endpoint.
- Document upload follows the existing authenticated-only API policy.
- The original HTML still contains prototype implementation code for some controls; the integration overrides the chat execution path and disables known lab simulations. Remaining unsupported actions must stay clearly identified and must not be described as live capabilities.

## Verification status

- Canonical file presence and byte-for-byte content equivalence were checked against the uploaded source before commit.
- Integration contract tests were added in `tests/test_production_template_integration.py`.
- GitHub Actions CI includes Python tests and public-assistant Playwright E2E. A successful run against the final branch head is still required before merge.
- A live production-provider test has not been performed.
- No changes were made to provider orchestration, database schema, or deployment configuration.

## Deployment safety

This work is confined to `feat/production-template-integration-2026-12-28` and PR #69. It is not merged into `main`; Render production has not been deployed by this change.
