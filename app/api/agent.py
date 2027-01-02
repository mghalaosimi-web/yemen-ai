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


class MissionRunRequest(BaseModel):
    task_id: str
    goal: str
    steps: list[dict]
    project_id: str = ""
    approval_id: str | None = None


class ResearchMissionRequest(BaseModel):
    topic: str
    sources: list[dict] = []


class SkillDraftRequest(BaseModel):
    name: str
    description: str = ""
    steps: list[dict]
    test_assertions: list[dict] = []


class BackupRestoreRequest(BaseModel):
    snapshot: dict


@agent_router.post("/missions/run")
def api_run_mission(payload: MissionRunRequest, claims=Depends(get_claims)):
    from backend.services.agent_engine import AutonomousMissionLoop

    user_id = str(claims.get("sub") or claims.get("user_id") or "")
    res = AutonomousMissionLoop().run_mission(
        task_id=payload.task_id,
        user_id=user_id,
        goal=payload.goal,
        steps=payload.steps,
        project_id=payload.project_id,
        approval_id=payload.approval_id,
    )
    return {"mission": res}


@agent_router.post("/memory/consolidate")
def api_consolidate_memory(claims=Depends(get_claims)):
    from backend.services.memory_consolidation import consolidate_memories

    user_id = str(claims.get("sub") or claims.get("user_id") or "")
    return {"consolidation": consolidate_memories(user_id=user_id)}


@agent_router.post("/research/mission")
def api_research_mission(payload: ResearchMissionRequest, claims=Depends(get_claims)):
    from backend.services.research_missions import run_research_mission

    return {"report": run_research_mission(topic=payload.topic, sources=payload.sources)}


@agent_router.get("/skills")
def api_list_skills(claims=Depends(get_claims)):
    from backend.services.skill_forge import list_skills

    user_id = str(claims.get("sub") or claims.get("user_id") or "")
    return {"skills": list_skills(user_id=user_id)}


@agent_router.post("/skills")
def api_create_skill(payload: SkillDraftRequest, claims=Depends(get_claims)):
    from backend.services.skill_forge import create_skill_draft

    user_id = str(claims.get("sub") or claims.get("user_id") or "")
    return {
        "skill": create_skill_draft(
            user_id=user_id,
            name=payload.name,
            description=payload.description,
            steps=payload.steps,
            test_assertions=payload.test_assertions,
        )
    }


@agent_router.post("/skills/{skill_id}/verify")
def api_verify_skill(skill_id: str, claims=Depends(get_claims)):
    from backend.services.skill_forge import verify_and_activate_skill

    user_id = str(claims.get("sub") or claims.get("user_id") or "")
    res = verify_and_activate_skill(skill_id=skill_id, user_id=user_id)
    if not res:
        raise HTTPException(status_code=404, detail="Skill not found")
    return {"result": res}


@agent_router.post("/skills/{skill_id}/rollback")
def api_rollback_skill(skill_id: str, claims=Depends(get_claims)):
    from backend.services.skill_forge import rollback_skill

    user_id = str(claims.get("sub") or claims.get("user_id") or "")
    res = rollback_skill(skill_id=skill_id, user_id=user_id)
    if not res:
        raise HTTPException(status_code=404, detail="No previous version to rollback")
    return {"result": res}


@agent_router.get("/storage/health")
def api_storage_health(claims=Depends(get_claims)):
    if claims.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    from backend.services.backup_service import get_storage_health

    return get_storage_health()


@agent_router.get("/storage/backup")
def api_storage_backup_export(claims=Depends(get_claims)):
    if claims.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    from backend.services.backup_service import export_state_backup

    return export_state_backup()


@agent_router.post("/storage/restore")
def api_storage_backup_restore(payload: BackupRestoreRequest, claims=Depends(get_claims)):
    if claims.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    from backend.services.backup_service import restore_state_backup

    try:
        return restore_state_backup(payload.snapshot)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class SopRunRequest(BaseModel):
    project_id: str = ""
    approval_id: str | None = None
    task_id: str | None = None


@agent_router.get("/sops")
def api_list_sops(claims=Depends(get_claims)):
    from backend.services.sop_engine import list_sops

    return {"sops": list_sops()}


@agent_router.post("/sops/{sop_id}/run")
def api_run_sop(sop_id: str, payload: SopRunRequest, claims=Depends(get_claims)):
    from backend.services.sop_engine import run_sop

    user_id = str(claims.get("sub") or claims.get("user_id") or "")
    try:
        return {
            "sop_run": run_sop(
                sop_id=sop_id,
                user_id=user_id,
                project_id=payload.project_id,
                approval_id=payload.approval_id,
                task_id=payload.task_id,
            )
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


