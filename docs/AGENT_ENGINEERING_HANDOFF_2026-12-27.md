# Yemen AI — Agent Engineering Handoff (2026-12-27)

> Purpose: concise, evidence-labelled continuation guide for the next AI agent/developer. This is an operational handoff, not a declaration that the product is production-ready.
> Repository: [mghalaosimi-web/yemen-ai](https://github.com/mghalaosimi-web/yemen-ai) · Branch reported for this work: `main` · Deployment reported: Render.

## 1. Current objective

Fix the conversational routing issue where Yemen AI answered only from local knowledge even when cloud model credentials were configured; ensure local abstentions can escalate to a cloud LLM; preserve low-cost operation; and document the exact verification state so the next agent can continue without repeating completed work.

## 2. Repository and service references

- Repository: https://github.com/mghalaosimi-web/yemen-ai
- Branch referenced by the work log: `main`
- Render service: `yemen-ai-platform`
- Render URL: https://yemen-ai-platform.onrender.com
- Login: https://yemen-ai-platform.onrender.com/login
- Health endpoint: https://yemen-ai-platform.onrender.com/api/health
- Render service ID supplied in the work log: `srv-dcn8o1ei0phs73f36ie0`

The repository commits listed below were independently fetched from GitHub and their existence, subjects, and changed-file lists were confirmed. Render configuration and live deployment state are not fully verifiable from GitHub commit data alone.

## 3. Changes confirmed in GitHub history

All seven commit references below were successfully retrieved from GitHub.

| Commit | Change | Confirmed files / effect |
|---|---|---|
| [4c143cf](https://github.com/mghalaosimi-web/yemen-ai/commit/4c143cf89e20b9970ceda03d18b818eeb1aacc5d) | Prioritize Gemini in hybrid provider and isolate chat preferences | `backend/ai/provider.py`, `backend/ai/factory.py`, `app/api/routes.py`, `app/static/js/portal-v2.js`, `render.yaml`. Preferences are sent separately from the user message; Gemini key/provider selection was adjusted. |
| [ddebb07](https://github.com/mghalaosimi-web/yemen-ai/commit/ddebb07dcf9dea712769b38f22abc3c7a337e9cd) | Add OpenRouter as secondary cloud fallback | Provider/factory and Render blueprint changes for secondary cloud fallback. |
| [13730c5](https://github.com/mghalaosimi-web/yemen-ai/commit/13730c5a8fdbf1dd83aceaeeba6f749d699d55b6) | Add Mistral as third cloud fallback | Provider chain expanded to include Mistral after Gemini and OpenRouter. |
| [fc325b6](https://github.com/mghalaosimi-web/yemen-ai/commit/fc325b69106aff0d1a57efa6983b2e39b86e0450) | Add Google OAuth login/account linking | Google status/login/callback routes, account persistence, guest-session migration, login UI and Render variable declarations. |
| [e9addc1](https://github.com/mghalaosimi-web/yemen-ai/commit/e9addc1092648b1368954583cee62d198db5cdbc) | Add scheduled Render keep-alive workflow | `.github/workflows/keep-alive.yml` pings the health endpoint every 10 minutes. Actual Actions schedule success and Render sleep prevention still require operational verification. |
| [187b6a1](https://github.com/mghalaosimi-web/yemen-ai/commit/187b6a1e79632191ebbbe4d5bea356f61b4efef2) | Change model IDs | `backend/ai/provider.py`, `backend/ai/factory.py`, `render.yaml`; configured model identifiers reported as `gemini-3.5-flash-lite` and `openrouter/free`, with protection against empty OpenAI-compatible content. |
| [d10d37c](https://github.com/mghalaosimi-web/yemen-ai/commit/d10d37c8ac3a6bef62f740ec06b6e5f67c07776a) | Escalate local-simple abstentions to cloud LLM | `backend/services/conversation_orchestrator.py`; an abstaining local-simple response can proceed to cloud generation when a cloud provider is available. |

### Important interpretation of the latest routing fix

The confirmed diff in `d10d37c` defines local abstention as either an `abstain` marker in the local pipeline metadata or local confidence `<= 0.15`. The local-simple branch returns the local answer only when it did not abstain, or when no cloud provider is available. This changes routing logic; it does **not** prove the live website has deployed the commit or that every casual message now produces a good answer.

## 4. Provider and credential configuration

The following variable names were reported as configured/used. Never print, commit, copy into documentation, or request the values of secrets.

### Cloud providers

- `GEMINI_API_KEY`
- `GEMINI_MODEL` — reported value: `gemini-3.5-flash-lite`
- `OPENROUTER_API_KEY`
- `OPENROUTER_MODEL` — reported value: `openrouter/free`
- `MISTRAL_API_KEY`
- `MISTRAL_MODEL`

### Google OAuth

- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`

The OAuth callback URI that must match the Google Cloud Console configuration is:
`https://yemen-ai-platform.onrender.com/api/auth/google/callback`

### Existing application variables reported

- `AI_PROVIDER=hybrid`
- `AI_API_BASE_URL`
- `AI_MODEL`
- `AI_API_KEY`
- `YEMEN_AI_ENV=production`
- `YEMEN_AI_VECTOR_STORE=sqlite`
- `YEMEN_AI_COOKIE_SECURE=true`
- `YEMEN_AI_SECRET_KEY`
- `YEMEN_AI_BOOTSTRAP_ADMIN_USER`
- `YEMEN_AI_BOOTSTRAP_ADMIN_PASSWORD`

These names are documentation only. Confirm actual runtime presence through Render's environment UI or a safe redacted diagnostic; never expose values in logs or chat.

## 5. Verification ledger

### A. GitHub-confirmed

- All seven commit IDs in section 3 exist and their commit metadata/diffs were retrieved from GitHub.
- `d10d37c` modifies the local-simple abstention routing condition in `backend/services/conversation_orchestrator.py`.
- `fc325b6` includes the Google OAuth route, database, service, frontend, and Render blueprint files.
- `e9addc1` adds the keep-alive workflow file.

### B. Reported by the previous working session — not independently re-run during this handoff

- Gemini direct API probe: HTTP 200 using `gemini-3.5-flash-lite`.
- Gemini via live `/api/chat`: reported `provider: Gemini`, `fallback_reason: None`, `status: ok`.
- OpenRouter `/api/v1/models`: reported HTTP 200 and 460 models; chat model configured as `openrouter/free`.
- Mistral `/v1/models`: reported HTTP 200 and 55 models; chat completions returned HTTP 402 because the account did not have an activated plan. Do not assume Mistral chat is usable/free.
- Automated tests reported: 26 passed across provider circuit breaker, local-first routing, public free chat, research director, and model tests; another reported run of 20 passed across app/access/UI/public-chat tests; after `d10d37c`, 10 passed across local-first routing and public free chat.
- JavaScript syntax checks reported OK for `portal-v2.js`, `voice-tools.js`, and `app.js`.
- Google OAuth client ID and secret were reported saved in Render with HTTP 200.
- Render deploy `dep-dcok4fui0phs73bde37g` was reported started for OAuth; deploy `dep-dcok635ckfvc738vg2gg` was reported started for model changes; the latter was reported live.
- The latest `d10d37c` deploy was reported as starting after push.

These are historical session reports, not independent live checks performed while writing this document. Treat them as leads to revalidate, not as guaranteed current state.

### C. Not yet verified / required next checks

1. **Live deploy of `d10d37c`:** inspect Render deploy history and confirm the active service is built from the full SHA `d10d37c8ac3a6bef62f740ec06b6e5f67c07776a`.
2. **Live casual-chat regression:** send a casual Arabic input such as `الوووه`; confirm the response is not the local abstention template and inspect a safe provider/routing diagnostic.
3. **Live factual escalation:** ask a question absent from local knowledge; confirm cloud provider use and ensure the response does not falsely claim external research.
4. **External research connectors:** the previous session reported 21 free/no-key connectors in `backend/services/external_research.py`. They were said to activate on explicit research keywords, complexity `>= 0.78`, or `retrieval_mode=comprehensive`. Inspect the current code and run at least one connector-backed query; ordinary Gemini chat is not proof that web research works.
5. **Research UX:** check whether the UI exposes retrieval mode, research status, connector progress, and source citations clearly. Do not imply sources were searched unless connector execution actually occurred.
6. **Google OAuth end-to-end:** use a real browser/account to test login, callback, account linking, persistent cookie, and guest-history migration. Confirm exact callback URI in Google Cloud Console.
7. **Provider fallback order and failure handling:** simulate Gemini unavailable, OpenRouter unavailable/empty content, and Mistral HTTP 402; verify the chain falls through safely without leaking keys or returning empty output.
8. **Keep-alive workflow:** inspect GitHub Actions runs for `.github/workflows/keep-alive.yml`; a workflow file alone does not prove scheduled requests succeeded.
9. **Persistence:** confirm whether Render uses a persistent disk. If not, SQLite data may be lost on container replacement/restart; plan a free durable database/storage migration only after confirming actual requirements and available free tiers.
10. **Current full test suite:** rerun tests on the deployed commit and record exact command, commit SHA, pass/fail/skip counts. Do not combine test counts from different runs into one total.

## 6. External research versus cloud chat — key distinction

A cloud LLM response and external web research are different capabilities:

- **Cloud inference:** sends the prompt to Gemini/OpenRouter/Mistral and receives a generated answer. This does not automatically search the public web.
- **External research:** the application must select and execute search/reader connectors, collect evidence, validate sources, and pass that evidence into synthesis.
- **Local RAG:** retrieves documents/knowledge already stored in Yemen AI. It cannot discover new public information by itself.

The user's reported symptom was that answers appeared local-only. The latest commit addresses one escalation path for local abstentions. It does not, by itself, establish automatic web search or agent execution. The next agent must test these separately.

## 7. Cost and safety constraints

- Keep the solution on free/no-cost paths where possible. Do not activate a paid Mistral plan or any paid service without explicit owner approval.
- Do not add credit-card-dependent services as a default.
- Do not run repeated deployments or expensive tests unnecessarily; inspect the current deploy first.
- Never log or expose API keys, OAuth secrets, bootstrap passwords, JWT secrets, cookies, or authorization headers.
- Do not claim external sources, agent activity, successful OAuth, persistent storage, or production readiness without direct evidence.
- Preserve the existing architecture and inspect the code before adding another provider, connector, or dependency.

## 8. Recommended continuation sequence

1. Read this handoff and the current `README.md`.
2. Inspect `backend/services/conversation_orchestrator.py`, `backend/services/response_routing.py`, `backend/services/external_research.py`, `backend/ai/provider.py`, and `backend/ai/factory.py`.
3. Confirm deployed commit SHA in Render before making further changes.
4. Reproduce the casual-chat abstention case and a factual question not in local knowledge.
5. Trace whether the latter invokes Gemini only or also invokes external connectors; record provider, route, connector outcomes, and source URLs using redacted diagnostics.
6. Run the smallest relevant tests first, then the full suite only if needed.
7. Make a focused fix on a feature branch; add regression tests; verify; then merge/deploy according to the repository's existing process.
8. Update this handoff with exact new commit IDs and evidence. Keep historical claims labelled as historical.

## 9. First files to inspect

- `backend/services/conversation_orchestrator.py`
- `backend/services/response_routing.py`
- `backend/services/external_research.py`
- `backend/ai/provider.py`
- `backend/ai/factory.py`
- `app/api/routes.py`
- `app/data/database.py`
- `app/services/auth_service.py`
- `render.yaml`
- `.github/workflows/keep-alive.yml`
- Relevant tests: `tests/test_provider_circuit_breaker.py`, `tests/test_local_first_routing.py`, `tests/test_public_free_chat.py`, `tests/test_research_director.py`, `tests/test_v72_models.py`, `tests/test_app.py`, `tests/test_access_gate.py`, `tests/test_ui_contract.py`

---

**Handoff status:** documentation prepared from the supplied execution log plus GitHub-verified commit metadata. Live Render state, OAuth browser flow, external connector execution, and post-`d10d37c` production behavior remain explicitly unverified.
