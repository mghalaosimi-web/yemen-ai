# Yemen AI — Unified UI/UX Rebuild & Delivery Plan

> **Document ID:** YAI-UI-PLAN-001  
> **Version:** 1.0.0  
> **Status:** APPROVED BASELINE FOR IMPLEMENTATION PLANNING  
> **Repository:** `mghalaosimi-web/yemen-ai`  
> **Target branch:** `main` (integration through reviewed feature branches)  
> **Scope:** Complete user-interface, navigation, interaction, responsive, accessibility, and frontend quality overhaul.  
> **Explicit exclusion:** External knowledge-source/provider integrations and changes to the knowledge corpus are deferred until this UI plan is implemented and accepted.

---

## 1. Executive decision

Yemen AI requires a coordinated redesign of its interface architecture, not a cosmetic restyling of the existing pages. The repository contains several functional portals and a substantial API surface, but the current user journeys do not expose those capabilities in a sufficiently coherent, discoverable, role-aware experience.

This plan establishes one product-wide interface system, one navigation and permission model, and a set of role-oriented portals. Work is to be delivered as a coordinated team effort with parallel workstreams after a shared interface contract is agreed. Each workstream owns isolated files or modules; one integration owner controls shared foundations, merges, regression checks, and final acceptance.

**Delivery principle:** implement the complete UI scope as one coordinated program, with parallel execution and continuous integration—not as unrelated redesigns, isolated mockups, or a sequence of disconnected page patches.

## 2. Baseline findings and verified scope

The implementation baseline was inspected in the repository's `main` branch. The current frontend is primarily static HTML, one shared CSS file, and a shared JavaScript file:

- `app/static/index.html`: login/entry page.
- `app/static/user.html`: user-facing assistant experience; the current `GET /` handler serves this file.
- `app/static/dashboard.html`: dashboard page.
- `app/static/training.html`: training and dataset operations.
- `app/static/developer.html`: developer/operations and administrative controls.
- `app/static/style.css`: shared visual styles.
- `app/static/app.js`: shared interaction logic.
- `app/main.py`: page routes and portal role gate.

The page routes currently include `/`, `/login`, `/training`, `/developer`, `/user`, and `/dashboard`. Portal access is role-gated on the server for selected routes. The frontend must still render navigation and actions according to the authenticated user's effective permissions; hiding a link is not a substitute for server-side authorization.

The API surface includes, among other areas, authentication, chat, conversations, documents, document search and analysis, datasets, ingestion, knowledge records, training, auto-sync, graph operations, model configuration, users, settings, activities, audit, system events, exports, and study courses. Several API capabilities do not yet have a clear dedicated UI journey. Every API route must be mapped to a UI owner or explicitly classified as internal/service-only; the team must not expose unsafe administrative operations merely because an endpoint exists.

The current language switch changes document language/direction but does not translate the complete interface. The responsive CSS contains only a small set of breakpoints, and the current sidebar collapse/mobile behavior needs functional verification. These are implementation findings to resolve, not assumptions that every existing behavior is broken.

### Evidence and source files

- [Application page routing and portal gate](../app/main.py)
- [Primary API routes](../app/api/routes.py)
- [Training API](../backend/api/training.py)
- [Intelligence API](../backend/api/intelligence.py)
- [Graph API](../backend/api/graph.py)
- [Model configuration API](../backend/api/models.py)
- [Shared frontend JavaScript](../app/static/app.js)
- [Shared frontend stylesheet](../app/static/style.css)
- [Current frontend pages](../app/static/)

## 3. Product outcomes

The rebuilt interface must achieve all of the following:

1. Make every supported capability discoverable in the correct user journey.
2. Give each role a focused workspace and navigation model.
3. Deliver genuine Arabic and English localization, including RTL/LTR layout, not merely a direction toggle.
4. Provide consistent light and dark themes across every page and component.
5. Work from 320 CSS pixels through wide desktop layouts without broken controls or accidental horizontal page scrolling.
6. Separate student/user experiences from training, administration, and developer/operations work.
7. Provide clear loading, empty, success, warning, error, permission-denied, and offline states.
8. Preserve existing backend contracts and data ownership boundaries unless a separately reviewed backend change is required.
9. Make critical workflows testable with Playwright and accessible to keyboard and assistive-technology users.
10. Avoid introducing paid services, paid UI kits, paid fonts, paid icon packs, or new infrastructure costs without explicit owner approval.

## 4. Non-goals and change controls

This UI program does **not** authorize the team to:

- Add, replace, or connect external knowledge sources, search providers, model providers, or paid APIs.
- Change RAG retrieval policy, training semantics, model behavior, data ingestion rules, or knowledge-corpus contents.
- Change database schemas, migrations, authentication semantics, role definitions, or access-control rules without a separately reviewed technical requirement.
- Remove an existing API or feature because it is not currently visible in the UI.
- Claim a feature is complete merely because a screen or button exists.
- Replace the existing frontend stack with React, Next.js, or another framework as an unreviewed side task.
- Add demo credentials, secrets, tokens, or environment values to source control.
- merge unreviewed work directly into `main`.

The initial implementation should use the repository's existing frontend architecture and dependencies. A framework migration may be proposed only as a separate, evidence-backed decision with cost, compatibility, deployment, and migration analysis.

## 5. Target information architecture

Yemen AI will have a shared application shell and role-aware portals. These are product areas and navigation groups; they do not imply that every role receives every route.

### 5.1 Public entry and account

- Public landing/entry experience.
- Sign in and sign out.
- Session-expired and access-denied experiences.
- Account profile and personal preferences where supported.
- Language and theme selection.
- Clear distinction between guest access and authenticated access, matching the backend's actual policy.

The team must resolve the current route semantics explicitly: `/` is presently the assistant page, while `/login` serves the login page. The redesign must document the intended behavior for guests, signed-in users, and protected pages, then preserve the existing guest policy unless the owner separately approves a change.

### 5.2 Student and general-user portal

1. Personal home / workspace overview.
2. AI assistant and new conversation.
3. Conversation history and conversation details.
4. My documents / document library.
5. Document upload and processing status.
6. Document reader/details.
7. Document summary and key points.
8. Document outline and search.
9. Compare documents.
10. Study-plan generation and plan view.
11. Quiz generation and quiz-taking experience.
12. Courses and study materials, when backed by the existing study-course API.
13. Saved items and useful outputs, only where persistence is supported.
14. Account and personal preferences.

Each screen must show only actions supported by the backend. Where an API or persistence contract is missing, mark the action unavailable or create a separately scoped backend requirement; do not simulate a successful operation.

### 5.3 Assistant workspace

The assistant must be a first-class workspace rather than a single text box embedded in a general page.

- Conversation list with search and clear active state.
- New conversation action.
- Message timeline with distinct user and assistant messages.
- Composer with send, attachment, and supported input affordances.
- Upload progress and document-processing state.
- Active document context, with a clear remove/switch action.
- Source/citation area when the response actually contains source metadata.
- Message actions such as copy, retry, and export only when implemented.
- Feedback controls connected to the feedback endpoint where appropriate.
- Explicit pending, streaming (only if supported), failed, and retry states.
- Accessible keyboard behavior and mobile composer behavior.

Do not display fabricated citations, fabricated confidence scores, or fake model/tool activity.

### 5.4 Training and knowledge operations portal

Organize the current training page into dedicated views:

1. Training overview and metrics.
2. Dataset library and dataset details.
3. Dataset creation and editing where supported.
4. File upload and file validation.
5. Ingestion jobs and processing status.
6. Knowledge records and manual knowledge entry.
7. Training runs and run details.
8. Training status and failure details.
9. Auto-sync status and controlled run action.
10. Knowledge/ingestion quality and diagnostics, only where measurable data exists.

Destructive actions must have confirmation, clear consequences, and visible result states. Long-running operations must not look like ordinary synchronous form submissions.

### 5.5 Administration portal

Separate institution/platform administration from developer tooling:

- Administration overview.
- User directory, search, filtering, and user details.
- Role assignment with permission-aware controls.
- Account status and lifecycle actions, only where supported.
- Platform settings, grouped by category and safely typed.
- Activity and audit history.
- System events and operational notices.
- Usage/quota views only if the backend provides authoritative measurements.
- Security/session management only where backed by server-side controls.

Do not expose secret values in the UI, logs, browser storage, or API responses. Sensitive settings should be masked and handled through secure server-side configuration flows.

### 5.6 Developer and operations portal

- Runtime/service health.
- API and dependency status.
- Model/provider configuration status (secrets masked).
- Active model and reload controls, with confirmation and result reporting.
- Logs and diagnostic events with filtering.
- RAG/index status and rebuild actions, permission-gated and confirmed.
- Knowledge graph overview and search.
- Background job status.
- Audit/diagnostic views.
- API documentation and developer guidance.

The developer portal is for technical operations. It must not become a second user administration page or a dumping ground for unrelated settings.

## 6. Role and permission presentation

Create a single permission-to-navigation matrix from the backend's authoritative role model. At minimum, review the existing roles `admin`, `developer`, `trainer`, and `user`; do not invent new role names or silently change privileges.

For each route and action, record:

- Required role/permission.
- Whether guests may access it.
- Whether the action is read-only, mutating, or destructive.
- The backend endpoint and expected response.
- The UI state for denied access.
- Whether the item appears in navigation, a contextual action menu, or nowhere.

Rules:

- Server-side authorization remains authoritative.
- Frontend navigation and controls must reflect the authenticated user's permissions.
- A hidden button is not authorization.
- Direct URL access must be tested.
- API calls must handle 401 and 403 consistently.
- Never infer permissions from a display label or local storage value.

## 7. Unified design system

Create a documented token layer before portal-specific styling.

### 7.1 Visual direction

The visual identity should be academic, trustworthy, calm, and product-focused—not a generic gaming dashboard or a decorative marketing template. Use restrained surfaces, clear hierarchy, generous spacing, readable typography, and meaningful data visualization.

### 7.2 Design tokens

Define semantic tokens for:

- Background, surface, elevated surface, overlay.
- Primary text, secondary text, muted text, disabled text.
- Borders, separators, focus ring.
- Primary action, secondary action, accent, danger, warning, success, information.
- Sidebar and navigation states.
- Elevation/shadows and radii.
- Spacing scale and layout widths.
- Typography scale, line height, and font weights.
- Motion duration and easing.

Tokens must be semantic rather than hard-coded independently in each page. Light and dark themes must both meet contrast requirements. Do not use color alone to communicate status.

### 7.3 Typography, icons, and components

- Use the existing bundled/approved fonts where possible; do not depend on a third-party font CDN for core rendering.
- Use one consistent icon set and consistent icon sizing/stroke.
- Icons must have accessible names when they are the only visible label.
- Establish reusable patterns for buttons, icon buttons, inputs, selects, textareas, checkboxes, radio groups, tabs, breadcrumbs, cards, tables, badges, alerts, toasts, dialogs, dropdowns, pagination, skeletons, empty states, and page headers.
- Define button variants and sizes; do not invent a new style per screen.
- Destructive actions must be visually distinct and require confirmation.
- Forms must show labels, validation, helper text, and actionable error messages.

### 7.4 Shared application shell

The shared shell must define:

- Responsive sidebar/navigation.
- Mobile navigation drawer with backdrop and close behavior.
- Top bar with page title/breadcrumbs, global actions, language, theme, and account controls.
- Main content width and spacing.
- Consistent page header and action placement.
- Notification/toast host.
- Dialog and overlay behavior.
- Keyboard focus management and escape-to-close behavior.

The shell must support portal-specific navigation configuration without duplicating the shell implementation.

## 8. Localization, RTL/LTR, and themes

Arabic and English are complete interface locales.

Requirements:

- Central translation dictionaries or an equivalent explicit localization layer.
- No user-visible hard-coded strings in page scripts where they should be translated.
- Correct `lang` and `dir` attributes per active locale.
- Logical CSS properties (`margin-inline`, `padding-inline`, `inset-inline`, `text-align: start`) rather than left/right assumptions.
- Correct ordering and alignment of icons, controls, tables, breadcrumbs, dialogs, and navigation in RTL and LTR.
- Localized dates, numbers, plural forms, validation, empty states, and error messages.
- Language choice persists safely and is restored on navigation.
- Theme choice persists safely and applies consistently on every page.
- Theme and locale changes must not reset form state or active work unexpectedly.

A language switch is not complete until every visible label, status, error, modal, menu item, and dynamic message changes language correctly.

## 9. Responsive behavior

Test at minimum these viewport widths: 320, 360, 390, 430, 768, 1024, 1280, and 1440 CSS pixels.

Required behavior:

- No clipped primary actions or inaccessible navigation.
- No unintended horizontal page scrolling.
- Tables use deliberate responsive treatment: controlled horizontal table container, card transformation where useful, or prioritized columns.
- Dialogs fit within the viewport and remain scrollable.
- Forms collapse cleanly and retain logical reading order.
- Chat composer remains visible and usable with the on-screen keyboard.
- Sidebar drawer opens, closes, traps focus when modal, and restores focus.
- Touch targets are comfortably usable.
- Charts and metrics reflow without losing labels or context.

Do not treat a desktop screenshot scaled down as evidence of a mobile-ready design.

## 10. Accessibility and interaction quality

Target WCAG 2.2 AA.

Minimum requirements:

- Semantic landmarks and correct heading hierarchy.
- Visible keyboard focus on all interactive controls.
- Full keyboard access; no keyboard traps except correctly managed modal dialogs.
- Accessible labels and descriptions for form controls.
- Dialog focus entry, focus containment, Escape handling, and focus restoration.
- Sufficient text and non-text contrast.
- Meaningful alternative text for informative images; decorative images ignored by assistive technology.
- Status changes announced appropriately to screen readers.
- Error identification and recovery guidance.
- Reduced-motion preference respected.
- No color-only status or instruction.
- Accessible names for icon-only controls.
- Zoom/reflow and text resizing do not hide functionality.

Accessibility checks must combine automated tools with manual keyboard and screen-reader-oriented review. Automated scores alone are not acceptance.

## 11. API-to-UI coverage contract

Create and maintain a traceability matrix with one row per relevant API capability:

| API capability | UI destination | Role | Operation type | State/error handling | Test |
|---|---|---|---|---|---|
| Chat and conversations | Assistant workspace | Guest/user as backend permits | Read/write | Pending, empty, error, retry | E2E |
| Document CRUD/search | Document library/details | Authorized user | Read/write/delete | Upload, processing, empty, denied | E2E |
| Document analysis | Document workspace | Authorized user | Read/generate | Loading, no result, failure | E2E |
| Study courses | Courses/study area | Authorized role | Read/write | Empty, validation, error | E2E |
| Datasets and ingestion | Training portal | Trainer/admin as permitted | Read/write | Upload, queued, failed, complete | E2E |
| Training and auto-sync | Training operations | Authorized role | Mutating | Running, success, failure | E2E |
| Knowledge records | Knowledge library | Authorized role | Read/write/delete | Empty, validation, error | E2E |
| Users and roles | Administration | Admin | Read/write/delete | Denied, confirmation, result | E2E |
| Settings | Administration | Admin | Read/write | Masking, validation, failure | E2E |
| Model configuration | Developer operations | Authorized developer/admin | Read/write/reload | Masked secrets, confirmation | E2E |
| Graph and index operations | Developer operations | Authorized developer/admin | Read/search/rebuild | Empty, running, failure | E2E |
| Activities/audit/events | Administration/operations | Authorized role | Read | Empty, filter, pagination | E2E |
| Exports | Contextual user workflow | Authorized user | Generate/download | Pending, invalid, failure | E2E |

This matrix is a starting map, not permission approval. Confirm exact request/response schemas, route prefixes, authorization dependencies, and role rules from source before implementing each connector. Mark endpoints with no safe or meaningful user-facing use as internal-only with a written reason. Do not expose every endpoint indiscriminately.

## 12. Parallel team execution model

The owner wants the UI program completed as one coordinated effort by a team working in parallel. Use the following model.

### 12.1 Team roles

| Workstream | Primary ownership | Deliverables |
|---|---|---|
| A — Product architecture & integration | Integration lead | Route map, role matrix, shared shell contract, integration, release gate |
| B — Design system & accessibility | Design-system lead | Tokens, components, typography, icon rules, accessibility patterns |
| C — Student/user & assistant | User-experience lead | User portal, chat, conversations, documents, study flows |
| D — Training & knowledge operations | Data-portal lead | Datasets, uploads, ingestion, knowledge, training, auto-sync |
| E — Administration | Admin-portal lead | Users, roles, settings, activities, audit, events |
| F — Developer & operations | Developer-tools lead | Runtime, models, graph, diagnostics, logs, API documentation |
| G — Quality engineering | QA lead | Playwright suite, responsive, RTL/LTR, theme, accessibility, regression |

One person may cover multiple roles if the team is small, but ownership and review responsibility must remain explicit.

### 12.2 Parallelization rule

Begin with a short, mandatory contract checkpoint: route inventory, role matrix, design tokens, component API, localization key strategy, shared shell interfaces, and file ownership. Immediately after that checkpoint, workstreams B–G proceed concurrently against the agreed contract. Workstream A integrates continuously and resolves cross-workstream conflicts. QA starts with test scaffolding and expands coverage as each workstream becomes available.

Parallel work must not mean multiple contributors editing the same shared file at the same time.

### 12.3 File and module ownership

- Shared shell, route registry, tokens, and global styles: workstream A/B only.
- User portal and assistant modules: workstream C.
- Training and knowledge modules: workstream D.
- Administration modules: workstream E.
- Developer/operations modules: workstream F.
- Test infrastructure and test specs: workstream G.
- Shared component changes require review from the design-system owner and integration lead.
- Avoid one giant `app.js` and one giant page stylesheet. Split by feature/module using the existing stack's supported loading/build approach. Do not introduce an unreviewed bundler or framework migration.

### 12.4 Branch and integration policy

- Use one feature branch per workstream, named consistently, for example `feat/ui-foundation`, `feat/ui-user-assistant`, `feat/ui-training`, `feat/ui-admin`, `feat/ui-developer-ops`, and `test/ui-e2e`.
- Do not commit directly to `main`.
- Keep pull requests focused on one workstream and include screenshots or short recordings for changed screens.
- Require CI, review, and QA evidence before merge.
- Merge shared foundations first; feature work may proceed in parallel using the published component contract and temporary adapters where necessary.
- Rebase/update branches regularly and resolve conflicts with the owning lead.
- No workstream may overwrite another workstream's files or silently change shared tokens/contracts.
- Integration lead owns the final integrated build and release decision.

### 12.5 Definition of parallel completion

The program is complete only when all workstreams are integrated into one consistent application. Separate unmerged PRs, mockups, isolated screenshots, or pages that do not work with real API responses do not count as completion.

## 13. Required implementation artifacts

The team must produce and maintain:

1. UI route and page inventory.
2. Role-to-route and role-to-action permission matrix.
3. API-to-UI traceability matrix.
4. User journeys and flow diagrams for critical tasks.
5. Design tokens and component catalogue.
6. Arabic/English localization key inventory.
7. Responsive behavior specification.
8. Accessibility checklist and findings.
9. Page-by-page implementation checklist.
10. Playwright test plan and execution report.
11. Visual regression screenshots for agreed viewports.
12. Integration report listing completed, partial, blocked, and unimplemented items.
13. Updated README and this plan's status/change log.

## 14. Testing and quality gates

### 14.1 Automated functional tests

Use Playwright for browser E2E coverage. At minimum test:

- Guest entry and permitted guest chat behavior.
- Login, logout, expired session, and denied access.
- Role-specific navigation and direct URL restrictions.
- Conversation create, send, reload/history, and error recovery.
- Document upload, processing, details, search, and delete where supported.
- Document analysis workflows that have valid backend contracts.
- Dataset creation/upload/ingestion and training status.
- Knowledge create/list/delete where authorized.
- User and role management where authorized.
- Settings and model configuration with secret masking.
- Language switching across every portal.
- Theme persistence across navigation.
- Mobile menu, dialogs, forms, tables, and chat composer.
- Export behavior and download validation.

Tests must use controlled fixtures/test accounts and must not run destructive operations against production data.

### 14.2 Visual and responsive checks

Capture screenshots for every portal in Arabic RTL and English LTR, light and dark themes, at representative mobile/tablet/desktop widths. Review layout overflow, clipping, alignment, hierarchy, empty states, long text, and table behavior.

### 14.3 Accessibility checks

Run automated accessibility checks on representative screens, then perform manual keyboard review for all critical flows. Record and resolve violations; do not hide issues by disabling rules.

### 14.4 Performance checks

Measure real page performance on the deployed or representative production build. Track Core Web Vitals where measurable:

- LCP target: 2.5 seconds or less.
- INP target: 200 milliseconds or less.
- CLS target: 0.1 or less.

These are targets to measure, not claims of current performance. Avoid unnecessary libraries, oversized images, render-blocking resources, and duplicate page-level scripts.

### 14.5 Security checks

- Verify server-side authorization on every protected action.
- Ensure no secrets or sensitive user content are exposed in client logs.
- Validate uploads and display safe filenames/content metadata.
- Prevent unsafe HTML injection; render user/assistant content safely.
- Do not trust client-side role claims.
- Confirm destructive actions and audit relevant administrative operations.
- Keep production data isolated from test fixtures.

## 15. Acceptance criteria

The UI program cannot be marked complete until all criteria below are met:

- [ ] Every approved portal and page in the route inventory is implemented.
- [ ] Every visible navigation item leads to a valid, authorized destination.
- [ ] Role-specific navigation and direct URL/API authorization are tested.
- [ ] Arabic and English fully translate static and dynamic interface strings.
- [ ] RTL and LTR layouts are independently reviewed.
- [ ] Light and dark themes are consistent and persistent.
- [ ] Required viewport widths work without broken primary workflows.
- [ ] Every visible control has a real, tested action or is clearly disabled with an explanation.
- [ ] Loading, empty, success, warning, error, denied, and offline states are handled.
- [ ] API-to-UI traceability has no unexplained gaps.
- [ ] No existing backend capability was silently removed.
- [ ] WCAG 2.2 AA review is completed with documented exceptions, if any.
- [ ] Playwright critical-path suite passes.
- [ ] Visual regression evidence is attached to the release report.
- [ ] Performance has been measured and results documented.
- [ ] No new paid dependency or service was introduced without approval.
- [ ] README, route map, permission matrix, and handover report are updated.
- [ ] All workstream PRs are integrated and reviewed.

## 16. Delivery sequence and checkpoints

The work is parallelized, but integration has explicit gates:

**Checkpoint 0 — Baseline freeze and contract**
- Confirm current branch/commit and preserve a rollback point.
- Inventory all pages, routes, endpoints, roles, and current behavior.
- Approve route map, permission matrix, tokens, component interfaces, and ownership boundaries.

**Checkpoint 1 — Shared foundation**
- Build the shell, design tokens, reusable components, localization, themes, and test scaffolding.
- Publish stable contracts to all workstreams.

**Checkpoint 2 — Parallel portal implementation**
- Implement user/assistant, training, administration, and developer/operations portals concurrently.
- QA writes and runs tests as features become available.
- Integration lead merges continuously and prevents drift.

**Checkpoint 3 — Full integration**
- Connect every approved screen to real API contracts.
- Resolve navigation, authorization, localization, theme, and shared-state inconsistencies.
- Remove obsolete duplicate UI only after replacement is verified.

**Checkpoint 4 — Verification and release**
- Complete functional, responsive, visual, accessibility, security, and performance checks.
- Publish a factual implementation report.
- Release only after the acceptance checklist is satisfied.

No calendar estimate or completion percentage should be invented before team capacity and task sizing are known.

## 17. Risk register and controls

| Risk | Control |
|---|---|
| Parallel edits collide | Explicit file ownership, feature branches, integration lead |
| UI exposes unauthorized controls | Server-authoritative permission matrix and direct-route/API tests |
| UI implies unsupported backend behavior | API contract review and traceability matrix |
| Localization is partial | Central dictionary and automated locale coverage |
| Existing behavior regresses | Baseline tests and regression suite |
| Scope expands into integrations | External source/provider work explicitly deferred |
| New dependencies create cost or risk | Existing stack first; owner approval for additions |
| Large pages remain monolithic | Feature-level modules and component boundaries |
| Visual redesign hides operational errors | Explicit state design and real API error handling |
| Completion is claimed prematurely | Acceptance checklist and evidence-based report |

## 18. Definition of done and change log

A task is done only when its implementation is merged, connected to the real contract, tested, reviewed in both locales and themes where relevant, and documented. A mockup, static placeholder, unmerged branch, or unverified button is not done.

### Change log

- **1.0.0 — 2026-12-25:** Initial unified UI/UX rebuild plan established from the current repository inspection. Defines portals, role-aware navigation, design system, localization, responsive and accessibility requirements, parallel workstreams, integration policy, test gates, and acceptance criteria.

---

## 19. Instructions to every implementation contributor

Before changing code:

1. Read this document and the current README.
2. Inspect the actual page, API contract, and authorization logic you own.
3. Confirm your workstream's file ownership and branch.
4. Report any mismatch between this plan and the code before making assumptions.
5. Preserve existing supported behavior unless the owner approves a change.

During implementation:

1. Build against shared tokens and component contracts.
2. Use real API responses; do not hard-code successful data.
3. Include Arabic/English, RTL/LTR, light/dark, and responsive behavior.
4. Add automated tests with the feature.
5. Keep commits reviewable and document blockers.

At handover, provide:

- Files changed and PR link.
- Screens/pages completed.
- API routes connected.
- Tests executed and exact results.
- Screenshots across required locales/themes/viewports.
- Accessibility/performance findings.
- Known gaps and explicit reasons.

**Final rule:** All workstreams contribute to one Yemen AI product experience. Do not ship disconnected portals that merely share a logo; they must share one coherent design system, permission model, navigation language, and quality standard.


---

## Status reconciliation — 2026-12-26

For the current cross-plan implementation state, verified code evidence, CI boundaries, and remaining release gates, see [IMPLEMENTATION_STATUS_2026-12-26.md](IMPLEMENTATION_STATUS_2026-12-26.md). This status addendum supersedes older baseline/status statements in this document where they conflict; it does not mark the plan complete or certify production readiness.
