from __future__ import annotations

import ipaddress
import re
import socket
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


def _is_safe_public_url(url: str) -> bool:
    try:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        host = parsed.hostname.lower()
        if host in ("localhost", "127.0.0.1", "::1") or host.endswith(".local"):
            return False
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
                return False
        return True
    except Exception:
        return False


def _fetch_url_text(url: str, max_chars: int = 2500) -> dict[str, Any] | None:
    """Fetch a public text page with bounded redirects and response size.

    Every redirect target is revalidated. Automatic redirect following is disabled.
    """
    current = url
    try:
        with httpx.Client(timeout=httpx.Timeout(4.0), follow_redirects=False, headers=_HEADERS) as client:
            for _ in range(4):
                if not _is_safe_public_url(current):
                    return None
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
                        "content_hash": __import__("hashlib").sha256(raw).hexdigest(),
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


class ExternalResearchAgent:
    """Bounded helper that executes the connector plan selected by Gemini."""

    CONNECTORS = ("url_reader", "wikipedia", "openalex", "arxiv", "crossref")

    def capabilities(self) -> dict[str, Any]:
        return {
            "connectors": list(self.CONNECTORS),
            "requires_api_key": False,
            "paid_services": False,
            "limits": {"max_sources_per_request": 6, "explicit_urls": 2},
        }

    def health(self) -> dict[str, Any]:
        # These public connectors require no account key; reachability is checked per request.
        return {"status": "configured", "connectors": list(self.CONNECTORS),
                "live_reachability": "not_checked_until_requested"}

    def gather(self, message: str, plan: dict[str, Any] | None = None) -> tuple[str, list[dict[str, Any]]]:
        text = (message or "").strip()
        if len(text) < 4:
            return "", []
        if plan is None:
            # Backwards-compatible conservative policy for legacy callers.
            lower = text.lower()
            connectors = []
            if _URL_RE.search(text):
                connectors.append("url_reader")
            if any(kw in lower for kw in _ACADEMIC_KEYWORDS):
                connectors.extend(["openalex", "arxiv", "crossref"])
            elif len(text.split()) >= 2 and not connectors:
                connectors.append("wikipedia")
            max_sources = 6
            query = text
        else:
            if not plan.get("use_external"):
                return "", []
            connectors = [x for x in plan.get("connectors", []) if x in self.CONNECTORS]
            max_sources = max(1, min(int(plan.get("max_sources", 4)), 6))
            query = str(plan.get("query") or text)[:500]
        if not connectors:
            return "", []

        sources: list[dict[str, Any]] = []
        if "url_reader" in connectors:
            for url in _URL_RE.findall(text)[:2]:
                item = _fetch_url_text(url)
                if item:
                    item["content_inspected"] = True
                    sources.append(item)

        if "wikipedia" in connectors:
            sources.extend(_search_wikipedia(query))
        if "openalex" in connectors:
            sources.extend(_search_openalex(query))
        if "arxiv" in connectors:
            sources.extend(_search_arxiv(query))
        if "crossref" in connectors:
            sources.extend(_search_crossref(query))

        # Preserve the actual connector selected and whether full source content was inspected.
        for item in sources:
            item.setdefault("content_inspected", item.get("source", "").startswith("wikipedia_") or item.get("source") == "web_url")
            item.setdefault("retrieved_at", __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat())
            item.setdefault("connector_selected_by", "Gemini" if plan else "legacy_policy")
        sources = sources[:max_sources]
        lines = [
            f"[{idx}] ({item.get('source', 'external')}) {item.get('title', '')}\n"
            f"URL: {item.get('url', '')}\n"
            f"Content inspected: {bool(item.get('content_inspected', False))}\n"
            f"Evidence excerpt: {item.get('snippet') or 'No source text or abstract was retrieved; metadata only, not supporting evidence.'}"
            for idx, item in enumerate(sources, start=1)
        ]
        return "\n\n".join(lines), sources
