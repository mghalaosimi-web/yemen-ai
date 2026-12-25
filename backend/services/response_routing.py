"""Deterministic local-first routing policy for Yemen AI.

This module contains no provider calls. It selects a sequential route from local
knowledge to Gemini and, only for research-heavy requests, external connectors.
"""
from __future__ import annotations

from typing import Any


RESEARCH_TERMS = (
    "بحث", "ابحث", "دراسة", "دراسات", "مصادر", "مراجع", "استشهاد",
    "حديث", "حاليا", "الآن", "اخر", "آخر", "2026", "2025",
    "latest", "current", "research", "studies", "sources",
    "citations", "references", "compare recent",
)


def classify_response_route(
    understanding: Any,
    local_confidence: float,
    message: str,
    *,
    document_id: str | None = None,
    provider_available: bool = True,
) -> dict[str, Any]:
    """Return a bounded route decision; local retrieval has already run."""
    if document_id:
        return {"mode": "document_local", "use_gemini": False, "use_external": False, "reason": "strict_document_scope"}

    if not understanding.requires_retrieval:
        return {"mode": "local_simple", "use_gemini": False, "use_external": False, "reason": "simple_conversation"}

    text = (message or "").lower()
    explicit_research = any(term in text for term in RESEARCH_TERMS)
    complexity = float(getattr(understanding, "complexity_score", 0.5) or 0.0)
    task_type = str(getattr(understanding, "task_type", "") or "")
    deep_request = (
        complexity >= 0.62
        or task_type in {"COMPARISON", "PROJECT_QUESTION", "VERIFICATION"}
        or explicit_research
    )
    if float(local_confidence or 0.0) >= 0.78 and not deep_request:
        return {"mode": "local_knowledge", "use_gemini": False, "use_external": False, "reason": "local_evidence_sufficient"}

    if not provider_available:
        return {"mode": "local_degraded", "use_gemini": False, "use_external": False, "reason": "gemini_unavailable"}

    # External discovery is not the default. It is reserved for explicit research
    # intent or unusually complex requests, and Gemini still chooses the connectors.
    use_external = explicit_research or complexity >= 0.78
    return {
        "mode": "gemini_escalation",
        "use_gemini": True,
        "use_external": use_external,
        "reason": "local_knowledge_insufficient" if not deep_request else "deep_or_research_request",
    }
