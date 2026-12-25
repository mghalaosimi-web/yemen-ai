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


VALID_RETRIEVAL_MODES = {"automatic", "internal_only", "selected_document_only", "comprehensive"}


def classify_response_route(
    understanding: Any,
    local_confidence: float,
    message: str,
    *,
    document_id: str | None = None,
    provider_available: bool = True,
    retrieval_mode: str = "automatic",
) -> dict[str, Any]:
    """Return a bounded route decision; local retrieval has already run."""
    mode_norm = str(retrieval_mode or "automatic").strip().lower()
    if mode_norm not in VALID_RETRIEVAL_MODES:
        mode_norm = "automatic"

    if document_id or mode_norm == "selected_document_only":
        return {
            "mode": "document_local",
            "use_gemini": False,
            "use_external": False,
            "reason": "strict_document_scope",
            "retrieval_mode": "selected_document_only",
        }

    if not understanding.requires_retrieval:
        return {
            "mode": "local_simple",
            "use_gemini": False,
            "use_external": False,
            "reason": "simple_conversation",
            "retrieval_mode": mode_norm,
        }

    text = (message or "").lower()
    explicit_research = any(term in text for term in RESEARCH_TERMS)
    complexity = float(getattr(understanding, "complexity_score", 0.5) or 0.0)
    task_type = str(getattr(understanding, "task_type", "") or "")
    deep_request = (
        complexity >= 0.62
        or task_type in {"COMPARISON", "PROJECT_QUESTION", "VERIFICATION"}
        or explicit_research
    )

    if mode_norm == "internal_only":
        if float(local_confidence or 0.0) >= 0.55 or not provider_available:
            return {
                "mode": "local_knowledge" if float(local_confidence or 0.0) >= 0.55 else "local_degraded",
                "use_gemini": False,
                "use_external": False,
                "reason": "internal_only_policy",
                "retrieval_mode": "internal_only",
            }
        return {
            "mode": "gemini_escalation",
            "use_gemini": True,
            "use_external": False,
            "reason": "internal_only_synthesis",
            "retrieval_mode": "internal_only",
        }

    if mode_norm == "comprehensive":
        if not provider_available:
            return {
                "mode": "local_degraded",
                "use_gemini": False,
                "use_external": False,
                "reason": "gemini_unavailable",
                "retrieval_mode": "comprehensive",
            }
        return {
            "mode": "gemini_escalation",
            "use_gemini": True,
            "use_external": True,
            "reason": "comprehensive_research_mode",
            "retrieval_mode": "comprehensive",
        }

    if float(local_confidence or 0.0) >= 0.78 and not deep_request:
        return {
            "mode": "local_knowledge",
            "use_gemini": False,
            "use_external": False,
            "reason": "local_evidence_sufficient",
            "retrieval_mode": "automatic",
        }

    if not provider_available:
        return {
            "mode": "local_degraded",
            "use_gemini": False,
            "use_external": False,
            "reason": "gemini_unavailable",
            "retrieval_mode": "automatic",
        }

    # External discovery is not the default. It is reserved for explicit research
    # intent or unusually complex requests, and Gemini still chooses the connectors.
    use_external = explicit_research or complexity >= 0.78
    return {
        "mode": "gemini_escalation",
        "use_gemini": True,
        "use_external": use_external,
        "reason": "local_knowledge_insufficient" if not deep_request else "deep_or_research_request",
        "retrieval_mode": "automatic",
    }
