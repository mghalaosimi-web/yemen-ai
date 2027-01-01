"""Zero-cost Live Deep Research Engine using open authoritative sources (Wikipedia, arXiv, GitHub, NVD/MITRE)."""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import re
from typing import Any

import httpx

from app.services.cyber_tools import fetch_live_cve_and_attack_context

logger = logging.getLogger(__name__)


async def _fetch_wikipedia(query: str) -> list[dict[str, Any]]:
    try:
        async with httpx.AsyncClient(timeout=5.0, follow_redirects=True) as client:
            r = await client.get(
                "https://en.wikipedia.org/w/api.php",
                params={"action": "opensearch", "search": query, "limit": 3, "namespace": 0, "format": "json"},
                headers={"User-Agent": "YemenAI-DeepResearch/1.0"},
            )
            if r.status_code == 200:
                data = r.json()
                titles = data[1] if len(data) > 1 else []
                descs = data[2] if len(data) > 2 else []
                urls = data[3] if len(data) > 3 else []
                return [
                    {
                        "source": "Wikipedia",
                        "title": str(titles[i]),
                        "summary": str(descs[i]) if i < len(descs) else "",
                        "url": str(urls[i]) if i < len(urls) else "",
                        "reliability": "community_encyclopedia",
                    }
                    for i in range(len(titles))
                ]
    except (httpx.HTTPError, ValueError) as exc:
        logger.info("Wikipedia research fallback: %s", exc)
    return []


async def _fetch_arxiv(query: str) -> list[dict[str, Any]]:
    try:
        async with httpx.AsyncClient(timeout=6.0, follow_redirects=True) as client:
            r = await client.get(
                "https://export.arxiv.org/api/query",
                params={"search_query": f"all:{query}", "start": 0, "max_results": 3},
                headers={"User-Agent": "YemenAI-DeepResearch/1.0"},
            )
            if r.status_code == 200 and r.text:
                entries = re.findall(r"<entry>(.*?)</entry>", r.text, re.DOTALL)
                out = []
                for entry in entries[:3]:
                    t_m = re.search(r"<title>(.*?)</title>", entry, re.DOTALL)
                    id_m = re.search(r"<id>(.*?)</id>", entry, re.DOTALL)
                    s_m = re.search(r"<summary>(.*?)</summary>", entry, re.DOTALL)
                    title = re.sub(r"\s+", " ", t_m.group(1)).strip() if t_m else "arXiv Paper"
                    summary = re.sub(r"\s+", " ", s_m.group(1)).strip()[:220] if s_m else ""
                    url = id_m.group(1).strip() if id_m else ""
                    out.append(
                        {
                            "source": "arXiv",
                            "title": title,
                            "summary": summary,
                            "url": url,
                            "reliability": "academic_preprint",
                        }
                    )
                return out
    except (httpx.HTTPError, ValueError) as exc:
        logger.info("arXiv research fallback: %s", exc)
    return []


async def _fetch_github_projects(query: str) -> list[dict[str, Any]]:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(
                "https://api.github.com/search/repositories",
                params={"q": query, "sort": "stars", "order": "desc", "per_page": 3},
                headers={"Accept": "application/vnd.github+json", "User-Agent": "YemenAI-DeepResearch/1.0"},
            )
            if r.status_code == 200:
                return [
                    {
                        "source": "GitHub",
                        "title": f"{it.get('full_name')} (⭐ {it.get('stargazers_count', 0)})",
                        "summary": str(it.get("description") or "")[:180],
                        "url": str(it.get("html_url") or ""),
                        "reliability": "open_source_repo",
                    }
                    for it in r.json().get("items", [])[:3]
                ]
    except (httpx.HTTPError, ValueError) as exc:
        logger.info("GitHub research fallback: %s", exc)
    return []


async def run_deep_research(query: str, include_security: bool = True) -> dict[str, Any]:
    q = query.strip()
    if not q:
        raise ValueError("Research query cannot be empty.")

    wiki_res, arxiv_res, gh_res = await asyncio.gather(
        _fetch_wikipedia(q),
        _fetch_arxiv(q),
        _fetch_github_projects(q),
    )

    sec_res: list[dict[str, Any]] = []
    if include_security:
        try:
            for item in fetch_live_cve_and_attack_context(q)[:3]:
                sec_res.append(
                    {
                        "source": item.get("source", "Security Intel"),
                        "title": item.get("title", ""),
                        "summary": item.get("snippet", "")[:220],
                        "url": item.get("url", ""),
                        "reliability": "official_security_advisory",
                    }
                )
        except (RuntimeError, ValueError) as exc:
            logger.info("Security intel research skipped: %s", exc)

    findings = wiki_res + arxiv_res + gh_res + sec_res
    now = dt.datetime.now(dt.UTC).isoformat()

    lines = [f"### نتائج البحث العميق الموثق حول: `{q}`", f"- **تاريخ التحقق:** `{now}` | **عدد المصادر:** `{len(findings)}`", ""]
    if findings:
        for idx, f in enumerate(findings, 1):
            link = f"[{f['title']}]({f['url']})" if f.get("url") else f["title"]
            lines.append(f"{idx}. **[{f['source']}]** {link} (`{f['reliability']}`)")
            if f.get("summary"):
                lines.append(f"   - {f['summary']}")
    else:
        lines.append("- لم تتوفر استجابة حية من المصادر الخارجية حاليًا؛ يرجى المحاولة بصياغة أخرى.")

    return {
        "query": q,
        "retrieved_at": now,
        "sources_count": len(findings),
        "findings": findings,
        "markdown_report": "\n".join(lines),
    }
