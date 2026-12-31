"""Structured Cyber Defense academy paths and deterministic assessments."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime


_PATHS = {
    "foundations": {
        "title": "Cybersecurity Foundations",
        "title_ar": "أساسيات الأمن السيبراني",
        "level": "beginner",
        "description": "Linux, identity, logs, security principles and safe lab practice.",
        "modules": {
            "linux_permissions": {
                "title": "Linux permissions and least privilege",
                "title_ar": "صلاحيات Linux ومبدأ أقل امتياز",
                "objectives": ["Read file modes and ownership", "Identify excessive permissions", "Apply least-privilege reasoning"],
                "practical_scenarios": ["linux_permissions_basics"],
                "questions": [
                    {"id": "f1", "prompt": "What does mode 600 mean for a regular file?", "choices": ["Owner read/write; no access for group or others", "Everyone can read and write", "Owner execute only"], "answer": 0, "explanation": "600 grants read/write to the owner and no permissions to group or others."},
                    {"id": "f2", "prompt": "Which principle should guide service-account permissions?", "choices": ["Give administrator rights by default", "Least privilege", "Share one account across teams"], "answer": 1, "explanation": "Grant only the permissions required for the task."},
                    {"id": "f3", "prompt": "What does a world-writable sensitive config file indicate?", "choices": ["A safe default", "Potential unauthorized modification risk", "A backup guarantee"], "answer": 1, "explanation": "Other local users may be able to alter the configuration."},
                ],
            },
            "authentication_logs": {
                "title": "Authentication events and log basics",
                "title_ar": "أحداث المصادقة وأساسيات السجلات",
                "objectives": ["Distinguish failed and successful logins", "Correlate source and account", "Preserve timestamps and evidence"],
                "practical_scenarios": ["soc_auth_timeline"],
                "questions": [
                    {"id": "a1", "prompt": "A failed-login threshold is best treated as:", "choices": ["Proof of compromise", "A triage signal requiring context", "A reason to delete logs"], "answer": 1, "explanation": "Thresholds prioritize review; they do not prove malicious intent."},
                    {"id": "a2", "prompt": "Why preserve original line numbers and timestamps?", "choices": ["To support traceability and timeline reconstruction", "To make logs larger", "To hide event order"], "answer": 0, "explanation": "Analysts need reproducible references to source evidence."},
                    {"id": "a3", "prompt": "What should an analyst do after a suspicious success event?", "choices": ["Immediately erase the account", "Correlate surrounding events and validate context", "Assume the IP is malicious"], "answer": 1, "explanation": "Correlate identity, source, time, and surrounding activity before response."},
                ],
            },
        },
    },
    "secure_code": {
        "title": "Secure Software Development",
        "title_ar": "تطوير البرمجيات الآمنة",
        "level": "intermediate",
        "description": "Static analysis, secure coding patterns and dependency risk management.",
        "modules": {
            "python_sast": {
                "title": "Python static application security testing",
                "title_ar": "فحص أمان تطبيقات Python ساكناً",
                "objectives": ["Interpret Bandit and Ruff findings", "Recognize unsafe deserialization and shell execution", "Prioritize remediation by severity"],
                "practical_scenarios": ["python_sast_basics", "python_sast_extended"],
                "questions": [
                    {"id": "s1", "prompt": "Why is eval(user_input) dangerous?", "choices": ["It may execute attacker-controlled Python expressions", "It encrypts the input", "It validates types"], "answer": 0, "explanation": "Untrusted input can become executable code."},
                    {"id": "s2", "prompt": "What is the safer subprocess pattern?", "choices": ["shell=True with concatenated input", "A fixed argument list and shell=False", "Build a shell command from user text"], "answer": 1, "explanation": "Use a fixed executable and argument vector; validate inputs."},
                    {"id": "s3", "prompt": "Static analysis should:", "choices": ["Import and run every sample", "Inspect source without executing untrusted code", "Ignore findings with no exploit proof"], "answer": 1, "explanation": "Static analysis parses source and reports potential patterns without running the sample."},
                ],
            },
            "dependency_security": {
                "title": "Dependency vulnerability management",
                "title_ar": "إدارة ثغرات الاعتماديات",
                "objectives": ["Read package audit output", "Prioritize fixed versions", "Document exceptions and expiry dates"],
                "practical_scenarios": ["python_sast_extended"],
                "questions": [
                    {"id": "d1", "prompt": "A dependency advisory lists a patched version. What is the preferred response?", "choices": ["Upgrade and run regression tests", "Ignore the advisory", "Disable the audit"], "answer": 0, "explanation": "Upgrade to a fixed compatible release and verify the application."},
                    {"id": "d2", "prompt": "A temporary vulnerability exception should include:", "choices": ["No expiry", "A reason, scope, owner and expiry/review date", "A hidden comment only"], "answer": 1, "explanation": "Exceptions must be narrow, justified and time-bounded."},
                    {"id": "d3", "prompt": "Why retain the raw audit report and its digest?", "choices": ["For traceability and integrity checks", "To conceal vulnerable packages", "To replace patching"], "answer": 0, "explanation": "The report and digest preserve evidence of what was assessed."},
                ],
            },
        },
    },
    "soc_analyst": {
        "title": "SOC Analyst Operations",
        "title_ar": "عمليات محلل مركز العمليات الأمنية",
        "level": "intermediate",
        "description": "Event correlation, detection logic, incident triage and evidence handling.",
        "modules": {
            "log_triage": {
                "title": "Log triage and event correlation",
                "title_ar": "فرز السجلات وربط الأحداث",
                "objectives": ["Build timelines", "Correlate identities and sources", "Distinguish indicators from conclusions"],
                "practical_scenarios": ["log_detection_bruteforce", "soc_auth_timeline"],
                "questions": [
                    {"id": "l1", "prompt": "What is the strongest basis for a brute-force triage finding?", "choices": ["A single failed login", "Repeated failures correlated by source and time", "An IP address alone"], "answer": 1, "explanation": "Correlated repeated events provide stronger triage context."},
                    {"id": "l2", "prompt": "What should a detection rule contain?", "choices": ["Stable rule ID, logic, severity and rationale", "Only an emoji", "An automatic block action by default"], "answer": 0, "explanation": "Rules need stable identity, transparent logic and documented limitations."},
                    {"id": "l3", "prompt": "A detection confidence score means:", "choices": ["Certainty of compromise", "An estimate that must be interpreted with evidence", "A replacement for investigation"], "answer": 1, "explanation": "Confidence is an analytical estimate, not proof."},
                ],
            },
            "incident_handling": {
                "title": "Incident response and evidence preservation",
                "title_ar": "الاستجابة للحوادث وحفظ الأدلة",
                "objectives": ["Preserve original evidence", "Record UTC timestamps", "Document containment decisions"],
                "practical_scenarios": ["soc_auth_timeline", "soc_web_attack_triage"],
                "questions": [
                    {"id": "i1", "prompt": "What should happen before modifying evidence?", "prompt_ar": "ما الإجراء الواجب قبل تعديل أي دليل رقمي؟", "choices": ["Record provenance and preserve a copy", "Overwrite the source", "Remove timestamps"], "choices_ar": ["توثيق المصدر وحفظ نسخة أصلية", "الكتابة فوق المصدر", "حذف الطوابع الزمنية"], "answer": 0, "explanation": "Preserve original evidence and record acquisition context."},
                    {"id": "i2", "prompt": "What does SHA-256 provide in an evidence report?", "prompt_ar": "ماذا توفر بصمة SHA-256 في تقرير الأدلة؟", "choices": ["A tamper-detection digest", "A digital signature by itself", "Proof that the analyst is trusted"], "choices_ar": ["ملخصاً لكشف أي تعديل أو تلاعب", "توقيعاً رقمياً بحد ذاته", "إثباتاً لثقة المحلل"], "answer": 0, "explanation": "A digest helps detect changes but does not authenticate the creator."},
                    {"id": "i3", "prompt": "When is containment appropriate?", "prompt_ar": "متى يكون الاحتواء مناسباً؟", "choices": ["After considering impact, scope and authority", "Automatically for every alert", "Before reviewing any evidence"], "choices_ar": ["بعد تقييم الأثر والنطاق والصلاحية", "تلقائياً لكل تنبيه", "قبل مراجعة أي دليل"], "answer": 0, "explanation": "Containment decisions should be evidence-based and authorized."},
                ],
            },
            "web_attack_triage": {
                "title": "Web attack log triage & MITRE mapping",
                "title_ar": "فرز هجمات الويب وربطها بـ MITRE ATT&CK",
                "objectives": ["Identify scanner probes and SQLi/LFI patterns", "Map web indicators to MITRE ATT&CK", "Triage HTTP status codes with context"],
                "practical_scenarios": ["soc_web_attack_triage"],
                "questions": [
                    {"id": "wa1", "prompt": "Repeated 404 probes for /.env and /.git/config indicate:", "prompt_ar": "تكرار طلبات 404 لمسارات /.env و /.git/config يشير إلى:", "choices": ["Active reconnaissance / scanning (T1595)", "Normal browser caching", "A valid OAuth login"], "choices_ar": ["استطلاع وفحص نشط (T1595)", "تخزين مؤقت طبيعي", "تسجيل دخول OAuth"], "answer": 0, "explanation": "Automated scanners frequently probe hidden config files (MITRE T1595)."},
                    {"id": "wa2", "prompt": "Why inspect HTTP 500 responses alongside UNION SELECT payloads?", "prompt_ar": "لماذا نفحص استجابات HTTP 500 مع حمولات UNION SELECT؟", "choices": ["To check whether the query caused an unhandled backend SQL error", "To disable TLS", "To delete access logs"], "choices_ar": ["للتحقق مما إذا كان الاستعلام تسبب في خطأ SQL بالخادم", "لتعطيل TLS", "لحذف سجلات الوصول"], "answer": 0, "explanation": "Correlating payload patterns with backend 500 errors helps prioritize SQLi triage."},
                    {"id": "wa3", "prompt": "What is the primary defense against path traversal (../)?", "prompt_ar": "ما الدفاع الأساسي ضد ثغرة اجتياز المسار (../)؟", "choices": ["Canonicalize paths and enforce an allowlisted root directory", "Hide file extensions in CSS", "Allow any relative path"], "choices_ar": ["تطبيع المسارات والتحقق من بقائها داخل المجلد المسموح", "إخفاء الامتدادات في CSS", "السماح بأي مسار نسبي"], "answer": 0, "explanation": "Resolve paths and verify they remain inside the intended base directory."},
                ],
            },
        },
    },
    "web_security": {
        "title": "Web Application Security Labs",
        "title_ar": "مختبرات أمن تطبيقات الويب",
        "level": "intermediate",
        "description": "Understand vulnerable training applications and practice only inside isolated labs.",
        "modules": {
            "webgoat_intro": {
                "title": "OWASP WebGoat lab orientation",
                "title_ar": "التعريف بمختبر OWASP WebGoat",
                "objectives": ["Understand the intentionally vulnerable training target", "Keep the lab private", "Separate lessons from production systems"],
                "practical_scenarios": ["webgoat_lab_readiness", "webgoat_lesson_catalog_probe"],
                "questions": [
                    {"id": "w1", "prompt": "What is WebGoat designed for?", "prompt_ar": "لماذا صُمم تطبيق WebGoat؟", "choices": ["A deliberately vulnerable training application", "A production firewall", "A package manager"], "choices_ar": ["تطبيق تدريبي مصمم عمداً بثغرات للتعلم الآمن", "جدار حماية إنتاجي", "مدير حزم"], "answer": 0, "explanation": "WebGoat is an intentionally vulnerable application for safe security learning."},
                    {"id": "w2", "prompt": "How should a training target be exposed?", "prompt_ar": "كيف يجب تشغيل هدف التدريب؟", "choices": ["Publicly without authentication", "Only within a controlled lab or loopback-bound development setup", "Through an unrestricted internet tunnel"], "choices_ar": ["بشكل عام دون مصادقة", "فقط داخل مختبر معزول أو بيئة محلية مقيدة", "عبر نفق إنترنت مفتوح"], "answer": 1, "explanation": "Keep vulnerable training services isolated and inaccessible from the public internet."},
                    {"id": "w3", "prompt": "The current WebGoat worker scenario performs:", "prompt_ar": "ما الذي ينفذه سيناريو WebGoat الحالي؟", "choices": ["A readiness and endpoint availability check only", "A full exploit chain", "Credential theft"], "choices_ar": ["فحص الجاهزية وتوفر المسارات فقط", "سلسلة استغلال كاملة", "سرقة بيانات اعتماد"], "answer": 0, "explanation": "The implemented probes check service and login endpoint readiness safely."},
                ],
            },
            "sqli_lab": {
                "title": "Guided SQL injection lab",
                "title_ar": "مختبر حقن SQL الموجّه",
                "objectives": ["Understand input handling flaws", "Observe authentication behavior", "Explain parameterized query remediation"],
                "practical_scenarios": ["juice_shop_guided_sqli", "juice_shop_rest_security_audit"],
                "questions": [
                    {"id": "q1", "prompt": "What is the primary defense against SQL injection?", "prompt_ar": "ما الدفاع الأساسي ضد حقن SQL؟", "choices": ["Parameterized queries", "String concatenation", "Hiding error messages only"], "choices_ar": ["الاستعلامات المعلمة (Parameterized queries)", "دمج النصوص", "إخفاء رسائل الخطأ فقط"], "answer": 0, "explanation": "Bind values as parameters; do not concatenate untrusted input into SQL."},
                    {"id": "q2", "prompt": "Where may the guided exercise run?", "prompt_ar": "أين يُسمح بتشغيل التمرين الموجّه؟", "choices": ["Any public website", "Only the fixed disposable training container", "Any user-supplied IP"], "choices_ar": ["أي موقع عام", "فقط حاوية التدريب المعزولة الثابتة", "أي عنوان IP يدخله المستخدم"], "answer": 1, "explanation": "Active practice is restricted to the product-owned isolated lab."},
                    {"id": "q3", "prompt": "A successful lab result should be verified by:", "prompt_ar": "كيف يجب التحقق من نجاح نتيجة المختبر؟", "choices": ["HTTP 200 alone", "Expected training identity and redacted evidence", "A non-empty response body"], "choices_ar": ["رمز HTTP 200 فقط", "الهوية التدريبية المتوقعة والأدلة المنقحة", "أي محتوى غير فارغ"], "answer": 1, "explanation": "The exercise checks the expected training identity, not status code alone."},
                ],
            },
        },
    },
}


def list_path_catalog() -> list[dict]:
    catalog = []
    for path_id, path in _PATHS.items():
        modules = []
        for module_id, module in path["modules"].items():
            modules.append({
                "module_id": module_id,
                "title": module["title"],
                "title_ar": module["title_ar"],
                "objectives": list(module["objectives"]),
                "practical_scenarios": list(module["practical_scenarios"]),
                "question_count": len(module["questions"]),
                "questions": [
                    {
                        "question_id": q["id"],
                        "prompt": q["prompt"],
                        "prompt_ar": q.get("prompt_ar", q["prompt"]),
                        "choices": list(q["choices"]),
                        "choices_ar": list(q.get("choices_ar", q["choices"])),
                    }
                    for q in module["questions"]
                ],
            })
        catalog.append({
            "path_id": path_id,
            "title": path["title"],
            "title_ar": path["title_ar"],
            "level": path["level"],
            "description": path["description"],
            "modules": modules,
        })
    return catalog


def grade_assessment(path_id: str, module_id: str, answers: dict[str, int]) -> dict:
    path = _PATHS.get(path_id)
    if path is None or module_id not in path["modules"]:
        raise KeyError("Unknown academy path or module.")
    module = path["modules"][module_id]
    questions = module["questions"]
    questions_by_id = {q["id"]: q for q in questions}
    if set(answers) - set(questions_by_id):
        raise ValueError("The submission contains unknown question identifiers.")
    if any(
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < 0
        or value >= len(questions_by_id[qid]["choices"])
        for qid, value in answers.items()
    ):
        raise ValueError("Each answer must be a valid choice index.")
    correct = 0
    feedback = []
    for question in questions:
        selected = answers.get(question["id"])
        is_correct = selected == question["answer"]
        correct += int(is_correct)
        feedback.append({
            "question_id": question["id"],
            "correct": is_correct,
            "selected_index": selected,
            "correct_index": question["answer"],
            "explanation": question["explanation"],
        })
    total = len(questions)
    score = round((correct / total) * 100)
    return {
        "attempt_id": uuid.uuid4().hex,
        "path_id": path_id,
        "module_id": module_id,
        "graded_at": datetime.now(UTC).isoformat(),
        "correct_answers": correct,
        "total_questions": total,
        "score_percent": score,
        "pass_threshold_percent": 67,
        "passed": score >= 67,
        "feedback": feedback,
        "practical_scenarios": list(module["practical_scenarios"]),
        "assessment_note": "Deterministic rubric-based assessment. The result is not a professional certification.",
    }
