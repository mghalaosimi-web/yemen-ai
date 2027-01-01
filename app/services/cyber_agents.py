"""Specialist Cybersecurity Agent registry and deterministic task router."""
from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class CyberAgentProfile:
    agent_id: str
    name: str
    name_ar: str
    specialty: str
    specialty_ar: str
    keywords: tuple[str, ...]
    recommended_tools: tuple[str, ...]
    system_directive: str

    def to_dict(self) -> dict:
        data = asdict(self)
        data["keywords"] = list(self.keywords)
        data["recommended_tools"] = list(self.recommended_tools)
        return data


_AGENTS: tuple[CyberAgentProfile, ...] = (
    CyberAgentProfile(
        agent_id="soc_analyst",
        name="SOC Analyst Agent",
        name_ar="وكيل محلل SOC وفرز الحوادث",
        specialty="Log correlation, SIEM triage, brute-force & web attack detection, MITRE mapping",
        specialty_ar="ربط السجلات، فرز تنبيهات SIEM، اكتشاف هجمات القوة الغاشمة والويب، وربطها بـ MITRE ATT&CK",
        keywords=("log", "siem", "soc", "ssh", "auth", "brute", "ip", "alert", "سجل", "تنبيه", "هجوم"),
        recommended_tools=("analyze_security_logs", "soc_auth_timeline", "soc_web_attack_triage"),
        system_directive="Focus on Blue Team SIEM triage, log correlation, false-positive caveats, MITRE ATT&CK mapping, and containment verification.",
    ),
    CyberAgentProfile(
        agent_id="appsec_sast",
        name="AppSec & SAST Agent",
        name_ar="وكيل أمن التطبيقات والفحص الساكن",
        specialty="Python AST SAST, Bandit/Ruff findings, dependency auditing, secure code remediation",
        specialty_ar="فحص كود Python ساكناً، تحليل الاعتماديات، وإصلاح الثغرات البرمجية",
        keywords=("sast", "code", "python", "bandit", "ruff", "eval", "pickle", "dependency", "requirements", "كود", "ثغرة", "اعتماديات"),
        recommended_tools=("analyze_python_sast_snippet", "audit_requirements_manifest", "python_sast_extended"),
        system_directive="Focus on secure coding, AST/SAST findings, parameterized queries, safe deserialization, and pinned dependency remediation.",
    ),
    CyberAgentProfile(
        agent_id="forensics_ir",
        name="Forensics & IR Agent",
        name_ar="وكيل التحليل الجنائي والاستجابة للحوادث",
        specialty="Evidence hashing, IOC extraction, timeline reconstruction, chain of custody",
        specialty_ar="حساب بصمات الأدلة، استخراج مؤشرات الاختراق IOCs، بناء الخط الزمني، وسلسلة الحفظ",
        keywords=("forensic", "ioc", "hash", "sha256", "timeline", "incident", "custody", "جنائي", "أدلة", "بصمة", "حادث"),
        recommended_tools=("analyze_forensic_artifact", "verify_evidence_bundle"),
        system_directive="Focus on evidence preservation, SHA-256 integrity, UTC timelines, IOC triage, and stating analytical limitations clearly.",
    ),
    CyberAgentProfile(
        agent_id="threat_intel",
        name="Threat Intelligence Agent",
        name_ar="وكيل استخبارات التهديدات",
        specialty="NVD CVE 2.0, CISA KEV, MITRE ATT&CK techniques, OWASP Top 10:2021",
        specialty_ar="تحليل ثغرات CVE وCISA KEV وتكتيكات MITRE ATT&CK ومعايير OWASP Top 10",
        keywords=("cve", "kev", "cisa", "nvd", "mitre", "owasp", "cvss", "advisory", "ثغرة", "استخبارات"),
        recommended_tools=("search_threat_intel", "lookup_nvd_cve", "lookup_cisa_kev"),
        system_directive="Cite canonical NVD, CISA KEV, MITRE ATT&CK, and OWASP references; distinguish published CVSS severity from local context.",
    ),
    CyberAgentProfile(
        agent_id="lab_mentor",
        name="Isolated Lab Mentor Agent",
        name_ar="وكيل مرشد المختبرات المعزولة",
        specialty="OWASP Juice Shop & WebGoat guided defensive and ethical lab coaching",
        specialty_ar="التوجيه العملي في مختبرات OWASP Juice Shop وWebGoat المعزولة",
        keywords=("juice", "webgoat", "sqli", "xss", "jwt", "headers", "lab", "ctf", "مختبر", "حقن"),
        recommended_tools=("juice_shop_guided_sqli", "juice_shop_guided_xss", "webgoat_lab_readiness", "audit_http_headers", "inspect_jwt_token"),
        system_directive="Guide the learner inside approved isolated labs only; explain attack mechanics, detection signals, and secure code fixes.",
    ),
    CyberAgentProfile(
        agent_id="network_security",
        name="Network Security Analyst",
        name_ar="وكيل محلل أمن الشبكات",
        specialty="Network architecture, DNS/HTTP/TLS protocol analysis, firewall policy, authorized traffic inspection",
        specialty_ar="تحليل بنية الشبكات وبروتوكولات DNS/HTTP/TLS ومراجعة سياسات الجدار الناري",
        keywords=("network", "pcap", "dns", "tls", "firewall", "port", "nmap", "شبكة", "منافذ", "جدار"),
        recommended_tools=("audit_http_headers", "analyze_security_logs"),
        system_directive="Focus on network protocols, TLS hardening, firewall segmentation, and authorized defensive traffic analysis.",
    ),
    CyberAgentProfile(
        agent_id="cloud_security",
        name="Cloud Security Analyst",
        name_ar="وكيل محلل أمن الحوسبة السحابية",
        specialty="IaC/Docker review, IAM least privilege, storage exposure, CI/CD & API key hygiene",
        specialty_ar="مراجعة إعدادات السحابة وDocker/IaC وصلاحيات IAM وأمان خطوط CI/CD",
        keywords=("cloud", "iam", "docker", "iac", "dockerfile", "compose", "s3", "ci/cd", "سحابة", "حاويات"),
        recommended_tools=("audit_iac_manifest", "linux_permissions_basics"),
        system_directive="Focus on least-privilege IAM, container isolation, non-root execution, secret hygiene, and CI/CD hardening.",
    ),
    CyberAgentProfile(
        agent_id="incident_response",
        name="Incident Response Agent",
        name_ar="وكيل الاستجابة للحوادث",
        specialty="Incident triage, severity classification, containment/recovery planning, post-incident lessons",
        specialty_ar="تصنيف الحوادث الأمنية وخطط الاحتواء والاستعادة وتقارير ما بعد الحادث",
        keywords=("containment", "recovery", "playbook", "ir", "triage", "breach", "احتواء", "استجابة", "استعادة"),
        recommended_tools=("cyber_incidents", "analyze_forensic_artifact", "soc_auth_timeline"),
        system_directive="Focus on structured incident classification, authorized containment, recovery verification, and post-incident lessons learned.",
    ),
)


def list_cyber_agents() -> list[dict]:
    return [agent.to_dict() for agent in _AGENTS]


def route_cyber_agent(query: str, requested_agent: str = "auto") -> CyberAgentProfile:
    """Route a request to an explicit specialist agent or infer the best match."""
    req = (requested_agent or "auto").strip().lower()
    for agent in _AGENTS:
        if agent.agent_id == req:
            return agent

    q_low = (query or "").lower()
    best_agent = _AGENTS[4]  # default: lab_mentor
    best_score = 0
    for agent in _AGENTS:
        score = sum(1 for kw in agent.keywords if kw in q_low)
        if score > best_score:
            best_score = score
            best_agent = agent
    return best_agent
