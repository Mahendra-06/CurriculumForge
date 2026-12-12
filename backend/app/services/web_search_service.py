import asyncio
import html
import logging
import re
import time
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlparse

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Simple in-memory TTL cache: query -> (timestamp, results)
_web_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}
_CACHE_TTL_SECONDS = 1800  # 30 minutes

_BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

_API_HEADERS = {
    "User-Agent": "CurriculumForge/1.0 (https://curriculumforge.vercel.app)",
    "Accept": "application/json",
}


def _clean_html(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _unwrap_ddg_url(href: str) -> str:
    if "uddg=" in href:
        parsed = urlparse(href)
        qs = parse_qs(parsed.query)
        if "uddg" in qs and qs["uddg"]:
            return unquote(qs["uddg"][0])
    if href.startswith("//"):
        return f"https:{href}"
    return href


def _extract_ddg_links(body: str) -> list[tuple[str, str]]:
    """Extract (href, raw_title) pairs regardless of attribute ordering in DDG HTML/Lite."""
    links = re.findall(
        r'<a[^>]*class="[^"]*(?:result__a|result-link)[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
        body,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if links:
        return links
    swapped = re.findall(
        r'<a[^>]*href="([^"]+)"[^>]*class="[^"]*(?:result__a|result-link)[^"]*"[^>]*>(.*?)</a>',
        body,
        flags=re.DOTALL | re.IGNORECASE,
    )
    return swapped


def _normalize_results(items: list[dict[str, Any]], max_results: int) -> list[dict[str, Any]]:
    seen_urls: set[str] = set()
    normalized: list[dict[str, Any]] = []
    for item in items:
        url = str(item.get("url") or "").strip()
        title = str(item.get("title") or "").strip()
        if not url.startswith("http") or not title or url in seen_urls:
            continue
        seen_urls.add(url)
        normalized.append(
            {
                "source_id": f"web:{len(normalized) + 1}",
                "title": title[:200],
                "url": url,
                "snippet": str(item.get("snippet") or "")[:400],
                "source_type": "web_verified",
            }
        )
        if len(normalized) >= max_results:
            break
    return normalized


async def _search_serper(query: str, api_key: str, max_results: int, timeout: int) -> list[dict[str, Any]]:
    """Google Search via Serper.dev when SERPER_API_KEY is configured."""
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
            json={"q": query, "num": max_results},
        )
        resp.raise_for_status()
        data = resp.json()
    raw = [
        {
            "title": item.get("title", "External Source"),
            "url": item.get("link", ""),
            "snippet": item.get("snippet", ""),
        }
        for item in data.get("organic", [])[:max_results]
    ]
    return _normalize_results(raw, max_results)


async def _search_duckduckgo_html(query: str, max_results: int, timeout: int) -> list[dict[str, Any]]:
    """Free zero-key web search via DuckDuckGo HTML and Lite endpoints."""
    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=True,
        headers=_BROWSER_HEADERS,
    ) as client:
        resp = await client.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query},
            headers={"Referer": "https://duckduckgo.com/"},
        )
        body = resp.text if resp.status_code == 200 else ""
        links = _extract_ddg_links(body) if body else []

        # DDG Lite often succeeds even when HTML endpoint challenges a cloud IP
        if not links:
            lite_resp = await client.post(
                "https://lite.duckduckgo.com/lite/",
                data={"q": query},
                headers={"Referer": "https://lite.duckduckgo.com/"},
            )
            if lite_resp.status_code == 200:
                body = lite_resp.text
                links = _extract_ddg_links(body)

    snippets = re.findall(
        r'<(?:a|td)[^>]*class="[^"]*(?:result__snippet|result-snippet)[^"]*"[^>]*>(.*?)</(?:a|td)>',
        body,
        flags=re.DOTALL | re.IGNORECASE,
    )

    raw: list[dict[str, Any]] = []
    for idx, (href, raw_title) in enumerate(links):
        url = _unwrap_ddg_url(href)
        snippet = _clean_html(snippets[idx]) if idx < len(snippets) else ""
        raw.append(
            {
                "title": _clean_html(raw_title),
                "url": url,
                "snippet": snippet,
            }
        )
    return _normalize_results(raw, max_results)


async def _search_wikipedia(query: str, max_results: int, timeout: int) -> list[dict[str, Any]]:
    """Official Wikimedia search JSON API (cloud-IP reliable for academic & CS concepts)."""
    async with httpx.AsyncClient(timeout=timeout, headers=_API_HEADERS) as client:
        resp = await client.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": max_results,
                "format": "json",
                "utf8": 1,
            },
        )
        resp.raise_for_status()
        data = resp.json()

    items = data.get("query", {}).get("search", [])
    raw = []
    for item in items:
        title = str(item.get("title") or "").strip()
        if not title:
            continue
        slug = quote(title.replace(" ", "_"), safe="()_-.")
        raw.append(
            {
                "title": f"{title} — Wikipedia",
                "url": f"https://en.wikipedia.org/wiki/{slug}",
                "snippet": _clean_html(str(item.get("snippet") or "")),
            }
        )
    return _normalize_results(raw, max_results)


async def _search_openalex(query: str, max_results: int, timeout: int) -> list[dict[str, Any]]:
    """OpenAlex scholarly & educational works REST API (cloud-IP friendly)."""
    async with httpx.AsyncClient(timeout=timeout, headers=_API_HEADERS) as client:
        resp = await client.get(
            "https://api.openalex.org/works",
            params={"search": query, "per-page": max_results},
        )
        resp.raise_for_status()
        data = resp.json()

    raw = []
    for work in data.get("results", []):
        title = str(work.get("display_name") or "").strip()
        loc = work.get("primary_location") or {}
        url = loc.get("landing_page_url") or work.get("doi") or work.get("id") or ""
        if not title or not url:
            continue
        year = work.get("publication_year")
        source_name = ((loc.get("source") or {}).get("display_name") or "Academic Reference").strip()
        cited_by = work.get("cited_by_count")
        parts = [source_name]
        if year:
            parts.append(str(year))
        if isinstance(cited_by, int) and cited_by > 0:
            parts.append(f"Cited by {cited_by}")
        raw.append(
            {
                "title": title,
                "url": str(url),
                "snippet": " · ".join(parts),
            }
        )
    return _normalize_results(raw, max_results)


async def _search_ddg_instant(query: str, max_results: int, timeout: int) -> list[dict[str, Any]]:
    """DuckDuckGo Instant Answer JSON API fallback."""
    async with httpx.AsyncClient(timeout=timeout, headers=_API_HEADERS) as client:
        resp = await client.get(
            "https://api.duckduckgo.com/",
            params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
        )
        resp.raise_for_status()
        data = resp.json()

    raw: list[dict[str, Any]] = []
    if data.get("AbstractURL") and data.get("Heading"):
        raw.append(
            {
                "title": str(data["Heading"]),
                "url": str(data["AbstractURL"]),
                "snippet": str(data.get("AbstractText") or ""),
            }
        )
    for topic in data.get("RelatedTopics", []):
        if isinstance(topic, dict) and topic.get("FirstURL") and topic.get("Text"):
            text = str(topic["Text"])
            title = text.split(" - ", 1)[0][:120]
            raw.append(
                {
                    "title": title,
                    "url": str(topic["FirstURL"]),
                    "snippet": text,
                }
            )
    return _normalize_results(raw, max_results)


async def _search_cloud_fallbacks(query: str, max_results: int, timeout: int) -> list[dict[str, Any]]:
    """Concurrent open academic/encyclopedic JSON fallbacks safe on cloud hosting IPs."""
    wiki_task = _search_wikipedia(query, max_results, timeout)
    oa_task = _search_openalex(query, max_results, timeout)
    ddg_api_task = _search_ddg_instant(query, max_results, timeout)

    batches = await asyncio.gather(wiki_task, oa_task, ddg_api_task, return_exceptions=True)
    combined: list[dict[str, Any]] = []
    for batch in batches:
        if isinstance(batch, Exception):
            logger.debug("Fallback search provider failed: %s", batch)
            continue
        combined.extend(batch)
    return _normalize_results(combined, max_results)


async def search_external_sources(query: str, max_results: int = 5) -> list[dict[str, Any]]:
    """Search external web sources for industry-aligned syllabi, skills, and references."""
    settings = get_settings()
    if not settings.external_search_enabled or not query.strip():
        return []

    cache_key = f"{query.strip().lower()}::{max_results}"
    now = time.time()
    cached = _web_cache.get(cache_key)
    if cached and cached[1] and (now - cached[0]) < _CACHE_TTL_SECONDS:
        return cached[1]

    timeout = settings.web_search_timeout_seconds
    results: list[dict[str, Any]] = []

    if settings.serper_api_key:
        try:
            results = await _search_serper(query, settings.serper_api_key, max_results, timeout)
        except Exception as exc:
            logger.warning("Serper search failed (%s); falling back to public providers.", exc)

    if not results:
        try:
            results = await _search_duckduckgo_html(query, max_results, timeout)
        except Exception as exc:
            logger.warning("DuckDuckGo HTML search failed (%s); trying cloud-safe fallbacks.", exc)

    if not results:
        try:
            results = await _search_cloud_fallbacks(query, max_results, timeout)
        except Exception as exc:
            logger.warning("Cloud fallback web search failed (%s); returning empty.", exc)
            return []

    if results:
        _web_cache[cache_key] = (now, results)
    return results


def is_likely_gibberish(title: str) -> bool:
    """Detect obvious keyboard-mash or non-word course titles."""
    cleaned = re.sub(r"[^a-zA-Z\s]", "", title).strip().lower()
    if len(cleaned) < 2:
        return True
    words = cleaned.split()
    # Single word with >= 5 chars and no vowels (e.g. 'sdfghhjk', 'bcdfg')
    if len(words) == 1 and len(words[0]) >= 5 and not re.search(r"[aeiouy]", words[0]):
        return True
    # Repeated same character (e.g. 'aaaaaa')
    if len(set(cleaned.replace(" ", ""))) <= 2 and len(cleaned) >= 4:
        return True
    return False


async def verify_course_title_exists(
    title: str,
    has_syllabus: bool = False,
    local_hits: list[dict[str, Any]] | None = None,
) -> tuple[bool, str]:
    """Use lightweight safeguards without making web availability a prerequisite."""
    if has_syllabus:
        return True, ""
    if is_likely_gibberish(title):
        return (
            False,
            f"Course title '{title}' does not appear to be a valid subject. Please enter a real course title.",
        )

    if any(float(h.get("score", 0.0)) >= 0.45 for h in (local_hits or [])):
        return True, ""

    settings = get_settings()
    if not settings.external_search_enabled:
        return True, ""

    # External search is advisory. Search failures, blocking pages, and
    # incomplete search indexes must not prevent a legitimate course title
    # (for example "Cloud Computing") from reaching the brief generator.
    await search_external_sources(f"{title} course syllabus", max_results=4)
    return True, ""
