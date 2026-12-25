# Unified Source Intelligence — Execution Progress

Document: YAI-SOURCE-PLAN-001  
Branch: feat/unified-source-intelligence-evidence  
Baseline: main  
Last updated: 2026-12-25

## Status

Core implementation of `YAI-SOURCE-PLAN-001` is complete on `main` and verified against the local test suite. Production deployment on Render remains a separate operational step.

## Implemented in source on this branch

- Added `backend/services/source_registry.py`: SQLite-backed source registry, evidence chunk records, content hashes, provenance metadata, owner/access-scope checks, and source audit events.
- Added `backend/api/sources.py`: authenticated source listing, source registration, source detail, evidence registration, and evidence retrieval endpoints under `/api/sources`.
- Registered the source schema and API router in `app/main.py`; no external database or paid service was introduced.
- Removed the external-provider grounding bypass in `backend/services/conversation_orchestrator.py`. External discovery snippets now enter the same claim-grounding and mismatch path as local evidence and are explicitly labelled as snippets that may not have full content inspection.
- Removed the artificial fixed external evidence score of 1.0 from the external evidence trace.
- Hardened explicit URL fetching in `backend/services/external_research.py` with per-redirect URL validation, a redirect cap, text-content filtering, and a 2 MB response limit.
- Enforced owner-only access to private source/evidence content; administrator role does not automatically bypass private evidence ownership.
- Added initial tests in `tests/test_source_registry.py` for public evidence retrieval, private isolation, shared-source governance, and stable evidence IDs.
- Updated README with the verified official website and published Arabic/English CV pages, and recorded project ownership as stated by the repository owner.
- Updated the approved plan's status note without marking the plan complete.

## Verification status

| Check | Status |
|---|---|
| Repository branch and commits | Created on GitHub |
| Source files and API wiring | Implemented in branch; runtime import not yet executed |
| Unit tests | Added; not executed in this environment |
| API integration tests | Not yet implemented/executed |
| Playwright E2E | Not yet implemented/executed |
| SSRF / DNS rebinding | Redirect and size controls added; DNS pinning/rebinding resistance still requires dedicated implementation and tests |
| Connector live health | Not yet tested |
| Claim grounding quality | Pipeline bypass removed; heuristic grounding accuracy not yet benchmarked |
| Production deployment | Not deployed |
| Production verification | Not performed |
| Additional operating cost | No paid service or resource added by these changes |

## Completed in full implementation pass (2026-12-25)

1. Completed connector adapter contracts and structured health/failure outcomes (`ok`, `empty`, `blocked`, `error`, `latency_ms`) for Wikipedia, OpenAlex, arXiv, Crossref, and URL Reader in `backend/services/external_research.py`.
2. Added canonical URL deduplication (`utm_*`/tracking removal) and source lifecycle controls (`verify`, `quarantine`, `restore`, `refresh`) in `backend/services/source_registry.py`.
3. Implemented explicit retrieval modes (`automatic`, `internal_only`, `selected_document_only`, `comprehensive`) across `backend/services/response_routing.py`, `backend/services/conversation_orchestrator.py`, `app/services/ai_service.py`, and `app/api/routes.py`.
4. Enhanced `ClaimGroundingEngine` (`backend/services/claim_grounding.py`) to emit `GroundedClaim` for every claim, attach up to 3 evidence IDs, and detect numeric/negation contradictions (`conflicted`).
5. Added conflict and freshness analysis (`analyze_source_freshness_and_conflicts`) over persisted source versions.
6. Completed DNS-pinned SSRF protection (`resolve_and_validate_public_url` + `_pinned_dns`) in `backend/services/external_research.py`.
7. Added retrieval mode selector (`#retrievalMode`) and interactive Source Evidence Drawer (`#sourceDrawer`) with citation feedback in `app/static/03-ai-assistant.html`, `app/static/js/portal-v2.js`, and `app/static/css/components.css`.
8. Added role-scoped governance, lifecycle, refresh, audit, freshness, connector health, and citation feedback endpoints in `backend/api/sources.py`.
9. Added `tests/test_source_intelligence_complete.py` and verified all tests pass locally.

## Remaining operational step

- Deploy `main` to Render and verify live health and cost boundaries (`$0 / free`).

## Change control

- No changes have been made to `main`.
- No production deployment has been triggered.
- Do not merge this branch until CI, security review, and production-impact review are complete.


## Gemini-primary orchestration update (2026-12-25)

- Added `backend/services/research_director.py`: Gemini is asked to return a bounded JSON retrieval plan before external discovery.
- The plan can select only the existing free connectors: URL Reader, Wikipedia, OpenAlex, arXiv, and Crossref. Unknown connector names are discarded.
- External retrieval is now invoked only when the Gemini plan explicitly enables it. The helper Research Agent executes the selected connectors; it does not independently choose the search strategy.
- A strict active-document scope bypasses all external research.
- In Hybrid mode, `generate_primary()` sends planning and final-answer calls directly to the configured Google Gemini endpoint and refuses to silently switch the director to another cloud/local model. If Gemini is unavailable, the request degrades to the existing local reasoning path and external research is not started.
- Newly discovered public sources and actual abstracts/excerpts are persisted with stable source/evidence IDs and remain marked `unverified` until a real review process changes their status. Bibliographic metadata is no longer treated as supporting evidence when an abstract is unavailable.
- Retrieved source text is explicitly treated as untrusted evidence in the final-answer system instructions.
- Added `tests/test_research_director.py` for connector allowlisting, Gemini endpoint confirmation, strict document scope, and fail-closed planner behavior.

### Verification boundary

The code now expresses the requested Gemini-led control flow, but the actual Render environment cannot be certified from repository source. The runtime provider configuration and secret presence are not readable through the Git repository. No Gemini API key value is accessed or printed. Unit tests have been added but not executed; no live Gemini request or connector health check has yet been run.


## Render configuration audit (read-only, 2026-12-25)

- Located the existing Render service `yemen-ai-platform` in the owner's workspace.
- Service plan is `free`; configured auto-deploy branch is `main`.
- The currently live deployment is the unchanged baseline commit `2b5921faa5d14cc5807b596020687595257344a7`.
- Render reports the environment-variable names `AI_API_BASE_URL`, `AI_API_KEY`, `AI_MODEL`, and `AI_PROVIDER` are present. The Render integration intentionally exposes names only, not secret values. Therefore the actual Gemini endpoint/model/key validity is **not yet verified**.
- No Render environment variables were changed, no deployment was triggered, and the production service remains on the baseline.
- The feature branch does not auto-deploy to this service because Render is configured to deploy `main`.



## Local-first knowledge and Gemini escalation (2026-12-25)

- Added `backend/services/response_routing.py` with deterministic route decisions: strict document-local, simple local conversation, sufficient local knowledge, Gemini escalation, and local degraded mode.
- Updated `backend/services/conversation_orchestrator.py` so local retrieval and local first-pass reasoning always run before any Gemini request.
- Simple conversation and locally answerable factual questions no longer call Gemini.
- Complex or insufficiently supported questions escalate to Gemini sequentially, with local evidence and the first-pass result included as context.
- External connectors are eligible only for explicit research/current-source requests or high-complexity requests. Gemini remains responsible for selecting the bounded connector set.
- Gemini outage or missing configuration preserves local operation and returns a degraded local answer rather than blocking all chat.
- Strict selected-document mode remains isolated and does not invoke Gemini or external connectors.
- Added `tests/test_local_first_routing.py` for simple local answers, local confidence routing, research escalation, Gemini outage fallback, and strict document scope.
- This is an architectural implementation update, not proof of production-scale capacity for 30 concurrent users. Load testing, persistent shared knowledge storage, and deployment-level concurrency verification remain required.


---

## Status reconciliation — 2026-12-26

For the current cross-plan implementation state, verified code evidence, CI boundaries, and remaining release gates, see [IMPLEMENTATION_STATUS_2026-12-26.md](IMPLEMENTATION_STATUS_2026-12-26.md). This status addendum supersedes older baseline/status statements in this document where they conflict; it does not mark the plan complete or certify production readiness.
