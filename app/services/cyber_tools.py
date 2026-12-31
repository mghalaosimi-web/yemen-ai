from __future__ import annotations

import base64
import hashlib
import json
import math
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any

import httpx

from backend.services.external_research import resolve_and_validate_public_url

_SECURITY_HEADERS_SPEC = [
    {
        'key': 'strict-transport-security',
        'name': 'Strict-Transport-Security (HSTS)',
        'weight': 18,
        'risk': 'يسمح بهجمات خفض البروتوكول (SSL Stripping) واعتراض الجلسات عبر HTTP.',
        'fix': 'Strict-Transport-Security: max-age=31536000; includeSubDomains; preload',
    },
    {
        'key': 'content-security-policy',
        'name': 'Content-Security-Policy (CSP)',
        'weight': 22,
        'risk': 'يرفع خطر تنفيذ سكربتات خبيثة عبر ثغرات XSS وسرقة التوكنز.',
        'fix': "Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'",
    },
    {
        'key': 'x-frame-options',
        'name': 'X-Frame-Options',
        'weight': 15,
        'risk': 'يعرّض الموقع لهجمات Clickjacking عبر تضمينه داخل iframe خبيث.',
        'fix': 'X-Frame-Options: DENY',
    },
    {
        'key': 'x-content-type-options',
        'name': 'X-Content-Type-Options',
        'weight': 15,
        'risk': 'يسمح للمتصفح بتخمين نوع الملف (MIME Sniffing) وتنفيذ ملفات نصية كسكربتات.',
        'fix': 'X-Content-Type-Options: nosniff',
    },
    {
        'key': 'referrer-policy',
        'name': 'Referrer-Policy',
        'weight': 15,
        'risk': 'قد يسرّب روابط حساسة أو رموز جلسة في ترويسة Referer عند الانتقال لمواقع خارجية.',
        'fix': 'Referrer-Policy: strict-origin-when-cross-origin',
    },
    {
        'key': 'permissions-policy',
        'name': 'Permissions-Policy',
        'weight': 15,
        'risk': 'لا يقيّد وصول الصفحات أو الإطارات المضمنة للكاميرا والميكروفون والموقع.',
        'fix': 'Permissions-Policy: camera=(), microphone=(), geolocation=()',
    },
]


def _parse_raw_headers(raw: str) -> dict[str, str]:
    headers: dict[str, str] = {}
    for line in (raw or '').splitlines():
        if ':' not in line:
            continue
        k, v = line.split(':', 1)
        headers[k.strip().lower()] = v.strip()
    return headers


def audit_http_headers(url: str = '', raw_headers: str = '') -> dict[str, Any]:
    target = (url or '').strip()
    headers_map: dict[str, str] = {}
    fetched_status = None
    source_mode = 'raw_headers'

    if target:
        if not target.startswith(('http://', 'https://')):
            target = 'https://' + target
        ok, pinned_ip, err = resolve_and_validate_public_url(target)
        if not ok:
            raise ValueError(err or 'الرابط غير مسموح به أو يشير إلى عنوان داخلي.')
        source_mode = 'live_url'
        with httpx.Client(timeout=8.0, follow_redirects=False) as client:
            resp = client.get(target, headers={'User-Agent': 'YemenAI-CyberAudit/1.0'})
            fetched_status = resp.status_code
            headers_map = {k.lower(): v for k, v in resp.headers.items()}
    elif raw_headers.strip():
        headers_map = _parse_raw_headers(raw_headers)
    else:
        raise ValueError('أدخل رابط موقع عام أو الصق ترويسات HTTP للفحص.')

    present = []
    missing = []
    score = 0
    for spec in _SECURITY_HEADERS_SPEC:
        val = headers_map.get(spec['key'])
        if val:
            score += spec['weight']
            present.append({'header': spec['name'], 'value': val})
        else:
            missing.append({
                'header': spec['name'],
                'risk': spec['risk'],
                'fix': spec['fix'],
            })

    warnings = []
    for leak in ('server', 'x-powered-by', 'x-aspnet-version'):
        if leak in headers_map:
            warnings.append(f'ترويسة {leak} تكشف تفاصيل الخادم: {headers_map[leak]} (يُفضل إخفاؤها).')

    set_cookie = headers_map.get('set-cookie', '')
    if set_cookie:
        low_cookie = set_cookie.lower()
        if 'httponly' not in low_cookie:
            warnings.append('ملف تعريف الارتباط Set-Cookie يفتقد HttpOnly (خطر سرقة الجلسة عبر XSS).')
        if 'secure' not in low_cookie:
            warnings.append('ملف تعريف الارتباط Set-Cookie يفتقد Secure.')
        if 'samesite' not in low_cookie:
            warnings.append('ملف تعريف الارتباط Set-Cookie يفتقد SameSite (خطر CSRF).')

    grade = 'A+' if score >= 95 else 'A' if score >= 85 else 'B' if score >= 70 else 'C' if score >= 50 else 'D' if score >= 30 else 'F'
    return {
        'source_mode': source_mode,
        'target': target or 'Raw Headers',
        'http_status': fetched_status,
        'score': score,
        'grade': grade,
        'present': present,
        'missing': missing,
        'warnings': warnings,
    }


_ATTACK_PATTERNS = [
    {
        'type': 'SQL Injection (SQLi)',
        'mitre': 'T1190 - Exploit Public-Facing Application',
        'severity': 'critical',
        'regex': re.compile(r"(?:union\s+select|or\s+1\s*=\s*1|'\s*or\s*'|--\s*$|sleep\s*\(|benchmark\s*\(|information_schema|xp_cmdshell)", re.I),
        'remediation': 'استخدم Parameterized Queries / Prepared Statements وفعّل قاعدة WAF لحظر أنماط UNION/SLEEP.',
    },
    {
        'type': 'Cross-Site Scripting (XSS)',
        'mitre': 'T1190 - Exploit Public-Facing Application',
        'severity': 'high',
        'regex': re.compile(r'(?:<script|onerror\s*=|onload\s*=|javascript:|document\.cookie|<svg/onload)', re.I),
        'remediation': 'طبّق Output Encoding حسب السياق وفعّل Content-Security-Policy (CSP) وHttpOnly للكوكيز.',
    },
    {
        'type': 'Path Traversal / LFI',
        'mitre': 'T1083 - File and Directory Discovery',
        'severity': 'high',
        'regex': re.compile(r'(?:\.\./|\.\.\\|/etc/passwd|/etc/shadow|win\.ini|boot\.ini)', re.I),
        'remediation': 'تحقق من المسارات عبر allowlist باستخدام Path.resolve() وتأكد من بقائها داخل المجلد المسموح.',
    },
    {
        'type': 'Command Injection',
        'mitre': 'T1059 - Command and Scripting Interpreter',
        'severity': 'critical',
        'regex': re.compile(r'(?:;\s*(?:cat|ls|id|whoami|uname|curl|wget|bash|sh)\b|\|\s*(?:whoami|id|sh|bash)\b|\$\([^)]+\))', re.I),
        'remediation': 'امنع تمرير مدخلات المستخدم إلى shell=True واستخدم استدعاءات مباشرة بقوائم معاملات آمنة.',
    },
    {
        'type': 'Recon / Automated Scanner',
        'mitre': 'T1595 - Active Scanning',
        'severity': 'medium',
        'regex': re.compile(r'(?:sqlmap|nikto|gobuster|dirb|wpscan|acunetix|/\.env|/\.git/config|/wp-login\.php|/phpmyadmin)', re.I),
        'remediation': 'احجب الوصول للملفات المخفية (.env, .git) في Nginx وفعّل Rate Limiting للطلبات المشبوهة.',
    },
    {
        'type': 'Authentication Failure / Brute Force Signal',
        'mitre': 'T1110 - Brute Force',
        'severity': 'medium',
        'regex': re.compile(r'(?:failed password|invalid user|authentication failure|\s401\s|\s403\s)', re.I),
        'remediation': 'فعّل Fail2ban أو قفل الحساب المؤقت مع Rate Limiting والمصادقة الثنائية (MFA).',
    },
]

_IP_RE = re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')


def analyze_security_logs(log_text: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in (log_text or '').splitlines() if ln.strip()]
    if not lines:
        raise ValueError('ألصق سطور السجلات أولاً لتحليلها.')

    findings = []
    ip_counts: Counter[str] = Counter()
    attack_counts: Counter[str] = Counter()
    mitre_refs: set[str] = set()
    remediations: list[str] = []

    for idx, line in enumerate(lines[:1000], start=1):
        ips = _IP_RE.findall(line)
        for pat in _ATTACK_PATTERNS:
            if pat['regex'].search(line):
                attack_counts[pat['type']] += 1
                mitre_refs.add(pat['mitre'])
                if pat['remediation'] not in remediations:
                    remediations.append(pat['remediation'])
                for ip in ips:
                    ip_counts[ip] += 1
                if len(findings) < 40:
                    findings.append({
                        'line_no': idx,
                        'type': pat['type'],
                        'severity': pat['severity'],
                        'mitre': pat['mitre'],
                        'ips': ips[:3],
                        'excerpt': line[:220],
                    })

    top_ips = [{'ip': ip, 'hits': cnt} for ip, cnt in ip_counts.most_common(10)]
    firewall_rules = [f'sudo ufw deny from {item["ip"]} to any' for item in top_ips[:5]]
    incident_candidates = []
    for item in top_ips[:5]:
        inc_hash = hashlib.sha256(f"{item['ip']}:{item['hits']}:{','.join(sorted(mitre_refs))}".encode()).hexdigest()[:12].upper()
        incident_candidates.append({
            'incident_id': f'INC-{inc_hash}',
            'source_ip': item['ip'],
            'hits': item['hits'],
            'mitre_techniques': sorted(mitre_refs),
            'status': 'open_for_review',
        })

    return {
        'lines_analyzed': min(len(lines), 1000),
        'total_alerts': sum(attack_counts.values()),
        'attack_summary': dict(attack_counts),
        'top_attacker_ips': top_ips,
        'mitre_techniques': sorted(mitre_refs),
        'findings': findings,
        'incident_candidates': incident_candidates,
        'remediations': remediations,
        'suggested_firewall_rules': firewall_rules,
    }


def _b64url_decode(segment: str) -> bytes:
    pad = '=' * ((4 - len(segment) % 4) % 4)
    return base64.urlsafe_b64decode(segment + pad)


def inspect_jwt_token(token: str) -> dict[str, Any]:
    raw = (token or '').strip()
    parts = raw.split('.')
    if len(parts) != 3:
        raise ValueError('صيغة JWT غير صالحة (يجب أن تتكون من 3 أجزاء مفصولة بنقطة).')

    try:
        header = json.loads(_b64url_decode(parts[0]).decode('utf-8'))
        payload = json.loads(_b64url_decode(parts[1]).decode('utf-8'))
    except Exception as exc:
        raise ValueError(f'تعذر فك ترميز JWT: {exc}')

    issues = []
    alg = str(header.get('alg', '')).lower()
    if not alg or alg == 'none':
        issues.append({'severity': 'critical', 'issue': 'الخوارزمية alg=none أو مفقودة — تسمح بتزوير التوكن بالكامل!'})
    elif alg in ('hs256', 'hs384', 'hs512'):
        issues.append({'severity': 'info', 'issue': f'الخوارزمية {header.get("alg")} متماثلة: تأكد من أن طول المفتاح السري >= 32 بايت وعشوائي.'})

    exp = payload.get('exp')
    if exp is None:
        issues.append({'severity': 'high', 'issue': 'التوكن لا يحتوي على حقل انتهاء الصلاحية (exp)، مما يجعله صالحاً للأبد.'})
    else:
        try:
            exp_dt = datetime.fromtimestamp(float(exp), tz=timezone.utc)
            if exp_dt < datetime.now(timezone.utc):
                issues.append({'severity': 'medium', 'issue': f'التوكن منتهي الصلاحية منذ {exp_dt.isoformat()}.'})
        except Exception:
            issues.append({'severity': 'medium', 'issue': 'قيمة exp غير صالحة.'})

    if 'iss' not in payload or 'aud' not in payload:
        issues.append({'severity': 'low', 'issue': 'يُفضل التحقق من iss و aud لمنع إعادة استخدام التوكن بين خدمات مختلفة.'})

    sensitive_keys = [k for k in payload.keys() if any(s in str(k).lower() for s in ('pass', 'secret', 'pin', 'ssn', 'cvv'))]
    if sensitive_keys:
        issues.append({'severity': 'high', 'issue': f'حقول حساسة داخل الـ Payload المكشوف (Base64 فقط وليس مشفراً): {", ".join(sensitive_keys)}'})

    return {
        'header': header,
        'payload': payload,
        'signature_present': bool(parts[2]),
        'issues': issues,
        'secure_note': 'تذكير تعليمي: محتوى JWT مرمّز بـ Base64URL وليس مشفراً؛ لا تضع فيه أسراراً وتحقق دائماً من التوقيع والـ alg في الخادم.',
    }


def evaluate_password_security(password: str) -> dict[str, Any]:
    pwd = password or ''
    if not pwd:
        raise ValueError('أدخل كلمة مرور أو نصاً لاختباره.')
    pool = 0
    classes = []
    if any(c.islower() for c in pwd):
        pool += 26; classes.append('أحرف صغيرة')
    if any(c.isupper() for c in pwd):
        pool += 26; classes.append('أحرف كبيرة')
    if any(c.isdigit() for c in pwd):
        pool += 10; classes.append('أرقام')
    if any(not c.isalnum() for c in pwd):
        pool += 32; classes.append('رموز خاصة')

    entropy_bits = round(len(pwd) * math.log2(max(pool, 1)), 2)
    weak_patterns = []
    low = pwd.lower()
    if len(pwd) < 12:
        weak_patterns.append('الطول أقل من 12 محرفاً.')
    if any(seq in low for seq in ('1234', 'abcd', 'qwerty', 'password', 'admin')):
        weak_patterns.append('تحتوي على نمط شائع يسهل تخمينه في قوائم الكلمات (Wordlists).')

    strength = 'قوية جداً' if entropy_bits >= 70 and not weak_patterns else 'جيدة' if entropy_bits >= 50 else 'متوسطة' if entropy_bits >= 35 else 'ضعيفة'
    sha256_hex = hashlib.sha256(pwd.encode('utf-8')).hexdigest()

    return {
        'length': len(pwd),
        'classes': classes,
        'entropy_bits': entropy_bits,
        'strength': strength,
        'warnings': weak_patterns,
        'sha256_demo': sha256_hex,
        'guidance': 'لا تخزّن كلمات المرور بـ SHA-256 أو MD5 لأنها سريعة جداً أمام هجمات GPU؛ استخدم Argon2id أو bcrypt مع Salt عشوائي.',
    }


_CYBER_FRAMEWORKS_KB = [
    {
        'keywords': ('sql', 'sqli', 'injection', 'حقن'),
        'title': 'OWASP A03:2021 & MITRE T1190 — SQL Injection',
        'text': (
            'آلية الهجوم: دمج مدخلات المستخدم مباشرة في استعلام SQL يسمح بتغيير بنية الاستعلام.\n'
            'الكشف (Blue Team): مراقبة أخطاء قواعد البيانات (500)، أنماط UNION/OR 1=1/SLEEP في سجلات الويب.\n'
            'الإصلاح الحقيقي: استخدام Parameterized Queries (مثل cursor.execute("SELECT ... WHERE id = ?", (uid,))).'
        ),
    },
    {
        'keywords': ('xss', 'script', 'csp', 'cookie', 'سكربت'),
        'title': 'OWASP A03:2021 — Cross-Site Scripting (XSS)',
        'text': (
            'آلية الهجوم: حقن JavaScript غير موثوق داخل الصفحة لتنفيذه في متصفح الضحية وسرقة الجلسات.\n'
            'الحماية المتعددة الطبقات: 1) ترميز المخرجات (textContent بدل innerHTML) 2) تفعيل CSP صارم 3) وسم الكوكيز بـ HttpOnly وSameSite.'
        ),
    },
    {
        'keywords': ('nmap', 'port', 'scan', 'network', 'wireshark', 'شبكة', 'منافذ'),
        'title': 'MITRE T1046 / T1595 — Network Service Scanning & Traffic Analysis',
        'text': (
            'الفحص الدفاعي المشروع: nmap -sV -sC -Pn <lab-ip> لاكتشاف الخدمات المفتوحة وتقليل سطح الهجوم.\n'
            'الكشف في SOC: رصد SYN flood أو محاولات اتصال متتالية على عشرات المنافذ من نفس الـ IP في زمن قصير.'
        ),
    },
    {
        'keywords': ('jwt', 'auth', 'token', 'session', 'مصادقة', 'توكن'),
        'title': 'OWASP A07:2021 — Identification & Authentication Failures (JWT)',
        'text': (
            'ثغرات شائعة: قبول alg=none، مفاتيح HMAC ضعيفة، غياب exp، أو إبطال غير مكتمل عند تسجيل الخروج.\n'
            'الإصلاح: تثبيت قائمة الخوارزميات المسموحة (algorithms=["HS256"])، التحقق من exp/jti، وحفظ التوكن في HttpOnly Cookie.'
        ),
    },
    {
        'keywords': ('linux', 'suid', 'sudo', 'hardening', 'ssh', 'تحصين'),
        'title': 'MITRE T1548 — Linux Privilege Escalation & Hardening',
        'text': (
            'فحص الصلاحيات: find / -perm -4000 2>/dev/null و sudo -l لمراجعة الثنائيات الخطرة.\n'
            'التحصين: تعطيل PermitRootLogin في SSH، الاعتماد على مفاتيح Ed25519، تفعيل UFW وFail2ban، ومراقبة /var/log/auth.log.'
        ),
    },
]

_CVE_RE = re.compile(r'\bCVE-\d{4}-\d{4,7}\b', re.I)


def analyze_python_sast_snippet(source: str, filename: str = 'snippet.py') -> dict[str, Any]:
    """Run AST-only SAST checks on user-supplied Python source without importing or executing it."""
    code = (source or '').strip()
    if not code:
        raise ValueError('أدخل كود Python أولاً لفحصه ساكناً.')
    from cyber_executor.cases.python_sast.analyze_source import analyze_source

    try:
        return analyze_source(code, filename=filename.strip() or 'snippet.py')
    except SyntaxError as exc:
        raise ValueError(f'خطأ في صياغة Python عند السطر {exc.lineno}: {exc.msg}') from exc


_KNOWN_RISKY_PACKAGES: dict[str, str] = {
    'pyyaml': 'استخدم yaml.safe_load دائماً وتجنب الإصدارات القديمة < 5.4.',
    'pickle5': 'تجنب فك تسلسل بيانات غير موثوقة عبر pickle.',
    'pycrypto': 'مكتبة مهجورة وبها ثغرات؛ استبدلها بـ cryptography.',
    'urllib3': 'تأكد من التحديث إلى >= 2.2.2 لتلافي ثغرات إعادة التوجيه وTLS.',
    'requests': 'تأكد من التحديث إلى >= 2.32.2 وتفعيل verify=True.',
    'pillow': 'تأكد من التحديث إلى >= 10.3.0 لتلافي ثغرات معالجة الصور.',
    'fastapi': 'تأكد من التحديث إلى >= 0.115.0.',
    'jinja2': 'تأكد من التحديث إلى >= 3.1.4 وتفعيل autoescape.',
}


def audit_requirements_manifest(requirements_text: str) -> dict[str, Any]:
    """Analyze a requirements.txt manifest for unpinned dependencies and risky packages."""
    raw = (requirements_text or '').strip()
    if not raw:
        raise ValueError('ألصق محتوى requirements.txt أولاً.')

    packages = []
    findings = []
    pinned_count = 0
    unpinned_count = 0

    for line_no, raw_line in enumerate(raw.splitlines()[:500], start=1):
        line = raw_line.split('#', 1)[0].strip()
        if not line or line.startswith(('-', '--')):
            continue
        match = re.match(r'^([A-Za-z0-9_.\-]+)(?:\[[^\]]+\])?\s*(.*)$', line)
        if not match:
            continue
        pkg = match.group(1)
        spec = match.group(2).strip()
        is_pinned = '==' in spec
        if is_pinned:
            pinned_count += 1
        else:
            unpinned_count += 1
            findings.append({
                'line': line_no,
                'package': pkg,
                'spec': spec or '(unbounded)',
                'severity': 'medium',
                'issue': 'الحزمة غير مثبتة بإصدار محدد (==) مما يعرض البناء لتغييرات غير متوقعة.',
                'remediation': f'ثبّت الإصدار عبر {pkg}==<version> وافحصه باستخدام pip-audit.',
            })
        low_pkg = pkg.lower()
        if low_pkg in _KNOWN_RISKY_PACKAGES:
            findings.append({
                'line': line_no,
                'package': pkg,
                'spec': spec or '(unbounded)',
                'severity': 'high' if low_pkg == 'pycrypto' else 'info',
                'issue': _KNOWN_RISKY_PACKAGES[low_pkg],
                'remediation': f'راجع {pkg} في قاعدة NVD/OSV وحدثه لأحدث إصدار آمن.',
            })
        packages.append({'line': line_no, 'package': pkg, 'spec': spec, 'pinned': is_pinned})

    return {
        'total_packages': len(packages),
        'pinned_count': pinned_count,
        'unpinned_count': unpinned_count,
        'findings_count': len(findings),
        'findings': findings,
        'packages': packages,
        'recommendation': 'شغّل `pip-audit -r requirements.txt` في بيئة معزولة أو CI للتحقق من أحدث نشرات CVE/OSV.',
    }


def audit_iac_manifest(content: str, filename: str = 'Dockerfile') -> dict[str, Any]:
    """Static security review of Dockerfile, docker-compose.yml, or .env manifests."""
    raw = (content or '').strip()
    if not raw:
        raise ValueError('ألصق محتوى Dockerfile أو docker-compose.yml أو ملف البيئة للفحص.')

    fname = (filename or 'Dockerfile').strip()
    lines = raw.splitlines()[:800]
    findings = []
    has_non_root_user = False

    for line_no, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        low = stripped.lower()

        if re.match(r'^from\s+\S+:latest\b', low):
            findings.append({
                'line': line_no,
                'rule_id': 'IAC001',
                'severity': 'medium',
                'issue': 'استخدام الوسم :latest في صورة الأساس يجعل البناء غير حتمي.',
                'remediation': 'ثبّت إصدار الصورة أو بصمة SHA-256.',
            })
        if re.match(r'^user\s+(root|0)\b', low):
            findings.append({
                'line': line_no,
                'rule_id': 'IAC002',
                'severity': 'high',
                'issue': 'تشغيل الحاوية بصلاحيات root يرفع أثر أي اختراق.',
                'remediation': 'أنشئ مستخدماً غير جذري واستخدم USER appuser.',
            })
        elif re.match(r'^user\s+\S+', low):
            has_non_root_user = True

        if 'privileged: true' in low:
            findings.append({
                'line': line_no,
                'rule_id': 'IAC003',
                'severity': 'critical',
                'issue': 'تفعيل privileged: true يمنح الحاوية صلاحيات شبه كاملة على المضيف.',
                'remediation': 'أزل privileged: true واستخدم cap_drop: [ALL].',
            })
        if 'network_mode: host' in low:
            findings.append({
                'line': line_no,
                'rule_id': 'IAC004',
                'severity': 'high',
                'issue': 'استخدام network_mode: host يكسر عزل الشبكة للحاوية.',
                'remediation': 'استخدم شبكة Docker داخلية معزولة.',
            })
        if '0.0.0.0:' in stripped:
            findings.append({
                'line': line_no,
                'rule_id': 'IAC005',
                'severity': 'medium',
                'issue': 'ربط المنفذ على 0.0.0.0 يعرّض الخدمة لجميع واجهات الشبكة.',
                'remediation': 'اربط المنافذ المحلية بـ 127.0.0.1 فقط عند التطوير.',
            })
        if re.search(r'(?i)(?:password|secret|api_key|token)\s*[:=]\s*["\']?[A-Za-z0-9._\-]{6,}', stripped):
            if not any(placeholder in low for placeholder in ('changeme', 'example', '${', '<', 'redacted')):
                findings.append({
                    'line': line_no,
                    'rule_id': 'IAC006',
                    'severity': 'high',
                    'issue': 'احتمال وجود سر أو كلمة مرور مضمنة داخل ملف التهيئة.',
                    'remediation': 'انقل الأسرار إلى متغيرات بيئة آمنة أو Secret Manager.',
                })

    if 'dockerfile' in fname.lower() and any(ln.strip().lower().startswith('from ') for ln in lines) and not has_non_root_user:
        findings.append({
            'line': 1,
            'rule_id': 'IAC007',
            'severity': 'medium',
            'issue': 'ملف Dockerfile لا يحدد مستخدماً غير جذري (USER).',
            'remediation': 'أضف USER غير جذري قبل CMD/ENTRYPOINT.',
        })

    return {
        'filename': fname,
        'lines_scanned': len(lines),
        'findings_count': len(findings),
        'findings': findings,
        'execution': 'static IaC manifest review only; no container or command was executed',
    }


def fetch_live_cve_and_attack_context(query: str) -> list[dict[str, str]]:
    """Fetch real CVE details from NVD API + CISA KEV + structured MITRE/OWASP playbooks."""
    from app.services.cyber_threat_intel import search_threat_intel

    q = (query or '').strip()
    results: list[dict[str, str]] = []
    if q:
        try:
            intel = search_threat_intel(q)
            for cve in intel.get('cves', []):
                cvss = f"CVSS {cve['cvss_score']} ({cve['cvss_severity']})".strip() if cve.get('cvss_score') is not None else ''
                results.append({
                    'kind': 'nvd_cve',
                    'title': f"NVD Live: {cve['cve_id']} {cvss}".strip(),
                    'text': cve.get('description', '')[:1200],
                    'url': cve.get('url', ''),
                })
            for kev in intel.get('cisa_kev', []):
                results.append({
                    'kind': 'cisa_kev',
                    'title': f"CISA KEV: {kev['cve_id']} — {kev['name']}",
                    'text': f"{kev['description']}\nRequired action: {kev['required_action']} (Due: {kev['due_date']})",
                    'url': kev.get('source_url', ''),
                })
            for mitre in intel.get('mitre_attack', [])[:2]:
                results.append({
                    'kind': 'mitre_attack',
                    'title': f"MITRE {mitre['id']}: {mitre['name']}",
                    'text': f"{mitre['description_ar']}\nDetection: {mitre['detection']}",
                    'url': mitre.get('url', ''),
                })
            for owasp in intel.get('owasp_top10', [])[:2]:
                results.append({
                    'kind': 'owasp_top10',
                    'title': f"OWASP {owasp['id']}: {owasp['name']}",
                    'text': f"{owasp['summary_ar']}\nRemediation: {owasp['remediation']}",
                    'url': owasp.get('url', ''),
                })
        except Exception:
            pass

    q_low = q.lower()
    for item in _CYBER_FRAMEWORKS_KB:
        if any(kw in q_low for kw in item['keywords']):
            results.append({
                'kind': 'framework',
                'title': item['title'],
                'text': item['text'],
                'url': 'https://owasp.org/Top10/',
            })

    return results[:6]
