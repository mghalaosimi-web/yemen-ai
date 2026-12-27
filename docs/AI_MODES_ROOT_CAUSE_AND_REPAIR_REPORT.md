# Yemen AI — AI Modes Root Cause & Repair Report

Date: 2026-12-27  
Repository: `mghalaosimi-web/yemen-ai`  
Base commit: `0d516209115b4cb588653b675b933a5fc590a8ae`  
Repair branch: `fix/ai-modes-root-cause-2026-12-27`  
Pull request: #65 (draft)

## 1. Executive summary

The repository was inspected directly. The frontend sends `fast`, `balanced`, `deep`, and `agent`; the FastAPI schema accepts the same values; the intelligence service forwards the selected value to the provider factory. A mode-name mismatch was not found.

Two defects were confirmed and repaired on the branch:
1. The conversation orchestrator applied a research/evidence-only prompt to every mode and every message, including greetings and conceptual questions. It told the model to disclose empty or unavailable sources even when research was not needed.
2. Agent required all three providers to be configured and successful, aborted result collection on the first exception, and hard-coded Gemini as the only synthesizer.

The repair separates ordinary conversation from source-backed research and allows Agent to synthesize successful assigned-model assessments while retaining failure metadata.

**Production completion is not claimed.** Runtime credentials were not inspected, no live provider call was made, and no production deployment was triggered. GitHub Actions run #477 for PR #65 was in progress when this report was prepared.

## 2. Symptoms investigated

- Flash treated a greeting as a source/research task.
- Balanced returned a generic unavailable error.
- Deep answered but exposed irrelevant source/research caveats.
- Agent returned unavailable.

## 3. Confirmed root causes and evidence

### 3.1 Ordinary turns were framed as research

In `backend/services/conversation_orchestrator.py`, the shared system prompt instructed every mode to rely only on supplied external research and model assessments, avoid general/internal knowledge, disclose empty/unavailable/irrelevant/conflicting sources, and state evidence gaps. That prompt was used regardless of whether research was requested or used. This explains why ordinary greetings and conceptual questions could be answered with irrelevant source limitations.

The external research planner itself is Deep-only and marker-gated; the confirmed defect was the common answer prompt, not proof of a blanket external-search call for every mode.

### 3.2 Agent had all-or-nothing execution

In `backend/ai/provider.py`, the original Agent:
- marked itself configured only when all three models were configured;
- rejected the request if any model was unavailable;
- submitted parallel calls but aborted on the first exception;
- always used Gemini for synthesis.

A single missing key or provider failure could therefore disable Agent despite successful peer results.

### 3.3 Mode contract

Inspection of `app/static/js/portal-v2.js`, `app/api/routes.py`, `backend/services/intelligence_service.py`, and `backend/ai/factory.py` confirmed consistent mode identifiers and this mapping:
- Flash → OpenRouter Free;
- Balanced → Mistral;
- Deep → Gemini;
- Agent → the three assigned providers.

### 3.4 Provider configuration uncertainty

`.env.example` says the Mistral Free tier does not include API access and describes Balanced as deliberately disabled, while `backend/ai/factory.py` constructs the strict Mistral provider with `enabled=True`. This is a documentation/configuration contradiction, not proof that the production key is missing or invalid. Render's production service was inspected without reading values: the environment contains the variable names `OPENROUTER_API_KEY`, `MISTRAL_API_KEY`, and `GEMINI_API_KEY`. Key presence does not prove that values are non-empty, valid, entitled, or within quota. No secret value was read or recorded.

## 4. Mode status

| Mode | Before | After code repair | Live provider check |
|---|---|---|---|
| Flash | Common prompt could frame a greeting as evidence research | Ordinary turns use direct conversational instructions; provider mapping unchanged | Not performed |
| Balanced | User-observed unavailable response; precise runtime cause unproven | Prompt repaired; Mistral mapping unchanged | Not performed |
| Deep | Irrelevant empty-source caveats could be exposed | Research instructions only when requested Deep research returns usable sources | Not performed |
| Agent | One unavailable/failing model aborted the request | Successful assessments retained and synthesized; failures tracked | Not performed |

## 5. Files changed

1. `backend/services/conversation_orchestrator.py`
   - Uses ordinary conversational instructions for non-research turns.
   - Uses research/citation constraints only when Deep research was requested, and discloses missing results only for those research requests.
   - Logs only mode and exception type on provider failures; no prompt, response, or credential values.
2. `backend/ai/provider.py`
   - Runs all configured assigned models concurrently.
   - Collects each result independently.
   - Synthesizes with Gemini when its assessment succeeded; otherwise uses the first successful assigned provider.
   - Records safe `last_run_details` with successful model labels, failed model labels/error types, and synthesizer label.
   - Fails clearly when all assessments fail or synthesis fails.
3. `tests/test_ai_modes.py`
   - Replaces all-or-nothing Agent failure coverage with partial-success coverage.
   - Adds total-provider-failure coverage.

No provider allocation, paid provider, paid fallback, API secret, or production resource was changed.

## 6. Repairs implemented

- Removed unconditional empty-source disclaimers from ordinary conversation.
- Preserved research/citation constraints for Deep research requests and added a concise no-results limitation for those requests only.
- Prevented ordinary turns from being instructed to discuss search/retrieval internals.
- Kept strict no-fallback behavior for single-provider modes.
- Implemented Agent partial-result handling without adding a provider outside the approved three.
- Added safe internal exception-type diagnostics.

## 7. Test results

Added/updated coverage:
- Agent partial success when one provider fails.
- Agent explicit failure when all three providers fail.
- Existing parallel-submission test remains.
- Existing provider-routing and safe-mode-status tests remain.

**Execution status:** GitHub Actions run #477 was `in_progress` at report preparation. Run #477 was still in progress at the last status check; runs #473–#476 were cancelled when newer commits superseded their heads. Final pass/fail and actual test counts are not yet known and must not be inferred.

Required live conversation scenarios not executed:
- Greeting in all four modes.
- Frontend vs Backend explanation in all four modes.
- Relational database explanation in all four modes.
- Current AI developments with external research.
- Live provider outage simulation through the deployed API.

## 8. Provider verification

| Provider | Assigned modes | Runtime key presence | Live API call |
|---|---|---|---|
| OpenRouter Free | Flash / Agent | Not inspected | Not performed |
| Mistral | Balanced / Agent | Not inspected | Not performed |
| Gemini | Deep / Agent | Not inspected | Not performed |

No key values were requested, exposed, or included.

## 9. Agent verification

Code after repair submits every configured assigned provider before awaiting results, handles each future independently, retains successful assessments, and synthesizes with a successful assigned provider. It reports complete/partial/failed internally. All-assessment failure and synthesis failure raise explicit errors.

Unit-test execution and live three-provider execution remain pending; no runtime success is claimed.

## 10. Production and deployment

- No production deployment was triggered.
- No repeated deployment attempts were made.
- No production environment variables were modified.
- Health or modes endpoint responses were not treated as proof of successful chat.
- Live HTTP chat tests remain pending because the production base URL and runtime credentials were not established from available repository evidence.

## 11. Remaining issues

1. Balanced's exact reported failure cause requires a real Mistral request in the target runtime; Render confirms the key variable name exists but cannot confirm its value.
2. OpenRouter/Mistral/Gemini secret values, model access, quota, and provider endpoint reachability remain unverified; only the presence of the three environment variable names was confirmed.
3. CI run #477 was in progress at the last status check; append its final outcome and actual test count when complete.
4. PR #65 is draft and has not been merged or deployed.
5. Resolve the Mistral free-tier documentation/configuration contradiction based on actual API entitlement without changing provider allocation or adding cost.

## 12. Final recommendation

The two confirmed orchestration defects have been repaired in an isolated branch and submitted as draft PR #65. Keep the change isolated until CI passes. Then run real provider requests and the required chat scenarios before merging or deploying. Do not declare production health until live checks succeed.
