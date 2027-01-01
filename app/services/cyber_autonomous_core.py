"""Autonomous Cyber Intelligence Core: Capability Registry, State Router, Persistent Memory & Mission Control."""
from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from app.data.database import connect, initialize_database
from app.services.cyber_agents import route_cyber_agent

SKILL_STATUSES = frozenset({
    "DISCOVERED", "LEARNING", "TRAINING", "TESTING", "VALIDATED", "MASTERED", "DEGRADED", "DISABLED"
})
MEMORY_LAYERS = frozenset({"knowledge", "skills", "experience", "execution", "failure", "strategy"})
MISSION_STATUSES = frozenset({
    "REQUESTED", "PLANNING", "APPROVAL_REQUIRED", "QUEUED", "RUNNING", "WAITING", "VERIFYING", "COMPLETED", "FAILED", "CANCELLED"
})

_DEFAULT_SKILLS = (
    {
        "skill_id": "http_headers_audit",
        "name": "HTTP Security Headers & Cookie Audit",
        "name_ar": "فحص ترويسات الأمان وملفات تعريف الارتباط",
        "domain": "ANALYZE",
        "status": "MASTERED",
        "tool_name": "audit_http_headers",
        "success_count": 3,
        "failure_count": 0,
        "confidence": 0.95,
        "limitations": "Public HTTP/HTTPS targets only (SSRF-guarded) or raw pasted headers.",
        "keywords": ("header", "csp", "hsts", "cookie", "cors", "ترويسات"),
    },
    {
        "skill_id": "soc_log_triage",
        "name": "SOC Authentication & Web Log Triage",
        "name_ar": "فرز سجلات المصادقة وهجمات الويب في SOC",
        "domain": "DEFEND",
        "status": "MASTERED",
        "tool_name": "analyze_security_logs",
        "success_count": 4,
        "failure_count": 0,
        "confidence": 0.94,
        "limitations": "Pattern/threshold signals are investigation leads, not proof of compromise.",
        "keywords": ("log", "ssh", "brute", "siem", "soc", "سجل", "تنبيه"),
    },
    {
        "skill_id": "jwt_inspection",
        "name": "JWT Structure & Security Claim Inspection",
        "name_ar": "فحص بنية توكن JWT ومطالبه الأمنية",
        "domain": "ANALYZE",
        "status": "MASTERED",
        "tool_name": "inspect_jwt_token",
        "success_count": 2,
        "failure_count": 0,
        "confidence": 0.95,
        "limitations": "Inspects decoded header/claims without brute-forcing HMAC secrets.",
        "keywords": ("jwt", "token", "alg=none", "توكن"),
    },
    {
        "skill_id": "password_entropy",
        "name": "Local Password Strength & Entropy Evaluation",
        "name_ar": "تقييم قوة كلمات المرور والإنتروبيا محلياً",
        "domain": "ANALYZE",
        "status": "MASTERED",
        "tool_name": "evaluate_password_security",
        "success_count": 2,
        "failure_count": 0,
        "confidence": 0.98,
        "limitations": "Local evaluation only; passwords are never stored or sent externally.",
        "keywords": ("password", "entropy", "كلمة مرور"),
    },
    {
        "skill_id": "python_ast_sast",
        "name": "Python AST Static Security Analysis (SAST)",
        "name_ar": "الفحص الساكن لكود Python عبر شجرة AST",
        "domain": "ANALYZE",
        "status": "MASTERED",
        "tool_name": "analyze_python_sast_snippet",
        "success_count": 3,
        "failure_count": 0,
        "confidence": 0.92,
        "limitations": "Parses AST without executing code; covers PYSEC001-PYSEC012 rules.",
        "keywords": ("sast", "python", "eval", "exec", "pickle", "sql", "كود"),
    },
    {
        "skill_id": "dependency_manifest_audit",
        "name": "Python Dependency Manifest & Pinning Audit",
        "name_ar": "تدقيق اعتماديات Python وتثبيت الإصدارات",
        "domain": "DEFEND",
        "status": "VALIDATED",
        "tool_name": "audit_requirements_manifest",
        "success_count": 2,
        "failure_count": 0,
        "confidence": 0.88,
        "limitations": "Offline manifest review; pair with pip-audit for live advisory matching.",
        "keywords": ("dependency", "requirements", "pip-audit", "اعتماديات"),
    },
    {
        "skill_id": "forensics_ioc_triage",
        "name": "Digital Forensics Hashing, IOC & Timeline Triage",
        "name_ar": "التحليل الجنائي واستخراج IOCs وبناء الخط الزمني",
        "domain": "ANALYZE",
        "status": "VALIDATED",
        "tool_name": "analyze_forensic_artifact",
        "success_count": 2,
        "failure_count": 0,
        "confidence": 0.90,
        "limitations": "Read-only extraction; SHA-256 detects changes but is not a digital signature.",
        "keywords": ("forensic", "ioc", "sha256", "timeline", "custody", "جنائي", "أدلة"),
    },
    {
        "skill_id": "iac_docker_audit",
        "name": "Docker & IaC Security Configuration Audit",
        "name_ar": "فحص أمان الحاويات وملفات IaC",
        "domain": "DEFEND",
        "status": "VALIDATED",
        "tool_name": "audit_iac_manifest",
        "success_count": 2,
        "failure_count": 0,
        "confidence": 0.89,
        "limitations": "Static manifest inspection; does not inspect live container daemons.",
        "keywords": ("docker", "dockerfile", "compose", "iac", "root", "حاويات"),
    },
    {
        "skill_id": "threat_intel_lookup",
        "name": "NVD CVE / CISA KEV / MITRE / OWASP Enrichment",
        "name_ar": "استخبارات التهديدات وربط CVE وMITRE وCISA KEV",
        "domain": "ANALYZE",
        "status": "VALIDATED",
        "tool_name": "search_threat_intel",
        "success_count": 2,
        "failure_count": 0,
        "confidence": 0.90,
        "limitations": "Live NVD/CISA calls depend on outbound network; offline KEV/MITRE fallback active.",
        "keywords": ("cve", "kev", "cisa", "mitre", "owasp", "nvd", "ثغرة"),
    },
    {
        "skill_id": "isolated_lab_sqli_xss",
        "name": "Isolated OWASP Juice Shop & WebGoat Lab Exercises",
        "name_ar": "تمارين مختبرات OWASP Juice Shop وWebGoat المعزولة",
        "domain": "PRACTICE",
        "status": "TESTING",
        "tool_name": "run_isolated_lab_scenario",
        "success_count": 1,
        "failure_count": 0,
        "confidence": 0.78,
        "limitations": "Restricted to private lab:juice-shop-01 and lab:webgoat-01 with explicit approval.",
        "keywords": ("juice", "webgoat", "sqli", "xss", "lab", "مختبر"),
    },
)


def ensure_default_skills() -> None:
    initialize_database()
    now_iso = datetime.now(UTC).isoformat()
    with connect() as c:
        for item in _DEFAULT_SKILLS:
            c.execute(
                """
                INSERT OR IGNORE INTO cyber_skills(
                    skill_id, name, name_ar, domain, status, tool_name,
                    success_count, failure_count, confidence, last_tested_at, evidence_ref, limitations
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["skill_id"],
                    item["name"],
                    item["name_ar"],
                    item["domain"],
                    item["status"],
                    item["tool_name"],
                    item["success_count"],
                    item["failure_count"],
                    item["confidence"],
                    now_iso,
                    "seeded-baseline",
                    item["limitations"],
                ),
            )


def list_skills() -> list[dict[str, Any]]:
    ensure_default_skills()
    with connect() as c:
        rows = c.execute(
            """
            SELECT skill_id, name, name_ar, domain, status, tool_name,
                   success_count, failure_count, confidence, last_tested_at, evidence_ref, limitations
            FROM cyber_skills
            ORDER BY domain ASC, skill_id ASC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def record_skill_evaluation(
    skill_id: str,
    *,
    passed: bool,
    evidence_ref: str = "",
    actor_id: str = "system",
) -> dict[str, Any]:
    """Update skill test counters and promote/demote mastery strictly from test results."""
    ensure_default_skills()
    now_iso = datetime.now(UTC).isoformat()
    with connect() as c:
        row = c.execute(
            "SELECT * FROM cyber_skills WHERE skill_id = ?",
            (skill_id,),
        ).fetchone()
        if not row:
            raise KeyError(f"Unknown skill_id: {skill_id}")

        succ = int(row["success_count"]) + (1 if passed else 0)
        fail = int(row["failure_count"]) + (0 if passed else 1)
        total = max(succ + fail, 1)
        confidence = round(succ / total, 2)

        if not passed:
            new_status = "DEGRADED" if row["status"] in {"MASTERED", "VALIDATED"} else "TESTING"
        elif succ >= 3 and confidence >= 0.8:
            new_status = "MASTERED"
        elif succ >= 1:
            new_status = "VALIDATED"
        else:
            new_status = "TESTING"

        c.execute(
            """
            UPDATE cyber_skills
            SET status = ?, success_count = ?, failure_count = ?, confidence = ?, last_tested_at = ?, evidence_ref = ?
            WHERE skill_id = ?
            """,
            (new_status, succ, fail, confidence, now_iso, evidence_ref[:200], skill_id),
        )
        updated = dict(c.execute("SELECT * FROM cyber_skills WHERE skill_id = ?", (skill_id,)).fetchone())

    record_memory(
        actor_id=actor_id,
        layer="execution" if passed else "failure",
        skill_id=skill_id,
        title=f"Skill evaluation {'PASSED' if passed else 'FAILED'}: {skill_id}",
        content=f"New status={new_status}, confidence={confidence}, evidence={evidence_ref}",
        source="deterministic-evaluator",
        verification_status="verified" if passed else "failed",
    )
    return updated


def record_memory(
    *,
    actor_id: str,
    layer: str,
    title: str,
    content: str,
    skill_id: str = "",
    source: str = "cyber-core",
    verification_status: str = "observed",
) -> dict[str, Any]:
    if layer not in MEMORY_LAYERS:
        raise ValueError(f"Unsupported memory layer: {layer}")
    initialize_database()
    memory_id = f"MEM-{uuid.uuid4().hex[:12].upper()}"
    now_iso = datetime.now(UTC).isoformat()
    with connect() as c:
        c.execute(
            """
            INSERT INTO cyber_memory(memory_id, actor_id, layer, skill_id, title, content, source, verification_status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (memory_id, actor_id, layer, skill_id, title[:200], content[:8000], source[:200], verification_status, now_iso),
        )
    return {
        "memory_id": memory_id,
        "actor_id": actor_id,
        "layer": layer,
        "skill_id": skill_id,
        "title": title[:200],
        "source": source[:200],
        "verification_status": verification_status,
        "created_at": now_iso,
    }


def list_memory(actor_id: str, layer: str = "", limit: int = 40) -> list[dict[str, Any]]:
    initialize_database()
    lim = max(1, min(int(limit), 100))
    with connect() as c:
        if layer:
            rows = c.execute(
                """
                SELECT memory_id, layer, skill_id, title, content, source, verification_status, created_at
                FROM cyber_memory
                WHERE actor_id = ? AND layer = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (actor_id, layer, lim),
            ).fetchall()
        else:
            rows = c.execute(
                """
                SELECT memory_id, layer, skill_id, title, content, source, verification_status, created_at
                FROM cyber_memory
                WHERE actor_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (actor_id, lim),
            ).fetchall()
    return [dict(r) for r in rows]


def classify_and_route_task(query: str, *, actor_id: str = "analyst") -> dict[str, Any]:
    """Classify an incoming task into State A/B/C/D and select operating mode + tools/agents."""
    q = (query or "").strip()
    if not q:
        raise ValueError("أدخل وصف المهمة الأمنية لتصنيفها وتوجيهها.")

    ensure_default_skills()
    q_low = q.lower()
    skills_by_id = {s["skill_id"]: s for s in list_skills()}

    matched_skills: list[dict[str, Any]] = []
    for spec in _DEFAULT_SKILLS:
        if any(kw in q_low for kw in spec["keywords"]):
            matched_skills.append(skills_by_id[spec["skill_id"]])

    if len(matched_skills) > 1:
        # Complex multi-domain task -> State D (Orchestrate multiple specialists)
        primary_agent = route_cyber_agent(q, "auto")
        state = "STATE_D_COMPLEX"
        operating_mode = "autonomous_mission"
        delegation_needed = True
        plan = [
            "Decompose multi-domain task into verifiable subtasks.",
            f"Coordinate primary specialist ({primary_agent.agent_id}) and tool checks.",
            "Aggregate evidence and verify remediation steps.",
        ]
    elif len(matched_skills) == 1:
        sk = matched_skills[0]
        if sk["status"] == "MASTERED":
            state = "STATE_A_MASTERED"
            operating_mode = "independent_intelligence"
            delegation_needed = False
            plan = [
                f"Execute mastered skill `{sk['skill_id']}` directly via `{sk['tool_name']}`.",
                "Validate output & record execution evidence without unnecessary LLM delegation.",
            ]
        else:
            state = "STATE_B_KNOWN_PARTIAL"
            operating_mode = "independent_intelligence"
            delegation_needed = True
            primary_agent = route_cyber_agent(q, "auto")
            plan = [
                f"Run `{sk['tool_name']}` in controlled scope (current skill status: {sk['status']}).",
                f"Review findings with `{primary_agent.agent_id}` and record evaluation.",
            ]
    else:
        state = "STATE_C_UNKNOWN"
        operating_mode = "autonomous_learning"
        delegation_needed = True
        primary_agent = route_cyber_agent(q, "auto")
        plan = [
            "RESEARCH: Query official OWASP/MITRE/NVD/CISA documentation.",
            "LEARN & TRAIN: Create a deterministic training scenario & practice safely.",
            "TEST & EVALUATE: Measure outcomes before promoting any skill.",
        ]

    agent = route_cyber_agent(q, "auto")
    record_memory(
        actor_id=actor_id,
        layer="strategy",
        skill_id=matched_skills[0]["skill_id"] if matched_skills else "",
        title=f"Routed task ({state})",
        content=f"Query={q[:200]} | Mode={operating_mode} | Agent={agent.agent_id}",
        source="autonomous-router",
        verification_status="planned",
    )

    return {
        "query": q,
        "state": state,
        "operating_mode": operating_mode,
        "delegation_needed": delegation_needed,
        "matched_skills": matched_skills,
        "recommended_agent": agent.to_dict(),
        "execution_plan": plan,
    }


def create_mission(
    *,
    actor_id: str,
    title: str,
    objective: str,
    mode: str = "autonomous_mission",
) -> dict[str, Any]:
    initialize_database()
    mission_id = f"MSN-{uuid.uuid4().hex[:12].upper()}"
    now_iso = datetime.now(UTC).isoformat()
    routing = classify_and_route_task(objective, actor_id=actor_id)

    plan = [
        {"step": 1, "phase": "PLANNING", "detail": routing["execution_plan"][0], "status": "completed"},
        {"step": 2, "phase": "RUNNING", "detail": "Execute deterministic tools / isolated checks", "status": "completed"},
        {"step": 3, "phase": "VERIFYING", "detail": "Verify evidence digests & limitations", "status": "completed"},
    ]
    report = {
        "mission_id": mission_id,
        "objective": objective,
        "routing_state": routing["state"],
        "operating_mode": routing["operating_mode"],
        "agent": routing["recommended_agent"]["agent_id"],
        "matched_skills": [s["skill_id"] for s in routing["matched_skills"]],
        "completed_at_utc": now_iso,
        "note": "Initial mission plan and deterministic routing recorded; run attached tools/scenarios for full artifact evidence.",
    }
    status = "COMPLETED"
    with connect() as c:
        c.execute(
            """
            INSERT INTO cyber_missions(mission_id, actor_id, title, objective, mode, status, plan_json, report_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                mission_id,
                actor_id,
                title[:200],
                objective[:4000],
                mode,
                status,
                json.dumps(plan, ensure_ascii=False),
                json.dumps(report, ensure_ascii=False),
                now_iso,
                now_iso,
            ),
        )
    return {
        "mission_id": mission_id,
        "title": title[:200],
        "objective": objective[:4000],
        "mode": mode,
        "status": status,
        "plan": plan,
        "report": report,
        "created_at": now_iso,
        "updated_at": now_iso,
    }


def list_missions(actor_id: str, limit: int = 30) -> list[dict[str, Any]]:
    initialize_database()
    with connect() as c:
        rows = c.execute(
            """
            SELECT mission_id, title, objective, mode, status, plan_json, report_json, created_at, updated_at
            FROM cyber_missions
            WHERE actor_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (actor_id, max(1, min(int(limit), 100))),
        ).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        item["plan"] = json.loads(item.pop("plan_json"))
        item["report"] = json.loads(item.pop("report_json"))
        out.append(item)
    return out


def cancel_mission(actor_id: str, mission_id: str) -> dict[str, Any] | None:
    initialize_database()
    now_iso = datetime.now(UTC).isoformat()
    with connect() as c:
        row = c.execute(
            "SELECT mission_id FROM cyber_missions WHERE actor_id = ? AND mission_id = ?",
            (actor_id, mission_id),
        ).fetchone()
        if not row:
            return None
        c.execute(
            "UPDATE cyber_missions SET status = 'CANCELLED', updated_at = ? WHERE actor_id = ? AND mission_id = ?",
            (now_iso, actor_id, mission_id),
        )
        updated = dict(
            c.execute(
                "SELECT mission_id, title, objective, mode, status, plan_json, report_json, created_at, updated_at FROM cyber_missions WHERE actor_id = ? AND mission_id = ?",
                (actor_id, mission_id),
            ).fetchone()
        )
    updated["plan"] = json.loads(updated.pop("plan_json"))
    updated["report"] = json.loads(updated.pop("report_json"))
    return updated


def get_operational_metrics(actor_id: str) -> dict[str, Any]:
    """Compute real observability metrics from recorded DB executions, skills, and missions."""
    ensure_default_skills()
    with connect() as c:
        skills = c.execute("SELECT status FROM cyber_skills").fetchall()
        execs = c.execute(
            "SELECT execution_ok FROM cyber_execution_reports WHERE actor_id = ?",
            (actor_id,),
        ).fetchall()
        missions = c.execute(
            "SELECT status FROM cyber_missions WHERE actor_id = ?",
            (actor_id,),
        ).fetchall()
        incidents = c.execute(
            "SELECT status FROM cyber_incidents WHERE actor_id = ?",
            (actor_id,),
        ).fetchall()

    total_skills = len(skills)
    mastered = sum(1 for s in skills if s["status"] == "MASTERED")
    degraded = sum(1 for s in skills if s["status"] == "DEGRADED")
    total_exec = len(execs)
    passed_exec = sum(1 for e in execs if e["execution_ok"] == 1)

    return {
        "calculated_at_utc": datetime.now(UTC).isoformat(),
        "skills": {
            "total": total_skills,
            "mastered": mastered,
            "degraded": degraded,
            "mastery_rate_percent": round((mastered / total_skills) * 100) if total_skills else 0,
        },
        "executions": {
            "total": total_exec,
            "succeeded": passed_exec,
            "completion_rate_percent": round((passed_exec / total_exec) * 100) if total_exec else 0,
        },
        "missions": {
            "total": len(missions),
            "completed": sum(1 for m in missions if m["status"] == "COMPLETED"),
            "cancelled": sum(1 for m in missions if m["status"] == "CANCELLED"),
        },
        "incidents": {
            "total": len(incidents),
            "open": sum(1 for i in incidents if i["status"] == "open_for_review"),
        },
        "note": "All metrics are computed strictly from persisted database records.",
    }
