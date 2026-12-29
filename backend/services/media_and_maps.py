"""Free, no-API-key location lookup (OpenStreetMap) and image search (Wikimedia Commons).

Designed for interactive chat tools with zero billing requirements:
- Maps use OpenStreetMap Nominatim + instant Yemeni city cache + free Google Maps link.
- Images use Wikimedia Commons CC-licensed thumbnails strictly allowlisted to upload.wikimedia.org.
"""
from __future__ import annotations

import re
import urllib.parse
from typing import Any

import httpx

_USER_AGENT = "YemenAI-Assistant/10.2 (https://github.com/mghalaosimi-web/yemen-ai)"
_NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
_COMMONS_URL = "https://commons.wikimedia.org/w/api.php"
_ALLOWED_IMAGE_HOSTS = {"upload.wikimedia.org", "thumb.wikimedia.org"}
_ALLOWED_MIMES = {"image/jpeg", "image/png", "image/webp"}
_TIMEOUT = 10.0

_YEMEN_PLACES: dict[str, tuple[str, float, float]] = {
    "صنعاء": ("صنعاء، اليمن (Sana'a, Yemen)", 15.3694, 44.1910),
    "sanaa": ("صنعاء، اليمن (Sana'a, Yemen)", 15.3694, 44.1910),
    "sana'a": ("صنعاء، اليمن (Sana'a, Yemen)", 15.3694, 44.1910),
    "عدن": ("عدن، اليمن (Aden, Yemen)", 12.7855, 45.0187),
    "aden": ("عدن، اليمن (Aden, Yemen)", 12.7855, 45.0187),
    "تعز": ("تعز، اليمن (Taiz, Yemen)", 13.5795, 44.0209),
    "taiz": ("تعز، اليمن (Taiz, Yemen)", 13.5795, 44.0209),
    "الحديدة": ("الحديدة، اليمن (Al Hudaydah, Yemen)", 14.7979, 42.9530),
    "المكلا": ("المكلا، حضرموت، اليمن (Mukalla, Yemen)", 14.5425, 49.1242),
    "حضرموت": ("حضرموت، اليمن (Hadhramaut, Yemen)", 15.9329, 48.7929),
    "إب": ("إب، اليمن (Ibb, Yemen)", 13.9759, 44.1709),
    "اب": ("إب، اليمن (Ibb, Yemen)", 13.9759, 44.1709),
    "مأرب": ("مأرب، اليمن (Marib, Yemen)", 15.4622, 45.3258),
    "مارب": ("مأرب، اليمن (Marib, Yemen)", 15.4622, 45.3258),
    "ذمار": ("ذمار، اليمن (Dhamar, Yemen)", 14.5427, 44.4051),
    "صعدة": ("صعدة، اليمن (Saada, Yemen)", 16.9402, 43.7639),
    "سقطرى": ("جزيرة سقطرى، اليمن (Socotra, Yemen)", 12.4634, 53.8237),
    "socotra": ("جزيرة سقطرى، اليمن (Socotra, Yemen)", 12.4634, 53.8237),
    "شبوة": ("عتق، شبوة، اليمن (Shabwah, Yemen)", 14.5377, 46.8319),
    "حجة": ("حجة، اليمن (Hajjah, Yemen)", 15.6917, 43.6029),
    "عمران": ("عمران، اليمن (Amran, Yemen)", 15.6594, 43.9439),
    "اليمن": ("الجمهورية اليمنية (Yemen)", 15.5527, 48.5164),
    "yemen": ("الجمهورية اليمنية (Yemen)", 15.5527, 48.5164),
}


def _map_payload(name: str, lat: float, lon: float, source: str) -> dict[str, Any]:
    lat = round(float(lat), 6)
    lon = round(float(lon), 6)
    delta = 0.08
    bbox = f"{lon - delta:.5f}%2C{lat - delta:.5f}%2C{lon + delta:.5f}%2C{lat + delta:.5f}"
    return {
        "name": name,
        "lat": lat,
        "lon": lon,
        "source": source,
        "osm_url": f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=12/{lat}/{lon}",
        "osm_embed_url": f"https://www.openstreetmap.org/export/embed.html?bbox={bbox}&layer=mapnik&marker={lat}%2C{lon}",
        "google_maps_url": f"https://www.google.com/maps?q={lat},{lon}",
    }


def lookup_location(query: str) -> dict[str, Any]:
    """Resolve a place name to coordinates and free OpenStreetMap/Google Maps links."""
    cleaned = re.sub(r"\s+", " ", str(query or "").strip())
    if not cleaned or len(cleaned) > 160:
        raise ValueError("Location query must be 1 to 160 characters")

    key = cleaned.lower().strip("؟?!.,، ")
    if key in _YEMEN_PLACES:
        name, lat, lon = _YEMEN_PLACES[key]
        return _map_payload(name, lat, lon, "yemen_places_cache")

    resp = httpx.get(
        _NOMINATIM_URL,
        params={"q": cleaned, "format": "json", "limit": 1, "accept-language": "ar,en"},
        headers={"User-Agent": _USER_AGENT},
        timeout=_TIMEOUT,
    )
    resp.raise_for_status()
    items = resp.json()
    if not items:
        raise ValueError("Location not found")
    top = items[0]
    return _map_payload(
        str(top.get("display_name") or cleaned),
        float(top["lat"]),
        float(top["lon"]),
        "openstreetmap_nominatim",
    )


def _is_allowed_wikimedia_url(url: str) -> bool:
    try:
        parsed = urllib.parse.urlparse(str(url or ""))
        return parsed.scheme == "https" and (parsed.hostname or "").lower() in _ALLOWED_IMAGE_HOSTS
    except Exception:
        return False


_IMAGE_CACHE: dict[tuple[str, int], tuple[float, dict[str, Any]]] = {}
_IMAGE_CACHE_TTL_SEC = 300.0


def _search_wikipedia_pageimages(query: str, limit: int, seen_urls: set[str]) -> list[dict[str, str]]:
    import urllib.parse

    is_ar = bool(re.search(r"[\u0600-\u06ff]", query))
    hosts = ("https://ar.wikipedia.org/w/api.php", "https://en.wikipedia.org/w/api.php") if is_ar else ("https://en.wikipedia.org/w/api.php",)
    found: list[dict[str, str]] = []
    for api_url in hosts:
        if len(found) >= limit:
            break
        try:
            resp = httpx.get(
                api_url,
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": query,
                    "gsrlimit": max(6, limit * 3),
                    "prop": "pageimages|info",
                    "inprop": "url",
                    "piprop": "thumbnail|original",
                    "pithumbsize": 800,
                    "format": "json",
                },
                headers={"User-Agent": _USER_AGENT},
                timeout=_TIMEOUT,
            )
            resp.raise_for_status()
            pages = (resp.json().get("query") or {}).get("pages") or {}
        except Exception:
            continue
        for page in sorted(pages.values(), key=lambda p: int(p.get("index", 999))):
            thumb = (page.get("thumbnail") or {}).get("source") or ""
            orig = (page.get("original") or {}).get("source") or thumb
            thumb_str = str(thumb or orig)
            if not _is_allowed_wikimedia_url(thumb_str):
                continue
            path_lower = thumb_str.lower().split("?", 1)[0]
            if path_lower.endswith(".svg") or path_lower.endswith(".pdf") or path_lower.endswith(".tif"):
                continue
            if thumb_str in seen_urls:
                continue
            seen_urls.add(thumb_str)
            title = str(page.get("title") or query)[:120]
            page_url = str(page.get("fullurl") or "")
            if not page_url.startswith("https://"):
                wiki_host = "ar.wikipedia.org" if "ar.wikipedia.org" in api_url else "en.wikipedia.org"
                page_url = f"https://{wiki_host}/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
            found.append({
                "title": title,
                "thumb_url": thumb_str,
                "url": str(orig) if _is_allowed_wikimedia_url(str(orig)) else thumb_str,
                "source_url": page_url,
            })
            if len(found) >= limit:
                break
    return found


def search_images(query: str, limit: int = 3) -> dict[str, Any]:
    """Search free CC-licensed images from Wikimedia Commons (+ Wikipedia pageimages fallback) without any API key."""
    import time

    cleaned = re.sub(r"\s+", " ", str(query or "").strip())
    if not cleaned or len(cleaned) > 160:
        raise ValueError("Image query must be 1 to 160 characters")
    bounded_limit = max(1, min(5, int(limit)))

    cache_key = (cleaned.lower(), bounded_limit)
    now = time.monotonic()
    cached = _IMAGE_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _IMAGE_CACHE_TTL_SEC:
        return cached[1]

    results: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    try:
        resp = httpx.get(
            _COMMONS_URL,
            params={
                "action": "query",
                "generator": "search",
                "gsrnamespace": 6,
                "gsrsearch": cleaned,
                "gsrlimit": max(12, bounded_limit * 4),
                "prop": "imageinfo",
                "iiprop": "url|mime|extmetadata",
                "iiurlwidth": 800,
                "format": "json",
            },
            headers={"User-Agent": _USER_AGENT},
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
        pages = (resp.json().get("query") or {}).get("pages") or {}
    except Exception:
        pages = {}

    for page in pages.values():
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        if info.get("mime") not in _ALLOWED_MIMES:
            continue
        thumb_url = str(info.get("thumburl") or info.get("url") or "")
        full_url = str(info.get("url") or thumb_url)
        if not _is_allowed_wikimedia_url(thumb_url):
            continue
        if thumb_url in seen_urls:
            continue
        seen_urls.add(thumb_url)
        raw_title = str(page.get("title") or cleaned).removeprefix("File:").rsplit(".", 1)[0]
        desc_url = str(info.get("descriptionurl") or full_url)
        if not desc_url.startswith("https://"):
            desc_url = full_url
        results.append({
            "title": raw_title.replace("_", " ")[:120],
            "thumb_url": thumb_url,
            "url": full_url if _is_allowed_wikimedia_url(full_url) else thumb_url,
            "source_url": desc_url,
        })
        if len(results) >= bounded_limit:
            break

    source = "wikimedia_commons"
    if not results:
        wiki_hits = _search_wikipedia_pageimages(cleaned, bounded_limit, seen_urls)
        if wiki_hits:
            results.extend(wiki_hits)
            source = "wikipedia_pageimages"

    payload = {"query": cleaned, "count": len(results), "images": results, "source": source}
    if results:
        if len(_IMAGE_CACHE) > 200:
            _IMAGE_CACHE.clear()
        _IMAGE_CACHE[cache_key] = (now, payload)
    return payload


_YOUTUBE_URL = "https://www.googleapis.com/youtube/v3/search"
_YOUTUBE_CACHE: dict[tuple[str, int], tuple[float, dict[str, Any]]] = {}
_YOUTUBE_CACHE_TTL_SEC = 600.0
_YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")


def _youtube_api_key() -> str:
    import os
    return (os.getenv("GOOGLE_SERVICES_API_KEY", "").strip() or os.getenv("YOUTUBE_API_KEY", "").strip())


def is_youtube_configured() -> bool:
    return bool(_youtube_api_key())


def search_youtube(query: str, limit: int = 3) -> dict[str, Any]:
    """Search public YouTube videos via YouTube Data API v3 with TTL caching."""
    import html
    import time

    cleaned = re.sub(r"\s+", " ", str(query or "").strip())
    if not cleaned or len(cleaned) > 160:
        raise ValueError("YouTube query must be 1 to 160 characters")
    bounded_limit = max(1, min(5, int(limit)))

    api_key = _youtube_api_key()
    if not api_key:
        return {"query": cleaned, "count": 0, "videos": [], "configured": False, "source": "youtube_data_v3"}

    cache_key = (cleaned.lower(), bounded_limit)
    now = time.monotonic()
    cached = _YOUTUBE_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _YOUTUBE_CACHE_TTL_SEC:
        return cached[1]

    resp = httpx.get(
        _YOUTUBE_URL,
        params={
            "part": "snippet",
            "q": cleaned,
            "maxResults": bounded_limit,
            "type": "video",
            "safeSearch": "moderate",
            "key": api_key,
        },
        headers={"User-Agent": _USER_AGENT},
        timeout=_TIMEOUT,
    )
    resp.raise_for_status()
    items = resp.json().get("items") or []
    videos: list[dict[str, str]] = []
    for item in items:
        vid = str(((item.get("id") or {}).get("videoId")) or "").strip()
        if not _YOUTUBE_ID_RE.fullmatch(vid):
            continue
        snippet = item.get("snippet") or {}
        title = html.unescape(str(snippet.get("title") or cleaned)).replace("[", "").replace("]", "")[:120]
        channel = html.unescape(str(snippet.get("channelTitle") or ""))[:80]
        thumbs = snippet.get("thumbnails") or {}
        thumb_url = str((thumbs.get("high") or thumbs.get("medium") or thumbs.get("default") or {}).get("url") or "")
        if not thumb_url.startswith("https://i.ytimg.com/"):
            thumb_url = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        videos.append({
            "video_id": vid,
            "title": title,
            "channel": channel,
            "thumb_url": thumb_url,
            "url": f"https://www.youtube.com/watch?v={vid}",
        })
        if len(videos) >= bounded_limit:
            break

    payload = {"query": cleaned, "count": len(videos), "videos": videos, "configured": True, "source": "youtube_data_v3"}
    if videos:
        if len(_YOUTUBE_CACHE) > 200:
            _YOUTUBE_CACHE.clear()
        _YOUTUBE_CACHE[cache_key] = (now, payload)
    return payload

