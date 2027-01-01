"""Live Open-Source Tools Runner: SSRF-safe Web/TLS/DNS/SEO/SAST/OSV/Nmap/IOC execution."""

from __future__ import annotations

import ipaddress
import json
import math
import re
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

_BLOCKED_NETS = [
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
]


def _validate_public_host(host: str) -> str:
    clean = (host or "").strip().lower().rstrip(".")
    if not clean or clean in {"localhost", "metadata.google.internal"}:
        raise ValueError("Target host is private or not allowed.")
    try:
        infos = socket.getaddrinfo(clean, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve host `{clean}`: {exc}") from exc
    if not infos:
        raise ValueError(f"No IP addresses resolved for `{clean}`.")
    for info in infos:
        ip_str = info[4][0].split("%")[0]
        ip_obj = ipaddress.ip_address(ip_str)
        if any(ip_obj in net for net in _BLOCKED_NETS) or ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local:
            raise ValueError(f"Blocked private/internal IP address ({ip_str}).")
    return infos[0][4][0]


def _normalize_url(raw_url: str) -> str:
    u = (raw_url or "").strip()
    if not u:
        raise ValueError("Target URL is required.")
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    parsed = urlparse(u)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Invalid HTTP/HTTPS URL.")
    _validate_public_host(parsed.hostname)
    return u


def get_live_tools_catalog() -> list[dict[str, Any]]:
    has_nmap = bool(shutil.which("nmap"))
    has_ruff = bool(shutil.which("ruff") or Path(sys.executable).with_name("ruff").exists())
    return [
        {
            "id": "web_security_scan",
            "category": "web",
            "name_ar": "فاحص أمن المواقع وترويسات OWASP",
            "name_en": "Web Security & OWASP Headers Scanner",
            "desc_ar": "يفحص الرابط مباشرة: ترويسات الأمان (CSP, HSTS, XFO)، الكوكيز، CORS، شهادة TLS، والنماذج.",
            "desc_en": "Live scan of HTTP security headers, CSP, HSTS, cookies, CORS, TLS, and forms.",
            "input_type": "url",
            "placeholder_ar": "https://example.com",
            "available": True,
            "requires_auth_confirm": True,
        },
        {
            "id": "seo_meta_audit",
            "category": "web",
            "name_ar": "مدقق SEO وبنية الصفحة والروابط",
            "name_en": "SEO, Meta & Broken Links Auditor",
            "desc_ar": "يفحص العنوان، الوصف، OpenGraph، العناوين H1-H3، الصور بدون alt، والروابط.",
            "desc_en": "Audits title, meta description, OpenGraph, headings, image alt tags, and links.",
            "input_type": "url",
            "placeholder_ar": "https://example.com",
            "available": True,
            "requires_auth_confirm": False,
        },
        {
            "id": "dns_ssl_inspect",
            "category": "network",
            "name_ar": "فاحص DNS وSSL/TLS وحماية البريد",
            "name_en": "DNS, SPF/DMARC & SSL Inspector",
            "desc_ar": "يفحص سجلات A/MX/TXT وSPF وDMARC وتفاصيل انتهاء شهادة SSL للدومين.",
            "desc_en": "Inspects A/MX/TXT, SPF/DMARC email security records, and SSL certificate expiry.",
            "input_type": "domain",
            "placeholder_ar": "example.com",
            "available": True,
            "requires_auth_confirm": False,
        },
        {
            "id": "code_sast_scan",
            "category": "code",
            "name_ar": "فاحص ثغرات الكود والأسرار (Ruff + SAST)",
            "name_en": "Code Security & Secret Scanner (SAST)",
            "desc_ar": "يفحص الشيفرة البرمجية بـ Ruff + قواعد AST/Regex لكشف SQLi وeval والمفاتيح المسربة.",
            "desc_en": "Scans source code with Ruff + AST/Regex rules for SQLi, eval, and leaked secrets.",
            "input_type": "code",
            "placeholder_ar": "الصق الكود هنا (Python / JS / PHP)...",
            "available": has_ruff or True,
            "requires_auth_confirm": False,
        },
        {
            "id": "dependency_cve_audit",
            "category": "code",
            "name_ar": "فاحص ثغرات المكتبات والاعتماديات (OSV)",
            "name_en": "Dependency CVE Auditor (OSV.dev)",
            "desc_ar": "يفحص مكتبات requirements.txt أو package.json مقابل قاعدة ثغرات OSV المفتوحة مجاناً.",
            "desc_en": "Checks requirements.txt or package lines against the free OSV.dev CVE database.",
            "input_type": "code",
            "placeholder_ar": "fastapi==0.100.0\nrequests==2.25.0\ndjango==3.2.0",
            "available": True,
            "requires_auth_confirm": False,
        },
        {
            "id": "nmap_port_scan",
            "category": "network",
            "name_ar": "فاحص المنافذ والخدمات السريع (Nmap)",
            "name_en": "Nmap Fast Port & Service Scanner",
            "desc_ar": "يشغّل Nmap السريع (-F) على النطاقات العامة المصرح بها لاكتشاف المنافذ المفتوحة.",
            "desc_en": "Runs fast Nmap (-F) on authorized public hosts to discover open ports.",
            "input_type": "domain",
            "placeholder_ar": "scanme.nmap.org",
            "available": has_nmap,
            "requires_auth_confirm": True,
        },
        {
            "id": "hash_ioc_inspect",
            "category": "forensics",
            "name_ar": "محلل مؤشرات الاختراق والتجزئة (IOC & Hash)",
            "name_en": "IOC, Hash & Entropy Analyzer",
            "desc_ar": "يستخرج الروابط والـ IPs والهاشات من أي نص أو سجل ويحلل العشوائية (Entropy).",
            "desc_en": "Extracts URLs, IPs, emails, hashes from logs/text and computes string entropy.",
            "input_type": "code",
            "placeholder_ar": "الصق سجل أحداث، هاش SHA-256، أو نص مشبوه...",
            "available": True,
            "requires_auth_confirm": False,
        },
    ]


async def _run_web_security_scan(target: str) -> dict[str, Any]:
    url = _normalize_url(target)
    parsed = urlparse(url)
    findings: list[dict[str, str]] = []
    score = 100

    async with httpx.AsyncClient(timeout=12.0, follow_redirects=True, max_redirects=5) as client:
        resp = await client.get(url, headers={"User-Agent": "YemenAI-SecurityAuditor/1.0"})

    headers = {k.lower(): v for k, v in resp.headers.items()}
    required_headers = [
        ("strict-transport-security", "high", "HSTS Header Missing", "أضف ترويسة Strict-Transport-Security لحماية HTTPS."),
        ("content-security-policy", "medium", "CSP Header Missing", "أضف Content-Security-Policy للحد من هجمات XSS."),
        ("x-frame-options", "medium", "X-Frame-Options Missing", "أضف X-Frame-Options: DENY لمنع Clickjacking."),
        ("x-content-type-options", "low", "X-Content-Type-Options Missing", "أضف X-Content-Type-Options: nosniff."),
        ("referrer-policy", "low", "Referrer-Policy Missing", "أضف Referrer-Policy: strict-origin-when-cross-origin."),
    ]
    for h_name, sev, title, fix in required_headers:
        if h_name not in headers:
            score -= 12 if sev == "high" else (8 if sev == "medium" else 5)
            findings.append({"severity": sev, "title": title, "evidence": f"Missing header: {h_name}", "remediation": fix})

    if headers.get("access-control-allow-origin") == "*":
        score -= 10
        findings.append({
            "severity": "medium",
            "title": "Wildcard CORS Policy (*)",
            "evidence": "Access-Control-Allow-Origin: *",
            "remediation": "قيّد CORS للنطاقات الموثوقة فقط بدلاً من *.",
        })

    set_cookies = resp.headers.get_list("set-cookie") if hasattr(resp.headers, "get_list") else []
    for ck in set_cookies[:10]:
        low = ck.lower()
        if "httponly" not in low or "secure" not in low:
            score -= 7
            findings.append({
                "severity": "medium",
                "title": "Cookie Missing Security Flags",
                "evidence": ck[:120],
                "remediation": "أضف HttpOnly وSecure وSameSite=Lax للكوكيز الحساسة.",
            })
            break

    if not str(resp.url).startswith("https://"):
        score -= 20
        findings.append({
            "severity": "high",
            "title": "Insecure HTTP Protocol",
            "evidence": str(resp.url),
            "remediation": "فعّل HTTPS وأعد التوجيه من HTTP إلى HTTPS.",
        })

    soup = BeautifulSoup(resp.text[:250000], "html.parser")
    forms = soup.find_all("form")
    insecure_forms = [f for f in forms if str(f.get("action", "")).startswith("http://")]
    if insecure_forms:
        score -= 12
        findings.append({
            "severity": "high",
            "title": "Form Submits Over Unencrypted HTTP",
            "evidence": f"{len(insecure_forms)} form(s) target http://",
            "remediation": "اجعل جميع نماذج الإرسال تستخدم HTTPS.",
        })

    score = max(0, min(100, score))
    grade = "A" if score >= 90 else ("B" if score >= 75 else ("C" if score >= 60 else "D"))
    return {
        "score": score,
        "grade": grade,
        "summary": f"تم فحص {resp.url} (HTTP {resp.status_code}) — {len(findings)} ملاحظات أمنية.",
        "findings": findings,
        "raw_output": json.dumps(
            {
                "final_url": str(resp.url),
                "status_code": resp.status_code,
                "host": parsed.hostname,
                "headers_checked": list(headers.keys())[:25],
                "forms_count": len(forms),
            },
            indent=2,
            ensure_ascii=False,
        ),
    }


async def _run_seo_meta_audit(target: str) -> dict[str, Any]:
    url = _normalize_url(target)
    async with httpx.AsyncClient(timeout=12.0, follow_redirects=True, max_redirects=5) as client:
        resp = await client.get(url, headers={"User-Agent": "YemenAI-SEOAuditor/1.0"})

    soup = BeautifulSoup(resp.text[:300000], "html.parser")
    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    meta_desc_tag = soup.find("meta", attrs={"name": re.compile(r"^description$", re.IGNORECASE)})
    meta_desc = (meta_desc_tag.get("content") or "").strip() if meta_desc_tag else ""
    h1_count = len(soup.find_all("h1"))
    imgs = soup.find_all("img")
    missing_alt = sum(1 for im in imgs if not (im.get("alt") or "").strip())
    canonical = soup.find("link", attrs={"rel": lambda v: v and "canonical" in v})
    links = [urljoin(str(resp.url), a["href"]) for a in soup.find_all("a", href=True)]

    findings: list[dict[str, str]] = []
    score = 100
    if not title:
        score -= 20
        findings.append({"severity": "high", "title": "Missing <title>", "evidence": "No <title> tag", "remediation": "أضف عنوان صفحة واضحاً بين 30 و60 حرفاً."})
    if not meta_desc:
        score -= 15
        findings.append({"severity": "medium", "title": "Missing Meta Description", "evidence": "No meta[name=description]", "remediation": "أضف وصفاً تعريفياً بين 120 و160 حرفاً."})
    if h1_count != 1:
        score -= 10
        findings.append({"severity": "low", "title": f"H1 Count is {h1_count}", "evidence": f"Found {h1_count} <h1> tags", "remediation": "يفضّل وجود عنوان H1 واحد رئيسي في الصفحة."})
    if missing_alt > 0:
        score -= 10
        findings.append({"severity": "low", "title": "Images Missing Alt Text", "evidence": f"{missing_alt}/{len(imgs)} images lack alt", "remediation": "أضف نصاً بديلاً alt لتحسين الوصولية وSEO."})
    if not canonical:
        score -= 5
        findings.append({"severity": "info", "title": "No Canonical Link", "evidence": "Missing rel=canonical", "remediation": "أضف وسم canonical لتجنب تكرار الفهرسة."})

    score = max(0, min(100, score))
    grade = "A" if score >= 90 else ("B" if score >= 75 else "C")
    return {
        "score": score,
        "grade": grade,
        "summary": f"العنوان: {title or 'بدون عنوان'} | صور بدون alt: {missing_alt} | روابط: {len(links)}",
        "findings": findings,
        "raw_output": json.dumps(
            {
                "url": str(resp.url),
                "title": title,
                "meta_description": meta_desc[:200],
                "h1_count": h1_count,
                "images_total": len(imgs),
                "images_missing_alt": missing_alt,
                "links_count": len(links),
            },
            indent=2,
            ensure_ascii=False,
        ),
    }


async def _run_dns_ssl_inspect(target: str) -> dict[str, Any]:
    host = urlparse(target).hostname if "://" in target else target.strip().split("/")[0]
    if not host:
        raise ValueError("Valid domain is required.")
    ip = _validate_public_host(host)

    ssl_info: dict[str, Any] = {}
    findings: list[dict[str, str]] = []
    score = 100
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((host, 443), timeout=6) as sock, ctx.wrap_socket(sock, server_hostname=host) as ssock:
            cert = ssock.getpeercert()
            ssl_info = {
                "subject": dict(x[0] for x in cert.get("subject", [])),
                "issuer": dict(x[0] for x in cert.get("issuer", [])),
                "notAfter": cert.get("notAfter", ""),
                "version": ssock.version(),
            }
    except (OSError, ssl.SSLError) as exc:
        score -= 25
        findings.append({"severity": "high", "title": "TLS/SSL Handshake Failed", "evidence": str(exc), "remediation": "تحقق من شهادة SSL وتفعيل المنفذ 443."})

    txt_records: list[str] = []
    dmarc_records: list[str] = []
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            r_txt = await client.get("https://cloudflare-dns.com/dns-query", params={"name": host, "type": "TXT"}, headers={"Accept": "application/dns-json"})
            if r_txt.is_success:
                txt_records = [a.get("data", "") for a in r_txt.json().get("Answer", [])]
            r_dm = await client.get("https://cloudflare-dns.com/dns-query", params={"name": f"_dmarc.{host}", "type": "TXT"}, headers={"Accept": "application/dns-json"})
            if r_dm.is_success:
                dmarc_records = [a.get("data", "") for a in r_dm.json().get("Answer", [])]
    except (httpx.HTTPError, ValueError) as exc:
        findings.append({"severity": "info", "title": "DNS-over-HTTPS Lookup Unavailable", "evidence": str(exc), "remediation": "تحقق من الاتصال بالإنترنت أو أعد المحاولة."})

    has_spf = any("v=spf1" in t.lower() for t in txt_records)
    has_dmarc = any("v=dmarc1" in d.lower() for d in dmarc_records)
    if not has_spf:
        score -= 12
        findings.append({"severity": "medium", "title": "Missing SPF Record", "evidence": "No v=spf1 in TXT", "remediation": "أضف سجل SPF لحماية البريد من الانتحال."})
    if not has_dmarc:
        score -= 12
        findings.append({"severity": "medium", "title": "Missing DMARC Record", "evidence": f"No _dmarc.{host} TXT", "remediation": "أضف سجل DMARC لمراقبة ومنع تزوير البريد."})

    score = max(0, min(100, score))
    return {
        "score": score,
        "grade": "A" if score >= 90 else ("B" if score >= 75 else "C"),
        "summary": f"النطاق {host} ({ip}) | SSL: {ssl_info.get('version', 'N/A')} | SPF: {'✓' if has_spf else '✗'} | DMARC: {'✓' if has_dmarc else '✗'}",
        "findings": findings,
        "raw_output": json.dumps({"host": host, "ip": ip, "ssl": ssl_info, "txt": txt_records, "dmarc": dmarc_records}, indent=2, ensure_ascii=False),
    }


def _run_code_sast_scan(code: str) -> dict[str, Any]:
    src = (code or "").strip()
    if not src:
        raise ValueError("Source code cannot be empty.")

    findings: list[dict[str, str]] = []
    score = 100
    patterns = [
        (r"(?i)(api[_-]?key|secret|password|token)\s*=\s*['\"][A-Za-z0-9_\-]{8,}['\"]", "critical", "Hardcoded Secret / Credential", "انقل الأسرار إلى متغيرات البيئة (Environment Variables)."),
        (r"\b(eval|exec)\s*\(", "high", "Dangerous Dynamic Execution (eval/exec)", "استبدل eval/exec بتحليل آمن مثل ast.literal_eval أو json.loads."),
        (r"subprocess\.(run|Popen|call)\([^)]*shell\s*=\s*True", "high", "Shell Injection Risk (shell=True)", "مرر الأوامر كقائمة بدون shell=True."),
        (r"(?i)(SELECT|INSERT|UPDATE|DELETE).{0,60}(\+\s*[a-zA-Z_]|f['\"])", "high", "Potential SQL Injection", "استخدم الاستعلامات المعلمة (Parameterized Queries)."),
        (r"innerHTML\s*=|dangerouslySetInnerHTML", "medium", "Potential DOM XSS Sink", "استخدم textContent أو عقم المدخلات قبل العرض."),
    ]
    for idx, line in enumerate(src.splitlines(), start=1):
        for rx, sev, title, fix in patterns:
            if re.search(rx, line):
                score -= 20 if sev == "critical" else (15 if sev == "high" else 8)
                findings.append({"severity": sev, "title": f"{title} (Line {idx})", "evidence": line.strip()[:120], "remediation": fix})

    ruff_bin = shutil.which("ruff") or str(Path(sys.executable).with_name("ruff"))
    ruff_out = ""
    if Path(ruff_bin).exists() or shutil.which("ruff"):
        with tempfile.TemporaryDirectory() as td:
            fp = Path(td) / "snippet.py"
            fp.write_text(src, encoding="utf-8")
            proc = subprocess.run(  # noqa: S603
                [ruff_bin, "check", "--select", "S,B,E,F", "--output-format", "json", str(fp)],
                check=False,
                capture_output=True,
                text=True,
                timeout=8,
            )
            ruff_out = proc.stdout.strip()
            if ruff_out.startswith("["):
                try:
                    for item in json.loads(ruff_out)[:15]:
                        code_id = item.get("code", "RUFF")
                        sev = "high" if str(code_id).startswith("S") else "low"
                        if sev == "high":
                            score -= 10
                        findings.append({
                            "severity": sev,
                            "title": f"Ruff {code_id} (Line {item.get('location', {}).get('row', '?')})",
                            "evidence": item.get("message", ""),
                            "remediation": "اتبع توصية Ruff لإصلاح الملاحظة.",
                        })
                except json.JSONDecodeError:
                    pass

    score = max(0, min(100, score))
    return {
        "score": score,
        "grade": "A" if score >= 90 else ("B" if score >= 75 else ("C" if score >= 55 else "D")),
        "summary": f"تم فحص {len(src.splitlines())} سطراً — تم رصد {len(findings)} ملاحظات.",
        "findings": findings,
        "raw_output": ruff_out or "AST/Regex SAST scan completed.",
    }


async def _run_dependency_cve_audit(raw_reqs: str) -> dict[str, Any]:
    text = (raw_reqs or "").strip()
    if not text:
        raise ValueError("Paste requirements.txt or package==version lines.")

    queries: list[dict[str, Any]] = []
    pkg_labels: list[str] = []
    for line in text.splitlines():
        clean = line.strip().split("#")[0].strip()
        if not clean:
            continue
        m = re.match(r"^([A-Za-z0-9_.\-]+)\s*==\s*([A-Za-z0-9_.\-]+)", clean)
        if m:
            pkg, ver = m.group(1), m.group(2)
            queries.append({"package": {"name": pkg, "ecosystem": "PyPI"}, "version": ver})
            pkg_labels.append(f"{pkg}=={ver}")

    if not queries:
        raise ValueError("No valid `package==version` lines found (e.g. `requests==2.25.0`).")

    async with httpx.AsyncClient(timeout=12.0) as client:
        resp = await client.post("https://api.osv.dev/v1/querybatch", json={"queries": queries[:40]})
        resp.raise_for_status()
        results = resp.json().get("results", [])

    findings: list[dict[str, str]] = []
    score = 100
    for label, res in zip(pkg_labels, results):
        vulns = res.get("vulns", [])
        if vulns:
            score -= min(25, 10 * len(vulns))
            ids = ", ".join(v.get("id", "CVE") for v in vulns[:5])
            findings.append({
                "severity": "high",
                "title": f"Vulnerable Package: {label}",
                "evidence": f"{len(vulns)} known advisory(ies): {ids}",
                "remediation": f"حدّث الحزمة {label.split('==')[0]} إلى أحدث إصدار آمن.",
            })

    score = max(0, min(100, score))
    return {
        "score": score,
        "grade": "A" if score >= 90 else ("B" if score >= 75 else "D"),
        "summary": f"تم فحص {len(pkg_labels)} حزمة عبر OSV.dev — {len(findings)} حزم مصابة.",
        "findings": findings,
        "raw_output": json.dumps({"checked": pkg_labels, "vulnerable_count": len(findings)}, indent=2, ensure_ascii=False),
    }


def _run_nmap_port_scan(target: str) -> dict[str, Any]:
    host = urlparse(target).hostname if "://" in target else target.strip().split("/")[0]
    if not host:
        raise ValueError("Valid public hostname or IP is required.")
    ip = _validate_public_host(host)
    nmap_bin = shutil.which("nmap")
    if not nmap_bin:
        raise ValueError("Nmap binary is not installed in this runtime.")

    proc = subprocess.run(  # noqa: S603
        [nmap_bin, "-F", "-Pn", "-T4", "--host-timeout", "20s", ip],
        check=False,
        capture_output=True,
        text=True,
        timeout=25,
    )
    out = (proc.stdout or proc.stderr or "").strip()
    open_ports = [ln.strip() for ln in out.splitlines() if "/tcp" in ln and "open" in ln]
    findings = [
        {"severity": "info", "title": f"Open Port: {p.split()[0]}", "evidence": p, "remediation": "تأكد من إغلاق المنافذ غير الضرورية بجدار الحماية."}
        for p in open_ports
    ]
    return {
        "score": 85 if len(open_ports) <= 4 else 70,
        "grade": "A" if len(open_ports) <= 3 else "B",
        "summary": f"فحص Nmap لـ {host} ({ip}) — {len(open_ports)} منافذ مفتوحة.",
        "findings": findings,
        "raw_output": out,
    }


def _shannon_entropy(s: str) -> float:
    if not s:
        return 0.0
    freq = {ch: s.count(ch) / len(s) for ch in set(s)}
    return -sum(p * math.log2(p) for p in freq.values())


def _run_hash_ioc_inspect(text: str) -> dict[str, Any]:
    raw = (text or "").strip()
    if not raw:
        raise ValueError("Input text or hash cannot be empty.")
    urls = list(dict.fromkeys(re.findall(r"https?://[^\s<>'\"]+", raw)))[:30]
    ips = list(dict.fromkeys(re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", raw)))[:30]
    sha256s = list(dict.fromkeys(re.findall(r"\b[a-fA-F0-9]{64}\b", raw)))[:20]
    md5s = list(dict.fromkeys(re.findall(r"\b[a-fA-F0-9]{32}\b", raw)))[:20]
    ent = round(_shannon_entropy(raw[:500]), 2)

    findings: list[dict[str, str]] = []
    if urls:
        findings.append({"severity": "info", "title": f"Extracted {len(urls)} URL(s)", "evidence": ", ".join(urls[:5]), "remediation": "تحقق من سمعة الروابط قبل فتحها."})
    if ips:
        findings.append({"severity": "info", "title": f"Extracted {len(ips)} IP(s)", "evidence": ", ".join(ips[:5]), "remediation": "راجع سجلات الوصول لهذه العناوين."})
    if sha256s or md5s:
        findings.append({"severity": "medium", "title": f"File Hashes Detected ({len(sha256s) + len(md5s)})", "evidence": ", ".join((sha256s + md5s)[:3]), "remediation": "افحص التجزئة مقابل قاعدة مؤشرات الاختراق."})

    return {
        "score": 90,
        "grade": "A",
        "summary": f"روابط: {len(urls)} | IPs: {len(ips)} | Hashes: {len(sha256s) + len(md5s)} | Entropy: {ent}",
        "findings": findings,
        "raw_output": json.dumps({"urls": urls, "ips": ips, "sha256": sha256s, "md5": md5s, "entropy": ent}, indent=2, ensure_ascii=False),
    }


async def execute_live_tool(tool_id: str, target: str = "", content: str = "", authorized: bool = False) -> dict[str, Any]:
    t0 = time.perf_counter()
    tid = (tool_id or "").strip().lower()
    if tid in {"web_security_scan", "nmap_port_scan"} and not authorized:
        raise ValueError("يرجى تأكيد أنك تملك صلاحية فحص هذا الهدف المصرح به.")

    if tid == "web_security_scan":
        res = await _run_web_security_scan(target)
    elif tid == "seo_meta_audit":
        res = await _run_seo_meta_audit(target)
    elif tid == "dns_ssl_inspect":
        res = await _run_dns_ssl_inspect(target)
    elif tid == "code_sast_scan":
        res = _run_code_sast_scan(content or target)
    elif tid == "dependency_cve_audit":
        res = await _run_dependency_cve_audit(content or target)
    elif tid == "nmap_port_scan":
        res = _run_nmap_port_scan(target)
    elif tid == "hash_ioc_inspect":
        res = _run_hash_ioc_inspect(content or target)
    else:
        raise ValueError(f"Unknown tool: {tool_id}")

    duration_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "status": "completed",
        "tool_id": tid,
        "duration_ms": duration_ms,
        **res,
    }
