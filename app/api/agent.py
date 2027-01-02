from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.routes import get_claims
from app.data.database import connect
from backend.services.agent_engine import HumanApprovalGate
from backend.services.working_memory import list_user_task_checkpoints, resume_task_from_checkpoint

agent_router = APIRouter(prefix="/api/agent", tags=["agent"])


class ApprovalDecisionRequest(BaseModel):
    approved: bool


@agent_router.get("/checkpoints")
def api_list_checkpoints(project_id: str | None = None, claims=Depends(get_claims)):
    user_id = str(claims.get("sub") or claims.get("user_id") or "")
    items = list_user_task_checkpoints(user_id=user_id, project_id=project_id)
    return {"checkpoints": items}


@agent_router.post("/checkpoints/{task_id}/resume")
def api_resume_checkpoint(task_id: str, project_id: str = "", claims=Depends(get_claims)):
    user_id = str(claims.get("sub") or claims.get("user_id") or "")
    resumed = resume_task_from_checkpoint(task_id=task_id, user_id=user_id, project_id=project_id)
    if not resumed:
        raise HTTPException(status_code=404, detail="No resumable checkpoint found")
    return {"resumed": resumed}


@agent_router.get("/approvals")
def api_list_approvals(claims=Depends(get_claims)):
    user_id = str(claims.get("sub") or claims.get("user_id") or "")
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT approval_id, user_id, action_type, target, payload_summary, status, decided_by, decided_at, created_at
            FROM approval_requests
            WHERE user_id=?
            ORDER BY created_at DESC LIMIT 50
            """,
            (user_id,),
        ).fetchall()
    return {
        "approvals": [
            {
                "approval_id": r["approval_id"],
                "action_type": r["action_type"],
                "target": r["target"],
                "payload_summary": r["payload_summary"],
                "status": r["status"],
                "decided_by": r["decided_by"],
                "decided_at": r["decided_at"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]
    }


@agent_router.post("/approvals/{approval_id}/decide")
def api_decide_approval(approval_id: str, payload: ApprovalDecisionRequest, claims=Depends(get_claims)):
    user_id = str(claims.get("sub") or claims.get("user_id") or "")
    decided_by = str(claims.get("email") or user_id)
    res = HumanApprovalGate.decide(
        approval_id=approval_id,
        user_id=user_id,
        approved=payload.approved,
        decided_by=decided_by,
    )
    if not res:
        raise HTTPException(status_code=404, detail="Approval request not found")
    return {"decision": res}
