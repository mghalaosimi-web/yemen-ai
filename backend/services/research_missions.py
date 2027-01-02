from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from backend.services.source_registry import compute_source_trust_score


def run_research_mission(
    *,
    topic: str,
    sources: List[Dict[str, Any]],
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Execute a structured research mission: score sources dynamically, detect contradictions, and report uncertainties."""
    ref_now = now or datetime.now(timezone.utc)
    evaluated: List[Dict[str, Any]] = []
    contradictions: List[Dict[str, Any]] = []
    uncertainties: List[str] = []

    stances: Dict[str, set] = {}
    for src in sources:
        trust = compute_source_trust_score(src, now=ref_now)
        item = {
            "title": str(src.get("title") or src.get("url") or "Untitled"),
            "publisher": str(src.get("publisher") or src.get("source") or "unknown"),
            "url": str(src.get("url") or ""),
            "trust_score": trust["trust_score"],
            "content_inspected": bool(src.get("content_inspected", False)),
            "claim_topic": str(src.get("claim_topic") or topic),
            "stance": str(src.get("stance") or "neutral"),
            "excerpt": str(src.get("excerpt") or "")[:300],
        }
        evaluated.append(item)
        if item["stance"] in {"supports", "refutes"}:
            stances.setdefault(item["claim_topic"], set()).add(item["stance"])
        if not item["content_inspected"]:
            uncertainties.append(f"المصدر '{item['title']}' لم يُفحص محتواه الكامل بعد (snippet فقط).")

    for c_topic, st_set in stances.items():
        if "supports" in st_set and "refutes" in st_set:
            contradictions.append({"claim_topic": c_topic, "stances": sorted(st_set)})

    evaluated.sort(key=lambda x: x["trust_score"], reverse=True)
    return {
        "topic": topic,
        "status": "completed" if evaluated else "insufficient_evidence",
        "source_count": len(evaluated),
        "sources": evaluated,
        "contradictions": contradictions,
        "uncertainties": uncertainties,
        "generated_at": ref_now.isoformat(),
    }
