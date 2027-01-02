from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.data.database import connect
from backend.services.working_memory import resume_task_from_checkpoint, save_checkpoint

AGENT_ROLES = ("Planner/Chief", "Executor", "Researcher", "Reviewer")
SENSITIVE_ACTIONS = frozenset({"write", "edit", "delete", "push", "deploy", "external_mutation"})


class HumanApprovalGate:
    """Unified Human Approval Gate for sensitive write/edit/delete operations."""

    @staticmethod
    def requires_approval(action_type: str) -> bool:
        return (action_type or "").lower().strip() in SENSITIVE_ACTIONS

    @staticmethod
    def request_approval(
        *,
        user_id: str,
        action_type: str,
        target: str,
        payload_summary: str = "",
    ) -> Dict[str, Any]:
        approval_id = str(uuid.uuid4())
        with connect() as conn:
            conn.execute(
                """
                INSERT INTO approval_requests
                (approval_id, user_id, action_type, target, payload_summary, status)
                VALUES (?, ?, ?, ?, ?, 'pending')
                """,
                (approval_id, str(user_id), action_type.lower().strip(), target, payload_summary),
            )
            conn.commit()
        return {
            "approval_id": approval_id,
            "user_id": str(user_id),
            "action_type": action_type.lower().strip(),
            "target": target,
            "status": "pending",
        }

    @staticmethod
    def decide(
        *,
        approval_id: str,
        user_id: str,
        approved: bool,
        decided_by: str,
    ) -> Optional[Dict[str, Any]]:
        new_status = "approved" if approved else "rejected"
        now_iso = datetime.now(timezone.utc).isoformat()
        with connect() as conn:
            cur = conn.execute(
                """
                UPDATE approval_requests
                SET status=?, decided_by=?, decided_at=?
                WHERE approval_id=? AND user_id=?
                """,
                (new_status, decided_by, now_iso, approval_id, str(user_id)),
            )
            conn.commit()
            if cur.rowcount == 0:
                return None
        return {
            "approval_id": approval_id,
            "status": new_status,
            "decided_by": decided_by,
            "decided_at": now_iso,
        }

    @staticmethod
    def is_approved(*, approval_id: str, user_id: str) -> bool:
        with connect() as conn:
            row = conn.execute(
                "SELECT status FROM approval_requests WHERE approval_id=? AND user_id=?",
                (approval_id, str(user_id)),
            ).fetchone()
        return bool(row and row["status"] == "approved")


class UnifiedAgentEngine:
    """Unifies the 4 core roles (Planner/Chief, Executor, Researcher, Reviewer) with checkpoints & approval gate."""

    roles = AGENT_ROLES

    def run_step(
        self,
        *,
        task_id: str,
        user_id: str,
        project_id: str = "",
        role: str,
        action_type: str,
        target: str = "",
        approval_id: Optional[str] = None,
        state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if role not in AGENT_ROLES:
            raise ValueError(f"Unsupported agent role: {role}")

        if HumanApprovalGate.requires_approval(action_type):
            if not approval_id or not HumanApprovalGate.is_approved(approval_id=approval_id, user_id=user_id):
                req = HumanApprovalGate.request_approval(
                    user_id=user_id,
                    action_type=action_type,
                    target=target,
                    payload_summary=f"role={role}, task_id={task_id}",
                )
                return {
                    "status": "awaiting_approval",
                    "role": role,
                    "approval_request": req,
                }

        resumed = resume_task_from_checkpoint(task_id=task_id, user_id=user_id, project_id=project_id)
        step_index = resumed["next_step_index"] if resumed else 0
        cp = save_checkpoint(
            task_id=task_id,
            user_id=user_id,
            project_id=project_id,
            step_index=step_index,
            status="running",
            state={"role": role, "action_type": action_type, "target": target, **(state or {})},
        )
        return {
            "status": "executed",
            "role": role,
            "step_index": step_index,
            "checkpoint": cp,
        }


class VerificationAgent:
    """Verifies each mission step output before allowing progression."""

    @staticmethod
    def verify(step: Dict[str, Any], result: Dict[str, Any]) -> Dict[str, Any]:
        if result.get("status") != "executed":
            return {"verified": False, "reason": f"status={result.get('status')}"}
        expected_role = step.get("role")
        if expected_role and result.get("role") != expected_role:
            return {"verified": False, "reason": "role_mismatch"}
        return {"verified": True, "step_index": result.get("step_index")}


class AutonomousMissionLoop:
    """Executes multi-step goals with checkpoint resume, verification, bounded retries, and approval gates."""

    def __init__(self, max_retries: int = 2) -> None:
        self.engine = UnifiedAgentEngine()
        self.max_retries = max(0, int(max_retries))

    def run_mission(
        self,
        *,
        task_id: str,
        user_id: str,
        goal: str,
        steps: List[Dict[str, Any]],
        project_id: str = "",
        approval_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        resumed = resume_task_from_checkpoint(task_id=task_id, user_id=user_id, project_id=project_id)
        start_index = resumed["next_step_index"] if resumed else 0
        executed_steps: List[Dict[str, Any]] = []

        if start_index >= len(steps):
            return {
                "task_id": task_id,
                "goal": goal,
                "status": "completed",
                "resumed_from": start_index,
                "executed_steps": [],
            }

        for idx in range(start_index, len(steps)):
            step = steps[idx]
            role = str(step.get("role") or "Executor")
            action_type = str(step.get("action_type") or "analyze")
            target = str(step.get("target") or "")

            attempt = 0
            verified = False
            last_res: Dict[str, Any] = {}
            while attempt <= self.max_retries:
                last_res = self.engine.run_step(
                    task_id=task_id,
                    user_id=user_id,
                    project_id=project_id,
                    role=role,
                    action_type=action_type,
                    target=target,
                    approval_id=approval_id,
                    state={"goal": goal, "mission_step": idx, "attempt": attempt},
                )
                if last_res.get("status") == "awaiting_approval":
                    save_checkpoint(
                        task_id=task_id,
                        user_id=user_id,
                        project_id=project_id,
                        step_index=idx - 1 if idx > 0 else 0,
                        status="paused_for_approval",
                        state={"goal": goal, "paused_at_step": idx, "approval_id": last_res["approval_request"]["approval_id"]},
                    )
                    return {
                        "task_id": task_id,
                        "goal": goal,
                        "status": "awaiting_approval",
                        "paused_at_step": idx,
                        "executed_steps": executed_steps,
                        "approval_request": last_res["approval_request"],
                    }
                v = VerificationAgent.verify(step, last_res)
                if v.get("verified"):
                    verified = True
                    break
                attempt += 1

            if not verified:
                save_checkpoint(
                    task_id=task_id,
                    user_id=user_id,
                    project_id=project_id,
                    step_index=idx,
                    status="failed",
                    state={"goal": goal, "failed_at_step": idx},
                )
                return {
                    "task_id": task_id,
                    "goal": goal,
                    "status": "failed",
                    "failed_at_step": idx,
                    "executed_steps": executed_steps,
                }

            executed_steps.append({"step_index": idx, "role": role, "action_type": action_type, "verified": True})

        save_checkpoint(
            task_id=task_id,
            user_id=user_id,
            project_id=project_id,
            step_index=len(steps) - 1,
            status="completed",
            state={"goal": goal, "total_steps": len(steps), "completed": True},
        )
        return {
            "task_id": task_id,
            "goal": goal,
            "status": "completed",
            "total_steps": len(steps),
            "executed_steps": executed_steps,
        }

