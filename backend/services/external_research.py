from __future__ import annotations

import contextlib
import hashlib
import ipaddress
import re
import socket
import time
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Any

import httpx
from bs4 import BeautifulSoup

_URL_RE = re.compile(r"https?://[^\s<>'\"`]+", re.IGNORECASE)

_ACADEMIC_KEYWORDS = (
    "بحث", "ابحاث", "أبحاث", "ورقة", "أوراق", "دراسة", "دراسات", "مراجع", "مصادر",
    "علمية", "أكاديمية", "paper", "papers", "research", "study", "studies",
    "arxiv", "journal", "literature", "citation", "references",
)

_HEADERS = {"User-Agent": "YemenAI-ResearchAgent/10.2 (https://github.com/mghalaosimi-web/yemen-ai)"}


def _is_global_ip(raw_ip: str) -> bool:
    try:
        ip = ipaddress.ip_address(raw_ip.split("%")[0])
        return not (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        )
    except ValueError:
        return False


def resolve_and_validate_public_url(url: str) -> tuple[bool, str | None, str | None]:
    """Validate URL scheme/host and resolve a verified public IP once (anti-DNS-rebinding)."""
    try:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False, None, None
        host = parsed.hostname.lower()
        if host in ("localhost", "127.0.0.1", "::1") or host.endswith(".local"):
            return False, None, None
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        if not infos:
            return False, None, None
        resolved_ips: list[str] = []
        for info in infos:
            ip_str = info[4][0]
            if not _is_global_ip(ip_str):
                return False, None, None
            resolved_ips.append(ip_str)
        return True, resolved_ips[0], host
    except Exception:
        return False, None, None


def _is_safe_public_url(url: str) -> bool:
    ok, _, _ = resolve_and_validate_public_url(url)
    return ok


@contextlib.contextmanager
def _pinned_dns(hostname: str, pinned_ip: str):
    """Pin socket.getaddrinfo for `hostname` to `pinned_ip` for the duration of the request."""
    orig_getaddrinfo = socket.getaddrinfo

    def _wrapped(host, port, family=0, type=0, proto=0, flags=0):
        if isinstance(host, str) and host.lower() == hostname.lower():
            return orig_getaddrinfo(pinned_ip, port, family, type, proto, flags)
        return orig_getaddrinfo(host, port, family, type, proto, flags)

    socket.getaddrinfo = _wrapped
    try:
        yield
    finally:
        socket.getaddrinfo = orig_getaddrinfo


def _fetch_url_text(url: str, max_chars: int = 2500) -> dict[str, Any] | None:
    """Fetch a public text page with DNS-pinned SSRF checks, bounded redirects, and size limits."""
    current = url
    try:
        with httpx.Client(timeout=httpx.Timeout(4.0), follow_redirects=False, headers=_HEADERS) as client:
            for _ in range(4):
                safe, pinned_ip, host = resolve_and_validate_public_url(current)
                if not safe or not pinned_ip or not host:
                    return None
                with _pinned_dns(host, pinned_ip):
                    with client.stream("GET", current) as resp:
                        if resp.status_code in {301, 302, 303, 307, 308}:
                            location = resp.headers.get("location")
                            if not location:
                                return None
                            current = urllib.parse.urljoin(current, location)
                            continue
                        if resp.status_code >= 400:
                            return None
                        ctype = resp.headers.get("content-type", "").lower()
                        if "html" not in ctype and "text" not in ctype:
                            return None
                        declared = resp.headers.get("content-length")
                        if declared and int(declared) > 2_000_000:
                            return None
                        chunks = []
                        size = 0
                        for chunk in resp.iter_bytes():
                            size += len(chunk)
                            if size > 2_000_000:
                                return None
                            chunks.append(chunk)
                        raw = b"".join(chunks)
                        body = raw.decode(resp.encoding or "utf-8", errors="replace")
                        soup = BeautifulSoup(body, "html.parser")
                        for tag in soup(["script", "style", "noscript", "nav", "footer", "header", "iframe", "object", "embed"]):
                            tag.decompose()
                        title = (soup.title.string or "").strip() if soup.title and soup.title.string else current
                        text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
                        if not text:
                            return None
                        return {
                            "source": "web_url",
                            "title": title[:160],
                            "url": current,
                            "snippet": text[:max_chars],
                            "content_inspected": True,
                            "content_hash": hashlib.sha256(raw).hexdigest(),
                        }
            return None
    except Exception:
        return None

def _search_wikipedia(query: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    lang = "ar" if re.search(r"[\u0600-\u06FF]", query) else "en"
    clean_q = re.sub(r"[؟?!.,:;\"'`]+", " ", query).strip()
    if len(clean_q) < 2:
        return results
    try:
        with httpx.Client(timeout=3.5, headers=_HEADERS) as client:
            search_resp = client.get(
                f"https://{lang}.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": clean_q[:120],
                    "srlimit": 2,
                    "format": "json",
                },
            )
            if search_resp.status_code != 200:
                return results
            hits = search_resp.json().get("query", {}).get("search", [])
            for item in hits[:2]:
                title = item.get("title", "")
                if not title:
                    continue
                encoded = urllib.parse.quote(title.replace(" ", "_"))
                sum_resp = client.get(
                    f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{encoded}"
                )
                if sum_resp.status_code == 200:
                    data = sum_resp.json()
                    extract = (data.get("extract") or "").strip()
                    page_url = data.get("content_urls", {}).get("desktop", {}).get("page", "")
                    if extract:
                        results.append({
                            "source": f"wikipedia_{lang}",
                            "title": title,
                            "url": page_url,
                            "snippet": extract[:1000],
                        })
    except Exception:
        pass
    return results


def _search_openalex(query: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    try:
        with httpx.Client(timeout=4.0, headers=_HEADERS) as client:
            resp = client.get(
                "https://api.openalex.org/works",
                params={"search": query[:140], "per-page": 3},
            )
            if resp.status_code != 200:
                return results
            for work in resp.json().get("results", [])[:3]:
                title = (work.get("title") or "").strip()
                if not title:
                    continue
                year = work.get("publication_year") or ""
                doi = work.get("doi") or work.get("id") or ""
                authors = ", ".join(
                    a.get("author", {}).get("display_name", "")
                    for a in (work.get("authorships") or [])[:3]
                    if a.get("author", {}).get("display_name")
                )
                inverted = work.get("abstract_inverted_index") or {}
                positioned = []
                for word, positions in inverted.items():
                    for position in positions:
                        positioned.append((int(position), word))
                abstract = " ".join(word for _, word in sorted(positioned)) if positioned else ""
                results.append({
                    "source": "openalex",
                    "title": f"{title} ({year})" if year else title,
                    "url": doi,
                    "snippet": abstract[:1200],
                    "author": authors,
                    "publisher": "OpenAlex index",
                    "published_at": str(year) if year else "",
                    "metadata": {"cited_by_count": work.get("cited_by_count")},
                })
    except Exception:
        pass
    return results


def _search_arxiv(query: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    # arXiv works best with ASCII/English terms
    ascii_q = re.sub(r"[^\x20-\x7E]+", " ", query).strip()
    if len(ascii_q) < 3:
        return results
    try:
        with httpx.Client(timeout=4.0, headers=_HEADERS) as client:
            resp = client.get(
                "https://export.arxiv.org/api/query",
                params={"search_query": f"all:{ascii_q[:100]}", "start": 0, "max_results": 2},
            )
            if resp.status_code != 200:
                return results
            root = ET.fromstring(resp.text)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for entry in root.findall("atom:entry", ns)[:2]:
                title = re.sub(r"\s+", " ", (entry.findtext("atom:title", "", ns) or "")).strip()
                summary = re.sub(r"\s+", " ", (entry.findtext("atom:summary", "", ns) or "")).strip()
                link = (entry.findtext("atom:id", "", ns) or "").strip()
                if title:
                    results.append({
                        "source": "arxiv",
                        "title": title,
                        "url": link,
                        "snippet": summary[:600],
                    })
    except Exception:
        pass
    return results


def _search_crossref(query: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    try:
        with httpx.Client(timeout=3.5, headers=_HEADERS) as client:
            resp = client.get(
                "https://api.crossref.org/works",
                params={"query": query[:140], "rows": 2},
            )
            if resp.status_code != 200:
                return results
            for item in resp.json().get("message", {}).get("items", [])[:2]:
                titles = item.get("title") or []
                title = (titles[0] if titles else "").strip()
                if not title:
                    continue
                url = item.get("URL") or ""
                authors = ", ".join(
                    f"{a.get('given', '')} {a.get('family', '')}".strip()
                    for a in (item.get("author") or [])[:3]
                )
                abstract_html = str(item.get("abstract") or "")
                abstract = BeautifulSoup(abstract_html, "html.parser").get_text(" ", strip=True) if abstract_html else ""
                date_parts = item.get("published-print", {}).get("date-parts") or item.get("published-online", {}).get("date-parts") or []
                published_at = "-".join(str(part) for part in date_parts[0]) if date_parts else ""
                results.append({
                    "source": "crossref",
                    "title": title[:160],
                    "url": url,
                    "snippet": abstract[:1200],
                    "author": authors,
                    "publisher": str(item.get("publisher") or ""),
                    "published_at": published_at,
                    "metadata": {"type": item.get("type", "")},
                })
    except Exception:
        pass
    return results


def _query_text(query: str, limit: int = 140) -> str:
    return re.sub(r"\s+", " ", str(query or "")).strip()[:limit]


def _search_semantic_scholar(query: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    try:
        with httpx.Client(timeout=5.0, headers=_HEADERS) as client:
            resp = client.get(
                "https://api.semanticscholar.org/graph/v1/paper/search",
                params={"query": _query_text(query), "limit": 2,
                        "fields": "title,abstract,url,year,authors,citationCount,openAccessPdf"},
            )
            if resp.status_code != 200:
                return results
            for item in resp.json().get("data", [])[:2]:
                title = str(item.get("title") or "").strip()
                if not title:
                    continue
                authors = ", ".join(a.get("name", "") for a in item.get("authors", [])[:3] if a.get("name"))
                pdf = item.get("openAccessPdf") or {}
                results.append({
                    "source": "semantic_scholar", "title": title,
                    "url": pdf.get("url") or item.get("url") or "",
                    "snippet": str(item.get("abstract") or "")[:1200],
                    "author": authors, "published_at": str(item.get("year") or ""),
                    "metadata": {"citation_count": item.get("citationCount"), "open_access_pdf": bool(pdf.get("url"))},
                })
    except Exception:
        pass
    return results


def _search_europe_pmc(query: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    try:
        with httpx.Client(timeout=5.0, headers=_HEADERS) as client:
            resp = client.get(
                "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
                params={"query": _query_text(query), "format": "json", "pageSize": 2,
                        "resultType": "core"},
            )
            if resp.status_code != 200:
                return results
            for item in resp.json().get("resultList", {}).get("result", [])[:2]:
                title = str(item.get("title") or "").strip()
                if not title:
                    continue
                pmcid = item.get("pmcid") or ""
                pmid = item.get("pmid") or ""
                url = f"https://europepmc.org/articles/{pmcid}" if pmcid else (
                    f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else
                    (f"https://doi.org/{item['doi']}" if item.get("doi") else "")
                )
                results.append({
                    "source": "europe_pmc", "title": title[:300], "url": url,
                    "snippet": str(item.get("abstractText") or "")[:1200],
                    "author": str(item.get("authorString") or "")[:300],
                    "publisher": str(item.get("journalTitle") or "")[:200],
                    "published_at": str(item.get("firstPublicationDate") or item.get("pubYear") or ""),
                    "metadata": {"pmid": pmid, "pmcid": pmcid, "doi": item.get("doi", "")},
                })
    except Exception:
        pass
    return results


def _search_wikidata(query: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    lang = "ar" if re.search(r"[\u0600-\u06FF]", query) else "en"
    try:
        with httpx.Client(timeout=4.0, headers=_HEADERS) as client:
            resp = client.get("https://www.wikidata.org/w/api.php", params={
                "action": "wbsearchentities", "search": _query_text(query, 100),
                "language": lang, "uselang": lang, "format": "json", "limit": 2,
            })
            if resp.status_code != 200:
                return results
            for item in resp.json().get("search", [])[:2]:
                qid = item.get("id", "")
                title = str(item.get("label") or "").strip()
                if title and qid:
                    results.append({
                        "source": "wikidata", "title": title,
                        "url": f"https://www.wikidata.org/wiki/{qid}",
                        "snippet": str(item.get("description") or "")[:700],
                        "metadata": {"entity_id": qid, "language": lang},
                    })
    except Exception:
        pass
    return results


def _search_open_library(query: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    try:
        with httpx.Client(timeout=5.0, headers=_HEADERS) as client:
            resp = client.get("https://openlibrary.org/search.json", params={
                "q": _query_text(query), "limit": 2,
                "fields": "key,title,author_name,first_publish_year,edition_count",
            })
            if resp.status_code != 200:
                return results
            for item in resp.json().get("docs", [])[:2]:
                title = str(item.get("title") or "").strip()
                key = str(item.get("key") or "").strip()
                if title and key:
                    results.append({
                        "source": "open_library", "title": title,
                        "url": f"https://openlibrary.org{key}",
                        "snippet": "Catalog record; bibliographic metadata only, not full book text.",
                        "author": ", ".join(item.get("author_name", [])[:3]),
                        "published_at": str(item.get("first_publish_year") or ""),
                        "metadata": {"edition_count": item.get("edition_count")},
                    })
    except Exception:
        pass
    return results


def _search_stackexchange(query: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    try:
        with httpx.Client(timeout=5.0, headers=_HEADERS) as client:
            resp = client.get("https://api.stackexchange.com/2.3/search/advanced", params={
                "site": "stackoverflow", "q": _query_text(query, 100),
                "pagesize": 2, "order": "desc", "sort": "relevance",
                "filter": "withbody",
            })
            if resp.status_code != 200:
                return results
            for item in resp.json().get("items", [])[:2]:
                title = BeautifulSoup(str(item.get("title") or ""), "html.parser").get_text(" ", strip=True)
                body = BeautifulSoup(str(item.get("body") or ""), "html.parser").get_text(" ", strip=True)
                if title:
                    results.append({
                        "source": "stackoverflow", "title": title[:300],
                        "url": str(item.get("link") or ""),
                        "snippet": re.sub(r"\s+", " ", body)[:1000],
                        "metadata": {"score": item.get("score"), "is_answered": item.get("is_answered"),
                                     "answer_count": item.get("answer_count"), "tags": item.get("tags", [])},
                    })
    except Exception:
        pass
    return results


def _search_world_bank(query: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    try:
        with httpx.Client(timeout=5.0, headers=_HEADERS) as client:
            resp = client.get("https://search.worldbank.org/api/v2/projects", params={
                "format": "json", "rows": 2, "os": 0, "qterm": _query_text(query, 100),
            })
            if resp.status_code != 200:
                return results
            payload = resp.json()
            projects = payload.get("projects", {})
            if isinstance(projects, dict):
                projects = list(projects.values())
            for item in projects[:2] if isinstance(projects, list) else []:
                title = str(item.get("project_name") or item.get("projectname") or "").strip()
                project_id = str(item.get("id") or item.get("projectid") or "").strip()
                if title:
                    results.append({
                        "source": "world_bank", "title": title,
                        "url": f"https://projects.worldbank.org/en/projects-operations/project-detail/{project_id}" if project_id else "https://projects.worldbank.org/",
                        "snippet": str(item.get("prodline") or item.get("sector") or item.get("countryname") or "World Bank project metadata")[:700],
                        "publisher": "World Bank",
                        "published_at": str(item.get("boardapprovaldate") or ""),
                        "metadata": {"project_id": project_id, "country": item.get("countryname")},
                    })
    except Exception:
        pass
    return results


class ExternalResearchAgent:
    """Bounded helper that executes the connector plan selected by Gemini."""

    CONNECTORS = ("url_reader", "wikipedia", "openalex", "arxiv", "crossref", "semantic_scholar", "europe_pmc", "wikidata", "open_library", "stackoverflow", "world_bank")

    def __init__(self) -> None:
        self.last_outcomes: list[dict[str, Any]] = []

    def capabilities(self) -> dict[str, Any]:
        return {
            "connectors": list(self.CONNECTORS),
            "requires_api_key": False,
            "paid_services": False,
            "limits": {"max_sources_per_request": 12, "explicit_urls": 2, "max_results_per_connector": 2},
            "ssrf_protection": {"dns_pinning": True, "max_redirects": 4, "max_bytes": 2_000_000},
        }

    def health(self, check_live: bool = False) -> dict[str, Any]:
        connector_health: dict[str, dict[str, Any]] = {}
        probe_urls = {
            "wikipedia": "https://en.wikipedia.org/api/rest_v1/",
            "openalex": "https://api.openalex.org/works?per-page=1",
            "arxiv": "https://export.arxiv.org/api/query?search_query=all:ai&max_results=1",
            "crossref": "https://api.crossref.org/works?rows=1",
            "semantic_scholar": "https://api.semanticscholar.org/graph/v1/paper/search?query=AI&limit=1&fields=title",
            "europe_pmc": "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=AI&format=json&pageSize=1",
            "wikidata": "https://www.wikidata.org/w/api.php?action=wbsearchentities&search=AI&language=en&format=json",
            "open_library": "https://openlibrary.org/search.json?q=AI&limit=1",
            "stackoverflow": "https://api.stackexchange.com/2.3/search/advanced?site=stackoverflow&q=python&pagesize=1",
            "world_bank": "https://search.worldbank.org/api/v2/projects?format=json&rows=1&qterm=education",
        }
        for name in self.CONNECTORS:
            if not check_live or name == "url_reader":
                connector_health[name] = {
                    "status": "configured",
                    "requires_api_key": False,
                    "ssrf_pinned": name == "url_reader",
                }
                continue
            t0 = time.perf_counter()
            try:
                with httpx.Client(timeout=2.5, headers=_HEADERS) as client:
                    resp = client.get(probe_urls[name])
                connector_health[name] = {
                    "status": "healthy" if resp.status_code < 400 else "degraded",
                    "http_status": resp.status_code,
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                }
            except Exception as exc:
                connector_health[name] = {
                    "status": "unreachable",
                    "error": type(exc).__name__,
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                }
        return {
            "status": "configured" if not check_live else "checked",
            "connectors": list(self.CONNECTORS),
            "details": connector_health,
            "live_reachability": "checked" if check_live else "not_checked_until_requested",
        }

    def _run_connector(self, name: str, text: str, query: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        t0 = time.perf_counter()
        try:
            items: list[dict[str, Any]] = []
            if name == "url_reader":
                urls = _URL_RE.findall(text)[:2]
                blocked = 0
                for url in urls:
                    if not _is_safe_public_url(url):
                        blocked += 1
                        continue
                    item = _fetch_url_text(url)
                    if item:
                        item["content_inspected"] = True
                        items.append(item)
                status = "blocked" if blocked and not items else ("ok" if items else "empty")
                return items, {
                    "connector": name,
                    "status": status,
                    "item_count": len(items),
                    "blocked_urls": blocked,
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "error": None,
                }
            if name == "wikipedia":
                items = _search_wikipedia(query)
            elif name == "openalex":
                items = _search_openalex(query)
            elif name == "arxiv":
                items = _search_arxiv(query)
            elif name == "crossref":
                items = _search_crossref(query)
            elif name == "semantic_scholar":
                items = _search_semantic_scholar(query)
            elif name == "europe_pmc":
                items = _search_europe_pmc(query)
            elif name == "wikidata":
                items = _search_wikidata(query)
            elif name == "open_library":
                items = _search_open_library(query)
            elif name == "stackoverflow":
                items = _search_stackexchange(query)
            elif name == "world_bank":
                items = _search_world_bank(query)
            else:
                return [], {
                    "connector": name,
                    "status": "skipped",
                    "item_count": 0,
                    "latency_ms": 0.0,
                    "error": "unknown_connector",
                }
            return items, {
                "connector": name,
                "status": "ok" if items else "empty",
                "item_count": len(items),
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                "error": None,
            }
        except Exception as exc:
            return [], {
                "connector": name,
                "status": "error",
                "item_count": 0,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                "error": f"{type(exc).__name__}: {str(exc)[:160]}",
            }

    def gather_with_report(
        self, message: str, plan: dict[str, Any] | None = None
    ) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
        text = (message or "").strip()
        if len(text) < 4:
            self.last_outcomes = []
            return "", [], []
        if plan is None:
            lower = text.lower()
            connectors = []
            if _URL_RE.search(text):
                connectors.append("url_reader")
            if any(kw in lower for kw in _ACADEMIC_KEYWORDS):
                connectors.extend(["openalex", "arxiv", "crossref"])
            elif len(text.split()) >= 2 and not connectors:
                connectors.append("wikipedia")
            max_sources = 12
            query = text
        else:
            if not plan.get("use_external"):
                self.last_outcomes = []
                return "", [], []
            connectors = [x for x in plan.get("connectors", []) if x in self.CONNECTORS]
            max_sources = max(1, min(int(plan.get("max_sources", 8)), 12))
            query = str(plan.get("query") or text)[:500]
        if not connectors:
            self.last_outcomes = []
            return "", [], []

        sources: list[dict[str, Any]] = []
        outcomes: list[dict[str, Any]] = []
        for name in connectors:
            items, outcome = self._run_connector(name, text, query)
            sources.extend(items)
            outcomes.append(outcome)

        now_iso = __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()
        for item in sources:
            item.setdefault("content_inspected", item.get("source", "").startswith("wikipedia_") or item.get("source") == "web_url")
            item.setdefault("retrieved_at", now_iso)
            item.setdefault("connector_selected_by", "Gemini" if plan else "legacy_policy")
        sources = sources[:max_sources]
        lines = [
            f"[{idx}] ({item.get('source', 'external')}) {item.get('title', '')}\n"
            f"URL: {item.get('url', '')}\n"
            f"Content inspected: {bool(item.get('content_inspected', False))}\n"
            f"Evidence excerpt: {item.get('snippet') or 'No source text or abstract was retrieved; metadata only, not supporting evidence.'}"
            for idx, item in enumerate(sources, start=1)
        ]
        self.last_outcomes = outcomes
        return "\n\n".join(lines), sources, outcomes

    def gather(self, message: str, plan: dict[str, Any] | None = None) -> tuple[str, list[dict[str, Any]]]:
        context, sources, _ = self.gather_with_report(message, plan=plan)
        return context, sources
