from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from backend.services.agent_engine import AutonomousMissionLoop

BUILTIN_SOPS: List[Dict[str, Any]] = [
    {
        "sop_id": "sop_incident_triage",
        "name_ar": "إجراء الاستجابة للحوادث الأمنية (SOC SOP)",
        "category": "security",
        "description_ar": "فرز التنبيهات، فحص مؤشرات الاختراق، التحقق من الأدلة، ثم طلب موافقة بشرية قبل أي إجراء عزل.",
        "steps": [
            {"role": "Researcher", "action_type": "read", "target": "soc_logs"},
            {"role": "Planner/Chief", "action_type": "plan", "target": "containment_plan"},
            {"role": "Executor", "action_type": "write", "target": "incident_report"},
            {"role": "Reviewer", "action_type": "verify", "target": "evidence_integrity"},
        ],
    },
    {
        "sop_id": "sop_repo_release",
        "name_ar": "إجراء فحص ونشر المستودع (Release SOP)",
        "category": "engineering",
        "description_ar": "مراجعة الكود، الفحص الأمني، التحقق من الاختبارات، وطلب موافقة قبل النشر.",
        "steps": [
            {"role": "Researcher", "action_type": "read", "target": "repo_tree"},
            {"role": "Reviewer", "action_type": "verify", "target": "security_and_tests"},
            {"role": "Executor", "action_type": "deploy", "target": "production_release"},
        ],
    },
    {
        "sop_id": "sop_backup_verify",
        "name_ar": "إجراء النسخ الاحتياطي والتحقق (Backup SOP)",
        "category": "operations",
        "description_ar": "فحص سلامة قاعدة البيانات وأخذ لقطة احتياطية موثقة بالـ SHA-256.",
        "steps": [
            {"role": "Researcher", "action_type": "read", "target": "storage_health"},
            {"role": "Reviewer", "action_type": "verify", "target": "checksum_sha256"},
        ],
    },
    {
        "sop_id": "sop_memory_audit",
        "name_ar": "إجراء تدقيق وتوحيد الذاكرة (Memory SOP)",
        "category": "intelligence",
        "description_ar": "تنظيف التكرار، كشف التناقضات، وتوحيد سياق المشاريع.",
        "steps": [
            {"role": "Researcher", "action_type": "read", "target": "user_memories"},
            {"role": "Planner/Chief", "action_type": "plan", "target": "dedup_and_conflicts"},
            {"role": "Reviewer", "action_type": "verify", "target": "isolation_check"},
        ],
    },
]


def list_sops() -> List[Dict[str, Any]]:
    return [
        {
            "sop_id": s["sop_id"],
            "name_ar": s["name_ar"],
            "category": s["category"],
            "description_ar": s["description_ar"],
            "step_count": len(s["steps"]),
            "steps": s["steps"],
        }
        for s in BUILTIN_SOPS
    ]


def run_sop(
    *,
    sop_id: str,
    user_id: str,
    project_id: str = "",
    approval_id: Optional[str] = None,
    task_id: Optional[str] = None,
) -> Dict[str, Any]:
    sop = next((s for s in BUILTIN_SOPS if s["sop_id"] == sop_id), None)
    if not sop:
        raise ValueError(f"Unknown SOP: {sop_id}")
    tid = task_id or f"{sop_id}_{uuid.uuid4().hex[:8]}"
    res = AutonomousMissionLoop().run_mission(
        task_id=tid,
        user_id=user_id,
        goal=sop["name_ar"],
        steps=sop["steps"],
        project_id=project_id,
        approval_id=approval_id,
    )
    return {"sop_id": sop_id, "name_ar": sop["name_ar"], **res}
