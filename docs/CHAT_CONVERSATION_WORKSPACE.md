# Yemen AI — Chat Conversation Workspace

**Status:** Merged into `main` and deployed to Render (free plan)  
**Date:** 2026-12-25

## Product experience

The public home page is a focused, full-height chat workspace inspired by the familiar interaction model of modern AI assistants. It is an independent Yemen AI interface and does not use ChatGPT branding or proprietary assets.

- The conversation area is the primary surface; the history drawer is closed by default.
- The menu button opens a slide-in conversation drawer.
- The drawer contains new chat, search, recent conversations, delete controls, usage quota, account actions, and conversation settings.
- Users can open a prior conversation or create a fresh session without navigating away.
- The composer stays anchored at the bottom and supports Enter to send / Shift+Enter for a newline.
- Language, detail level, and response style are persisted in browser preferences.
- Theme switching remains available.
- The layout adapts to narrow mobile screens and supports RTL Arabic.

## Conversation persistence and access

- Conversation rows remain scoped by the authenticated username or the HTTP-only guest cookie.
- Guest visitors can list, open, and delete only conversations belonging to their guest cookie.
- Registered users can list, open, and delete only their own conversations.
- On self-registration, the current guest's stored conversation, memory, and feedback session identifiers are transferred to the new account before the guest cookie is cleared.
- The API never accepts an owner/session prefix from the browser; it derives the owner from the authenticated token or guest cookie.
- The conversation list is limited to the latest 60 sessions.

## Free preview policy

This UI change does not alter the free preview limits: guest 8 messages/day, registered user 30 messages/day, and 3 messages/minute. No paid services, billing, or subscription enforcement are introduced.

## Validation

The implementation adds API tests for guest isolation, registered conversation history, guest-to-account migration, exact username-prefix isolation, and the public chat UI contract.

- GitHub Actions: **210 passed, 1 warning**.
- Render deployment: **Live** on commit `aef5e034f99ea5716c2630929d908b0e0a44d35a`.
- Production health check: `status=ok`.
- Public page smoke check: chat composer, new-chat control, conversation list, and settings panel are present.
- No paid infrastructure, billing integration, or subscription enforcement was added.
