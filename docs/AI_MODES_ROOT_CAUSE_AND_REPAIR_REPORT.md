# Yemen AI — AI Modes Root Cause & Repair Report

Date: 2026-12-27
Repository: mghalaosimi-web/yemen-ai
Branch: fix/ai-modes-root-cause-2026-12-27
Pull request: #65 (Draft)

## Implemented mode decision

Mistral and the Balanced chat mode are removed from the supported product path.

- Flash: OpenRouter Free only.
- Deep: Gemini only.
- Agent: OpenRouter Free and Gemini run concurrently; successful assessments are consolidated. Gemini is preferred for synthesis, and OpenRouter synthesizes if Gemini fails.

No paid provider, paid fallback, or additional service is introduced.

## Code changes

- Removed Mistral provider construction and environment-variable handling from the mode factory and legacy hybrid-provider selection.
- Removed the Balanced mode mapping.
- Reduced Agent from three providers to two and updated its status, concurrency, partial-failure handling, and synthesis behavior.
- Restricted both chat API schemas to fast, deep, and agent; changed the API default to fast.
- Removed Balanced from the chat selector and changed the Agent description to refer to two models.
- Updated browser defaults and migrate stale saved Balanced selections to Flash.
- Removed Mistral variables from .env.example.
- Replaced mode tests with coverage for the three-mode contract and two-provider Agent behavior.

## Verification boundary

This revision does not prove that either provider key is valid or that a live provider call succeeds. Mocked HTTP tests prove routing and request shape only. Real OpenRouter Free and Gemini connections, plus end-to-end chat scenarios, must be verified safely before merge or deployment.

No production deployment, secret read, environment-variable mutation, or paid API request is part of this change.

## Review requirements

- Confirm CI completes successfully on this exact branch head.
- Confirm /api/ai/modes exposes exactly fast, deep, and agent.
- Confirm both chat APIs reject balanced with validation error and default to fast.
- Confirm the UI contains only the three supported modes and stale browser preferences migrate safely.
- Perform live provider checks only where no paid usage can be triggered.
- Keep PR #65 Draft until all required evidence is available.
