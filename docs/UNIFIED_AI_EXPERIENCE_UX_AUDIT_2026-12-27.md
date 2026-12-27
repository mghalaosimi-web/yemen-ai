# Yemen AI — Unified AI Experience UX Audit

**Date:** 2026-12-27  
**Repository:** `mghalaosimi-web/yemen-ai`  
**Base:** `main` at `4c928f890902222336ed7ce437e1af05279c00ec`  
**Working branch:** `feat/unified-ai-experience-ux-2026-12-27`  
**Scope:** Frontend source inspection and safe UX changes only.

## 1. Repository and parallel-work safety

- Default branch is `main`; no open pull requests were returned by GitHub at audit time.
- The active backend research branch `fix/agent-external-research-tools-2026-12-27` is seven commits ahead of `main` and changes only backend orchestration/provider/research files plus backend tests.
- This UX branch starts from the current `main` head. No backend, provider configuration, database, API contract, or deployment files are changed.
- Production deployment was not modified.

## 2. Existing experience map (source-verified)

| Surface | Entry / component | Existing responsibility |
|---|---|---|
| Public entry | `/` and `/assistant` | Main assistant experience; `/` serves the assistant HTML for guests |
| Authentication | `/login`, auth modal | Sign-in and registration |
| Conversation shell | `app/static/03-ai-assistant.html` | Main chat, welcome state, composer, conversation history |
| Conversation state and API interaction | `app/static/js/portal-v2.js` | Conversation list, settings, mode persistence, message submission, session handling |
| Shared visual system | `app/static/css/tokens.css`, `shell.css`, `components.css`, `portal-fixes.css` | Tokens, layout, components, responsive and portal fixes |
| Voice | `app/static/js/voice-tools.js`, `voice-tools.css` | Recording, local transcription and audio preview |
| Python / analysis UI | `app/static/js/python-tools-ui.js`, `python-tools.css` | Tool catalog, OCR and tabular analysis controls |
| Document viewer | `#docViewerPane` | Contextual document preview, zoom, fullscreen and delete |
| Source details | `#sourceDrawer` | Source metadata, excerpt, original link and feedback |
| Conversation history | `#chatSidebar`, `#conversationList` | New chat, search, history, quota, settings and account |
| Auxiliary surfaces | `#cmdkDialog`, `#notifDrawer`, auth/export dialogs | Quick search, notifications, authentication and export |

## 3. Current interaction inventory

- Main composer: message textarea, submit button, direct document attachment, voice recording, analysis panel toggle, AI mode selector and automatic voice playback.
- Additional-actions menu: audio file selection and conversation export, with duplicate controls removed in this branch.
- Modes exposed in the public composer: `fast`, `deep`, `agent`. The UI persists the selection and submits `ai_mode` with the existing chat request.
- Conversation preferences: response language, response detail, response style and retrieval scope.
- Contextual panes: document viewer and source drawer.
- Existing Playwright coverage: public assistant load, message send, new conversation, tools panel, voice lifecycle, mobile composer, failed-send preservation and document scope reset.

## 4. Verified UX findings

1. The composer exposed direct attachment and analysis controls while the additional-actions menu repeated those same actions. This created redundant paths.
2. Conversation settings were reachable from both the sidebar and the additional-actions menu.
3. The existing Agent option described model collaboration; current `main` mode tests and orchestration code confirm an `AgentProvider` that coordinates OpenRouter and Gemini. This must not be represented as proof of general-purpose tool calling.
4. The analysis panel currently groups tool registry information, OCR and tabular data/chart operations. It is functional as a contextual panel but is a broad surface that will need further task-oriented information architecture.
5. The assistant page includes distinct contextual UI for documents, sources, notifications, quick search, authentication and export. These are not all separate routes.

## 5. Changes in this UX branch

- Removed the duplicate document-attachment, analysis and settings entries from the additional-actions menu. Their primary controls remain available in the composer or sidebar.
- Kept audio-file transcription and export in the additional-actions menu.
- Added explicit menu semantics to the additional-actions trigger (`aria-haspopup="menu"`).
- Reworded the Agent option to describe the verified behavior (coordination between models and a unified answer), avoiding an unsupported claim that this UI mode already represents general-purpose Agent Tool Calling.
- Added a UI contract test for non-duplicated composer actions and truthful Agent wording.

## 6. Explicit boundaries and outstanding verification

- No visual browser session or Playwright execution was available during this source-only pass. Production URL access through the available web reader was blocked, and GitHub source access does not provide a live interactive browser.
- Therefore actual screenshot comparison, live responsive rendering, keyboard traversal, screen-reader behavior, color contrast measurement, and E2E results remain **NOT TESTED**.
- The UI mode selector currently maps to the existing `fast/deep/agent` API contract. Any future UI for provider/model identity or true tool-executing Agent mode requires backend capability/status evidence and coordination; no API contract was changed here.
- No claim is made that all listed features are available to every account or provider at runtime.
- No deployment was started, and no changes were merged to `main`.

## 7. Status ledger

| Check | Status | Evidence |
|---|---|---|
| Repository and default branch | VERIFIED | GitHub repository metadata |
| Current main SHA | VERIFIED | `4c928f890902222336ed7ce437e1af05279c00ec` |
| Backend parallel branch boundary | VERIFIED | GitHub compare API changed-file list |
| Frontend source inventory | VERIFIED IN SOURCE | Static HTML, JS, CSS and route inspection |
| Composer duplicate action cleanup | IMPLEMENTED | Assistant HTML diff |
| Agent label accuracy | IMPLEMENTED | Assistant HTML diff and mode tests |
| UI contract test added | IMPLEMENTED | `tests/test_ui_contract.py` |
| Playwright execution | NOT TESTED | No browser/runtime execution in this session |
| Visual screenshots | NOT TESTED | Live URL unavailable to browser reader |
| Accessibility audit | NOT TESTED | Requires browser-based validation |
| Production deployment | NOT STARTED | Explicitly out of scope |
