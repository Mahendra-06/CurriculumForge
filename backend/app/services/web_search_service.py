import html
import logging
import re
import time
from difflib import SequenceMatcher
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Simple in-memory TTL cache: query -> (timestamp, results)
_web_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}
_CACHE_TTL_SECONDS = 1800  # 30 minutes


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
    results: list[dict[str, Any]] = []
    for idx, item in enumerate(data.get("organic", [])[:max_results]):
        results.append(
            {
                "source_id": f"web:{idx + 1}",
                "title": item.get("title", "External Source")[:200],
                "url": item.get("link", ""),
                "snippet": item.get("snippet", "")[:400],
                "source_type": "web_verified",
            }
        )
    return results


async def _search_duckduckgo_html(query: str, max_results: int, timeout: int) -> list[dict[str, Any]]:
    """Free zero-key web search via DuckDuckGo HTML endpoint."""
    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=True,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CurriculumForge/1.0"},
    ) as client:
        resp = await client.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query},
        )
        resp.raise_for_status()
        body = resp.text

    links = re.findall(
        r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
        body,
        flags=re.DOTALL | re.IGNORECASE,
    )
    snippets = re.findall(
        r'<a[^>]*class="result__snippet"[^>]*>(.*?)</a>',
        body,
        flags=re.DOTALL | re.IGNORECASE,
    )

    results: list[dict[str, Any]] = []
    for idx, (href, raw_title) in enumerate(links[:max_results]):
        url = _unwrap_ddg_url(href)
        if not url.startswith("http"):
            continue
        snippet = _clean_html(snippets[idx]) if idx < len(snippets) else ""
        results.append(
            {
                "source_id": f"web:{idx + 1}",
                "title": _clean_html(raw_title)[:200],
                "url": url,
                "snippet": snippet[:400],
                "source_type": "web_verified",
            }
        )
    return results


async def search_external_sources(query: str, max_results: int = 5) -> list[dict[str, Any]]:
    """Search external web sources for industry-aligned syllabi, skills, and references."""
    settings = get_settings()
    if not settings.external_search_enabled or not query.strip():
        return []

    cache_key = f"{query.strip().lower()}::{max_results}"
    now = time.time()
    cached = _web_cache.get(cache_key)
    if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
        return cached[1]

    results: list[dict[str, Any]] = []
    try:
        if settings.serper_api_key:
            results = await _search_serper(
                query, settings.serper_api_key, max_results, settings.web_search_timeout_seconds
            )
        else:
            results = await _search_duckduckgo_html(
                query, max_results, settings.web_search_timeout_seconds
            )
    except Exception as exc:
        logger.warning("External web search failed (%s); continuing with local RAG only.", exc)
        return []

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


_EDU_KEYWORDS = {
    "course",
    "syllabus",
    "curriculum",
    "tutorial",
    "training",
    "certification",
    "bootcamp",
    "degree",
    "module",
    "university",
    "learn",
    "study",
    "workshop",
    "lecture",
}


async def verify_course_title_exists(
    title: str,
    has_syllabus: bool = False,
    local_hits: list[dict[str, Any]] | None = None,
) -> tuple[bool, str]:
    """Verify via gibberish heuristics, local RAG, and web educational relevance that a title is a real course."""
    if has_syllabus:
        return True, ""
    if is_likely_gibberish(title):
        return (
            False,
            f"Course title '{title}' does not appear to be a valid subject. Please enter a real course title.",
        )

    # Strong match in local ChromaDB library is accepted immediately
    if any(float(h.get("score", 0.0)) >= 0.45 for h in (local_hits or [])):
        return True, ""

    settings = get_settings()
    if not settings.external_search_enabled:
        return True, ""

    hits = await search_external_sources(f"{title} course syllabus", max_results=4)
    title_words = [w for w in re.findall(r"[a-zA-Z]{3,}", title.lower())]
    for hit in hits:
        text = f"{hit.get('title', '')} {hit.get('snippet', '')}".lower()
        text_words = set(re.findall(r"[a-zA-Z]{3,}", text))
        has_title_match = (
            any(
                w in text or any(SequenceMatcher(None, w, tw).ratio() >= 0.72 for tw in text_words)
                for w in title_words
            )
            if title_words
            else True
        )
        has_edu_keyword = any(kw in text for kw in _EDU_KEYWORDS)
        if has_title_match and has_edu_keyword:
            return True, ""

    return (
        False,
        f"'{title}' could not be verified as a valid course or training subject. "
        "Please enter a recognized course title.",
    )
