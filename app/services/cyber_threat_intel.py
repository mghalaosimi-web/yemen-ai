"""Threat Intelligence adapters: NVD CVE 2.0, CISA KEV, MITRE ATT&CK, and OWASP Top 10."""
from __future__ import annotations

import re
import time
from datetime import UTC, datetime
from typing import Any

import httpx

_CVE_RE = re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.I)
_MITRE_RE = re.compile(r"\bT\d{4}(?:\.\d{3})?\b", re.I)
_OWASP_RE = re.compile(r"\bA(?:0[1-9]|10)(?::2021)?\b", re.I)

_CACHE_TTL_SECONDS = 900
_CVE_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_KEV_CACHE: dict[str, Any] = {"fetched_at": 0.0, "timestamp": "", "by_cve": {}}

# Curated offline CISA KEV subset so KEV enrichment works even in air-gapped CI/labs.
_OFFLINE_KEV: dict[str, dict[str, str]] = {
    "CVE-2024-3094": {
        "cveID": "CVE-2024-3094",
        "vendorProject": "Tukaani",
        "product": "XZ Utils",
        "vulnerabilityName": "XZ Utils Backdoor (liblzma)",
        "dateAdded": "2024-03-29",
        "dueDate": "2024-04-19",
        "shortDescription": "Malicious backdoor in XZ Utils 5.6.0/5.6.1 enabling unauthorized SSH access.",
        "requiredAction": "Downgrade to an uncompromised version such as 5.4.x and audit SSH exposure.",
    },
    "CVE-2021-44228": {
        "cveID": "CVE-2021-44228",
        "vendorProject": "Apache",
        "product": "Log4j2",
        "vulnerabilityName": "Apache Log4j2 Remote Code Execution (Log4Shell)",
        "dateAdded": "2021-12-10",
        "dueDate": "2021-12-24",
        "shortDescription": "JNDI lookup injection in Log4j2 allows unauthenticated remote code execution.",
        "requiredAction": "Upgrade to Log4j 2.17.1+ and restrict outbound LDAP/RMI egress.",
    },
    "CVE-2023-44487": {
        "cveID": "CVE-2023-44487",
        "vendorProject": "IETF",
        "product": "HTTP/2 Protocol",
        "vulnerabilityName": "HTTP/2 Rapid Reset Denial of Service",
        "dateAdded": "2023-10-10",
        "dueDate": "2023-10-31",
        "shortDescription": "Stream cancellation abuse causes server resource exhaustion.",
        "requiredAction": "Apply vendor patches and enforce concurrent HTTP/2 stream limits.",
    },
    "CVE-2024-6387": {
        "cveID": "CVE-2024-6387",
        "vendorProject": "OpenSSH",
        "product": "OpenSSH Server",
        "vulnerabilityName": "regreSSHion Signal Handler Race Condition",
        "dateAdded": "2024-07-01",
        "dueDate": "2024-07-22",
        "shortDescription": "Unauthenticated remote code execution race condition in glibc-based OpenSSH sshd.",
        "requiredAction": "Upgrade OpenSSH to 9.8p1+ or set LoginGraceTime=0 as temporary mitigation.",
    },
}

MITRE_ATTACK_CATALOG: dict[str, dict[str, Any]] = {
    "T1190": {
        "id": "T1190",
        "name": "Exploit Public-Facing Application",
        "name_ar": "استغلال تطبيقات الويب المكشوفة للجمهور",
        "tactic": "Initial Access",
        "description": "Adversaries exploit weaknesses in Internet-facing applications (SQLi, RCE, deserialization, SSRF).",
        "description_ar": "استغلال ثغرات في التطبيقات المنشورة على الإنترنت مثل حقن SQL أو تنفيذ الأوامر عن بُعد.",
        "detection": "Correlate WAF/HTTP 5xx spikes, anomalous payloads (UNION SELECT, JNDI), and unexpected child processes.",
        "mitigation": "Apply timely patching, parameterized queries, strict input validation, and WAF rules.",
        "url": "https://attack.mitre.org/techniques/T1190/",
    },
    "T1110": {
        "id": "T1110",
        "name": "Brute Force",
        "name_ar": "هجوم التخمين والقوة الغاشمة",
        "tactic": "Credential Access",
        "description": "Repeated authentication attempts to guess passwords or credentials.",
        "description_ar": "محاولات تسجيل دخول متكررة لتخمين كلمات المرور أو المفاتيح.",
        "detection": "Track bursts of failed logins (401/Failed password) per source IP and username followed by success.",
        "mitigation": "Enforce MFA, rate limiting, account lockout, and key-based SSH authentication.",
        "url": "https://attack.mitre.org/techniques/T1110/",
    },
    "T1059": {
        "id": "T1059",
        "name": "Command and Scripting Interpreter",
        "name_ar": "تنفيذ الأوامر ومفسرات السكربتات",
        "tactic": "Execution",
        "description": "Abuse of shells, Python, PowerShell, or OS command interpreters to execute payloads.",
        "description_ar": "استخدام مفسرات الأوامر مثل bash أو Python أو PowerShell لتنفيذ أوامر خبيثة.",
        "detection": "Monitor web/app parent processes spawning sh/bash/curl/python and command-line arguments.",
        "mitigation": "Avoid shell=True, enforce allowlisted executables, and restrict container capabilities.",
        "url": "https://attack.mitre.org/techniques/T1059/",
    },
    "T1078": {
        "id": "T1078",
        "name": "Valid Accounts",
        "name_ar": "استخدام حسابات صالحة",
        "tactic": "Defense Evasion / Persistence",
        "description": "Using compromised or default valid credentials to access systems.",
        "description_ar": "استخدام بيانات اعتماد صالحة مسروقة أو افتراضية للوصول إلى الأنظمة.",
        "detection": "Inspect logins from unusual IPs/hours or logins immediately following brute-force bursts.",
        "mitigation": "Rotate credentials, enforce MFA, and apply least-privilege RBAC.",
        "url": "https://attack.mitre.org/techniques/T1078/",
    },
    "T1083": {
        "id": "T1083",
        "name": "File and Directory Discovery",
        "name_ar": "استكشاف الملفات والمجلدات",
        "tactic": "Discovery",
        "description": "Enumerating filesystem paths or exploiting path traversal (../) to read sensitive files.",
        "description_ar": "محاولة استكشاف الملفات الحساسة أو استغلال ثغرات اجتياز المسار.",
        "detection": "Alert on ../ sequences, /etc/passwd probes, or anomalous directory enumeration.",
        "mitigation": "Canonicalize paths with Path.resolve(), enforce allowlisted root directories, and least privilege.",
        "url": "https://attack.mitre.org/techniques/T1083/",
    },
    "T1548": {
        "id": "T1548",
        "name": "Abuse Elevation Control Mechanism",
        "name_ar": "إساءة استخدام آليات رفع الصلاحيات",
        "tactic": "Privilege Escalation",
        "description": "Exploiting misconfigured sudo rules, SUID binaries, or token privileges.",
        "description_ar": "استغلال أخطاء إعدادات sudo أو ملفات SUID لرفع الصلاحيات.",
        "detection": "Audit sudo logs, SUID binary changes, and unexpected root child processes.",
        "mitigation": "Minimize SUID binaries, restrict sudoers, and run services as non-root.",
        "url": "https://attack.mitre.org/techniques/T1548/",
    },
    "T1046": {
        "id": "T1046",
        "name": "Network Service Discovery",
        "name_ar": "اكتشاف خدمات الشبكة والمنافذ",
        "tactic": "Discovery",
        "description": "Scanning ports and services to map exposed attack surface.",
        "description_ar": "فحص المنافذ والخدمات المكشوفة على الشبكة لتحديد نقاط الدخول.",
        "detection": "Detect sequential port probes and SYN scan bursts from single sources.",
        "mitigation": "Segment internal networks, close unused ports, and apply host firewalls.",
        "url": "https://attack.mitre.org/techniques/T1046/",
    },
    "T1595": {
        "id": "T1595",
        "name": "Active Scanning",
        "name_ar": "الفحص النشط والاستطلاع",
        "tactic": "Reconnaissance",
        "description": "Automated vulnerability and directory scanning against public endpoints.",
        "description_ar": "استخدام أدوات مسح آلية لاكتشاف المسارات المخفية أو الثغرات.",
        "detection": "Identify scanner User-Agents and high-rate 404 probes for /.env, /.git, /wp-login.php.",
        "mitigation": "Block hidden metadata files at the reverse proxy and apply rate limiting.",
        "url": "https://attack.mitre.org/techniques/T1595/",
    },
}

OWASP_TOP10_2021: dict[str, dict[str, str]] = {
    "A01": {
        "id": "A01:2021",
        "name": "Broken Access Control",
        "name_ar": "كسر التحكم بالوصول (IDOR / الصلاحيات)",
        "summary_ar": "فشل التحقق من ملكية المورد أو صلاحية المستخدم في الخادم (مثل IDOR أو تجاوز المسارات الإدارية).",
        "remediation": "Enforce server-side per-user ownership and RBAC checks on every endpoint.",
        "url": "https://owasp.org/Top10/A01_2021-Broken_Access_Control/",
    },
    "A02": {
        "id": "A02:2021",
        "name": "Cryptographic Failures",
        "name_ar": "إخفاقات التشفير وحماية البيانات",
        "summary_ar": "استخدام خوارزميات ضعيفة مثل MD5/SHA1 لكلمات المرور أو تعطيل التحقق من شهادات TLS.",
        "remediation": "Use TLS everywhere, Argon2id/bcrypt for passwords, and AES-GCM/SHA-256 appropriately.",
        "url": "https://owasp.org/Top10/A02_2021-Cryptographic_Failures/",
    },
    "A03": {
        "id": "A03:2021",
        "name": "Injection",
        "name_ar": "ثغرات الحقن (SQLi / XSS / Command Injection)",
        "summary_ar": "تمرير مدخلات غير موثوقة مباشرة إلى مفسرات SQL أو HTML أو أوامر النظام.",
        "remediation": "Use parameterized queries, context-aware output encoding, and shell=False argument lists.",
        "url": "https://owasp.org/Top10/A03_2021-Injection/",
    },
    "A05": {
        "id": "A05:2021",
        "name": "Security Misconfiguration",
        "name_ar": "سوء التهيئة الأمنية",
        "summary_ar": "نقص ترويسات الأمان (CSP/HSTS)، تفعيل وضع Debug، أو كلمات مرور افتراضية.",
        "remediation": "Harden defaults, disable debug in production, and enforce security headers.",
        "url": "https://owasp.org/Top10/A05_2021-Security_Misconfiguration/",
    },
    "A06": {
        "id": "A06:2021",
        "name": "Vulnerable and Outdated Components",
        "name_ar": "المكونات والاعتماديات الضعيفة أو القديمة",
        "summary_ar": "استخدام مكتبات تحتوي على ثغرات معروفة (CVE) دون تدقيق أو تحديث.",
        "remediation": "Pin dependencies, run pip-audit/OSV-Scanner in CI, and patch promptly.",
        "url": "https://owasp.org/Top10/A06_2021-Vulnerable_and_Outdated_Components/",
    },
    "A07": {
        "id": "A07:2021",
        "name": "Identification and Authentication Failures",
        "name_ar": "إخفاقات المصادقة وإدارة الجلسات",
        "summary_ar": "قبول JWT بدون توقيع (alg=none)، غياب انتهاء الصلاحية، أو غياب الحماية من التخمين.",
        "remediation": "Enforce strong JWT algorithm allowlists, exp claims, MFA, and rate limiting.",
        "url": "https://owasp.org/Top10/A07_2021-Identification_and_Authentication_Failures/",
    },
    "A08": {
        "id": "A08:2021",
        "name": "Software and Data Integrity Failures",
        "name_ar": "إخفاقات سلامة البرمجيات والبيانات",
        "summary_ar": "فك تسلسل بيانات غير موثوقة (pickle/yaml.load) أو غياب التحقق من سلامة الحزم والتقارير.",
        "remediation": "Use JSON/yaml.safe_load, verify SHA-256 digests, and pin CI actions by SHA.",
        "url": "https://owasp.org/Top10/A08_2021-Software_and_Data_Integrity_Failures/",
    },
    "A09": {
        "id": "A09:2021",
        "name": "Security Logging and Monitoring Failures",
        "name_ar": "قصور التسجيل والمراقبة الأمنية",
        "summary_ar": "عدم تسجيل محاولات الدخول الفاشلة أو غياب ربط الأحداث والتنبيهات في SOC.",
        "remediation": "Log security events with UTC timestamps, correlate anomalies, and preserve evidence.",
        "url": "https://owasp.org/Top10/A09_2021-Security_Logging_and_Monitoring_Failures/",
    },
    "A10": {
        "id": "A10:2021",
        "name": "Server-Side Request Forgery (SSRF)",
        "name_ar": "تزوير الطلبات من جهة الخادم (SSRF)",
        "summary_ar": "إجبار الخادم على إرسال طلبات إلى شبكات داخلية أو خدمات metadata.",
        "remediation": "Validate public DNS/IPs before outbound requests and block loopback/private ranges.",
        "url": "https://owasp.org/Top10/A10_2021-Server-Side_Request_Forgery_%28SSRF%29/",
    },
}


def lookup_cisa_kev(cve_id: str) -> dict[str, Any] | None:
    """Look up a CVE in CISA KEV (cached live feed with offline fallback)."""
    normalized = cve_id.strip().upper()
    now = time.monotonic()
    if now - _KEV_CACHE["fetched_at"] > _CACHE_TTL_SECONDS:
        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.get(
                    "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json",
                    headers={"User-Agent": "YemenAI-ThreatIntel/1.0"},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    vulns = data.get("vulnerabilities") or []
                    _KEV_CACHE["by_cve"] = {
                        str(v.get("cveID", "")).upper(): v
                        for v in vulns
                        if isinstance(v, dict) and v.get("cveID")
                    }
                    _KEV_CACHE["fetched_at"] = now
                    _KEV_CACHE["timestamp"] = datetime.now(UTC).isoformat()
        except Exception:
            _KEV_CACHE["fetched_at"] = now - (_CACHE_TTL_SECONDS - 60)

    entry = _KEV_CACHE["by_cve"].get(normalized) or _OFFLINE_KEV.get(normalized)
    if not entry:
        return None
    return {
        "cve_id": normalized,
        "in_cisa_kev": True,
        "vendor": entry.get("vendorProject", ""),
        "product": entry.get("product", ""),
        "name": entry.get("vulnerabilityName", ""),
        "date_added": entry.get("dateAdded", ""),
        "due_date": entry.get("dueDate", ""),
        "description": entry.get("shortDescription", ""),
        "required_action": entry.get("requiredAction", ""),
        "source_url": "https://www.cisa.gov/known-exploited-vulnerabilities-catalog",
    }


def lookup_nvd_cve(cve_id: str) -> dict[str, Any] | None:
    """Query NVD CVE 2.0 API with short TTL cache and canonical provenance."""
    normalized = cve_id.strip().upper()
    now = time.monotonic()
    cached = _CVE_CACHE.get(normalized)
    if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
        return cached[1]

    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(
                "https://services.nvd.nist.gov/rest/json/cves/2.0",
                params={"cveId": normalized},
                headers={"User-Agent": "YemenAI-ThreatIntel/1.0"},
            )
            if resp.status_code != 200:
                return None
            vulns = resp.json().get("vulnerabilities") or []
            if not vulns:
                return None
            cve_obj = vulns[0].get("cve", {})
            descs = cve_obj.get("descriptions") or []
            desc_en = next((d.get("value") for d in descs if d.get("lang") == "en"), "")
            metrics = cve_obj.get("metrics", {})
            cvss_score = None
            cvss_severity = ""
            cvss_vector = ""
            for key in ("cvssMetricV31", "cvssMetricV30", "cvssMetricV2"):
                if metrics.get(key):
                    m0 = metrics[key][0].get("cvssData", {})
                    cvss_score = m0.get("baseScore")
                    cvss_severity = str(m0.get("baseSeverity") or "")
                    cvss_vector = str(m0.get("vectorString") or "")
                    break
            cwes = []
            for weak in cve_obj.get("weaknesses") or []:
                for d in weak.get("description") or []:
                    val = d.get("value")
                    if val and val not in cwes:
                        cwes.append(val)
            record = {
                "cve_id": normalized,
                "description": desc_en[:1400],
                "cvss_score": cvss_score,
                "cvss_severity": cvss_severity,
                "cvss_vector": cvss_vector,
                "cwes": cwes[:5],
                "published": cve_obj.get("published", ""),
                "fetched_at": datetime.now(UTC).isoformat(),
                "url": f"https://nvd.nist.gov/vuln/detail/{normalized}",
            }
            _CVE_CACHE[normalized] = (now, record)
            return record
    except Exception:
        return None


def search_threat_intel(query: str) -> dict[str, Any]:
    """Unified threat-intel lookup across NVD CVE, CISA KEV, MITRE ATT&CK, and OWASP Top 10."""
    q = (query or "").strip()
    if not q:
        raise ValueError("أدخل رقم CVE أو تقنية MITRE (مثل T1190) أو تصنيف OWASP (مثل A03).")

    q_low = q.lower()
    cve_matches = sorted({c.upper() for c in _CVE_RE.findall(q)})
    mitre_matches = sorted({m.upper().split(".")[0] for m in _MITRE_RE.findall(q)})
    owasp_matches = sorted({o.upper().split(":")[0] for o in _OWASP_RE.findall(q)})

    cves = []
    kev_hits = []
    for cve_id in cve_matches[:3]:
        nvd = lookup_nvd_cve(cve_id)
        kev = lookup_cisa_kev(cve_id)
        if nvd:
            cves.append(nvd)
        if kev:
            kev_hits.append(kev)

    mitre_items = []
    for tid, item in MITRE_ATTACK_CATALOG.items():
        if (
            tid in mitre_matches
            or tid.lower() in q_low
            or item["name"].lower() in q_low
            or any(word in item["description"].lower() or word in item["name_ar"].lower() for word in q_low.split() if len(word) >= 3)
        ):
            mitre_items.append(item)

    owasp_items = []
    for oid, item in OWASP_TOP10_2021.items():
        if (
            oid in owasp_matches
            or oid.lower() in q_low
            or item["name"].lower() in q_low
            or any(word in item["summary_ar"].lower() or word in item["name"].lower() for word in q_low.split() if len(word) >= 3)
        ):
            owasp_items.append(item)

    return {
        "query": q,
        "queried_at_utc": datetime.now(UTC).isoformat(),
        "cves": cves,
        "cisa_kev": kev_hits,
        "mitre_attack": mitre_items[:6],
        "owasp_top10": owasp_items[:6],
        "sources": [
            "https://services.nvd.nist.gov/rest/json/cves/2.0",
            "https://www.cisa.gov/known-exploited-vulnerabilities-catalog",
            "https://attack.mitre.org/",
            "https://owasp.org/Top10/",
        ],
        "note": "Published severity (CVSS/KEV) is distinct from local Yemen AI contextual prioritization.",
    }
