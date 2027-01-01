"""Product-owned, versioned cyber practice scenario catalog."""
from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class CyberScenario:
    scenario_id: str
    version: str
    title: str
    title_ar: str
    track: str
    difficulty: str
    execution_mode: str
    objective: str
    commands: tuple[str, ...]
    safety: str

    def public_dict(self) -> dict:
        value = asdict(self)
        value["commands"] = list(self.commands)
        return value


_SCENARIOS = (
    CyberScenario(
        scenario_id="python_sast_basics",
        version="1.0.0",
        title="Python source security review",
        title_ar="فحص أمان كود Python",
        track="ANALYZE",
        difficulty="beginner",
        execution_mode="offline_worker",
        objective="Run Bandit and Ruff against a bundled training project and inspect real findings.",
        commands=("bandit -r . -f json --exit-zero", "ruff check . --output-format json"),
        safety="Bundled read-only training files; no submitted code is executed and the worker has no external network.",
    ),
    CyberScenario(
        scenario_id="python_sast_extended",
        version="1.0.0",
        title="Extended Python security analysis",
        title_ar="فحص Python المتقدم وتحليل الأنماط الخطرة",
        track="ANALYZE",
        difficulty="intermediate",
        execution_mode="offline_worker",
        objective="Combine Bandit, Ruff and AST-based checks for unsafe deserialization, shell execution, weak hashes, disabled TLS verification and hardcoded secrets.",
        commands=("bandit -r . -f json --exit-zero", "ruff check . --output-format json", "python analyze_source.py"),
        safety="Bundled training source is parsed/scanned only; no sample is imported or executed and the worker has no external network.",
    ),
    CyberScenario(
        scenario_id="linux_permissions_basics",
        version="1.0.0",
        title="Linux file permissions",
        title_ar="أساسيات صلاحيات ملفات Linux",
        track="LEARN",
        difficulty="beginner",
        execution_mode="offline_worker",
        objective="Inspect permissions, ownership and file types in a disposable training workspace.",
        commands=("stat -c '%A %a %U:%G %n' ./training-file.txt", "find . -maxdepth 1 -type f -printf '%M %u:%g %p\\n'"),
        safety="Read-only commands against bundled sample files; no host filesystem mounts.",
    ),
    CyberScenario(
        scenario_id="log_detection_bruteforce",
        version="1.0.0",
        title="Authentication failure detection",
        title_ar="اكتشاف محاولات الدخول الفاشلة",
        track="DEFEND",
        difficulty="beginner",
        execution_mode="offline_worker",
        objective="Search synthetic authentication logs, build an event timeline, group failures by source IP, and emit a threshold-based triage finding with evidence line numbers.",
        commands=("grep -Ein 'Failed password|authentication failure|invalid user' ./auth.log", "python analyze_auth.py"),
        safety="Synthetic RFC 5737 documentation IP addresses only; offline parsing only. Threshold matches are triage signals, not proof of compromise; no blocking or network interaction.",
    ),
    CyberScenario(
        scenario_id="soc_auth_timeline",
        version="1.0.0",
        title="SOC authentication triage and timeline",
        title_ar="فرز سجلات المصادقة وبناء الخط الزمني في SOC",
        track="DEFEND",
        difficulty="intermediate",
        execution_mode="offline_worker",
        objective="Correlate failed and successful SSH authentication events, identify repeated failures by source, and produce structured evidence for analyst review.",
        commands=("python analyze_auth.py",),
        safety="Bundled synthetic logs only; offline analysis with no network, account lockout, IP blocking, or host changes.",
    ),
    CyberScenario(
        scenario_id="soc_web_attack_triage",
        version="1.0.0",
        title="SOC web attack and Sigma-style log triage",
        title_ar="فرز هجمات الويب وتحليل سجلات الوصول في SOC",
        track="DEFEND",
        difficulty="intermediate",
        execution_mode="offline_worker",
        objective="Parse synthetic web access logs for scanner probes, SQLi, and path traversal, and produce MITRE-mapped incident candidates.",
        commands=("python analyze_web.py",),
        safety="Bundled synthetic RFC 5737 web logs only; offline parsing with no live network or WAF changes.",
    ),
    CyberScenario(
        scenario_id="webgoat_lab_readiness",
        version="1.0.0",
        title="OWASP WebGoat isolated lab readiness",
        title_ar="التحقق من جاهزية مختبر OWASP WebGoat",
        track="PRACTICE",
        difficulty="beginner",
        execution_mode="isolated_lab",
        objective="Verify that the private WebGoat training application is reachable from the isolated executor before enabling lesson-specific exercises.",
        commands=("GET http://webgoat:8080/WebGoat — readiness probe only",),
        safety="Fixed private lab:webgoat-01 target only; no credentials, lesson answers, exploit payloads, public hosts, or Internet egress.",
    ),
    CyberScenario(
        scenario_id="webgoat_lesson_catalog_probe",
        version="1.0.0",
        title="OWASP WebGoat lesson endpoint verification",
        title_ar="فحص توفر مسارات الدروس في مختبر OWASP WebGoat",
        track="PRACTICE",
        difficulty="beginner",
        execution_mode="isolated_lab",
        objective="Verify that the private WebGoat login and lesson endpoints respond cleanly inside the isolated lab network.",
        commands=("GET http://webgoat:8080/WebGoat/login — read-only availability check",),
        safety="Fixed private lab:webgoat-01 target only; no credentials, lesson answers, or exploit payloads are sent.",
    ),
    CyberScenario(
        scenario_id="juice_shop_guided_sqli",
        version="1.0.0",
        title="Guided SQL injection: login authentication",
        title_ar="تطبيق حقن SQL: تجاوز تسجيل الدخول",
        track="PRACTICE",
        difficulty="intermediate",
        execution_mode="isolated_lab",
        objective="Send one fixed SQL injection training payload to the disposable OWASP Juice Shop login endpoint and inspect the redacted authentication result.",
        commands=("POST http://juice-shop:3000/rest/user/login — email: ' OR true-- ; password: training-password-invalid",),
        safety="Only the private lab:juice-shop-01 container is reachable. No user URL, custom payload, public target, host port or Internet egress is accepted.",
    ),
    CyberScenario(
        scenario_id="juice_shop_rest_security_audit",
        version="1.0.0",
        title="OWASP Juice Shop REST & security header audit",
        title_ar="فحص ترويسات الأمان وتحديات OWASP Juice Shop",
        track="ANALYZE",
        difficulty="beginner",
        execution_mode="isolated_lab",
        objective="Inspect the private Juice Shop container for missing HTTP security headers and enumerate available training challenges.",
        commands=("GET http://juice-shop:3000/ & /api/Challenges — read-only audit",),
        safety="Read-only check against the private lab:juice-shop-01 container; no exploit payload or external host.",
    ),
    CyberScenario(
        scenario_id="juice_shop_guided_xss",
        version="1.0.0",
        title="Guided XSS reflection & encoding check",
        title_ar="فحص انعكاس المدخلات وتشفير XSS في Juice Shop",
        track="PRACTICE",
        difficulty="intermediate",
        execution_mode="isolated_lab",
        objective="Send a fixed benign marker to the private Juice Shop search API to inspect reflection and output encoding behavior.",
        commands=("GET http://juice-shop:3000/rest/products/search?q=yemenai_xss_probe_123 — fixed marker",),
        safety="Private lab:juice-shop-01 only; fixed benign marker with no script execution or external target.",
    ),
    CyberScenario(
        scenario_id="webgoat_auth_lesson_probe",
        version="1.0.0",
        title="OWASP WebGoat actuator & lesson menu check",
        title_ar="فحص صحة WebGoat وقائمة الدروس المعزولة",
        track="PRACTICE",
        difficulty="beginner",
        execution_mode="isolated_lab",
        objective="Verify WebGoat actuator health and lesson menu endpoint status inside the private lab network.",
        commands=("GET http://webgoat:8080/WebGoat/actuator/health & /service/lessonmenu.mvc",),
        safety="Fixed private lab:webgoat-01 target only; read-only availability check.",
    ),
)


def list_scenarios() -> list[dict]:
    return [scenario.public_dict() for scenario in _SCENARIOS]


def get_scenario(scenario_id: str) -> CyberScenario | None:
    return next((item for item in _SCENARIOS if item.scenario_id == scenario_id), None)
