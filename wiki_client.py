"""Async MediaWiki API client for the Stellaris Paradox Wiki.

Rate-limited to prevent accidental abuse. All requests pass redirects=1
so redirect pages resolve transparently.
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from typing import Any

import httpx

BASE_URL = "https://stellaris.paradoxwikis.com/api.php"
USER_AGENT = "StellarisMCPServer/1.0 (Game-assistant; +https://github.com/mmogr/stellaris-mcp)"

# Minimum seconds between consecutive API requests.
REQUEST_DELAY = 0.5


@dataclass
class SearchResult:
    title: str
    snippet: str
    wordcount: int
    timestamp: str


@dataclass
class PageContent:
    """Raw page data returned by the MediaWiki parse API."""

    title: str
    html: str
    sections: list[dict[str, Any]] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)


@dataclass
class CategoryMember:
    title: str
    pageid: int


class WikiClient:
    """Async, rate-limited client for the Stellaris Paradox Wiki API."""

    def __init__(self, base_url: str = BASE_URL, delay: float = REQUEST_DELAY) -> None:
        self._base_url = base_url
        self._delay = delay
        self._last_request: float = 0.0
        self._semaphore = asyncio.Semaphore(1)  # serialise requests
        self._client: httpx.AsyncClient | None = None

    # -- lifecycle --------------------------------------------------------- #

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=30.0,
                headers={"User-Agent": USER_AGENT},
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    # -- rate-limited request ---------------------------------------------- #

    async def _get(self, params: dict[str, Any]) -> dict[str, Any]:
        """Send a GET request with rate limiting and redirect support."""
        async with self._semaphore:
            now = asyncio.get_event_loop().time()
            elapsed = now - self._last_request
            if elapsed < self._delay:
                await asyncio.sleep(self._delay - elapsed)

            params.setdefault("format", "json")
            params.setdefault("utf8", 1)

            client = await self._get_client()
            resp = await client.get(self._base_url, params=params)
            resp.raise_for_status()

            self._last_request = asyncio.get_event_loop().time()
            return resp.json()  # type: ignore[no-any-return]

    # -- public API -------------------------------------------------------- #

    async def search(self, query: str, limit: int = 8) -> list[SearchResult]:
        """Full-text search.  Returns titles, snippets, word counts."""
        data = await self._get(
            {
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": min(limit, 50),
                "redirects": 1,
            }
        )
        results: list[SearchResult] = []
        for hit in data.get("query", {}).get("search", []):
            results.append(
                SearchResult(
                    title=hit["title"],
                    snippet=hit.get("snippet", ""),
                    wordcount=hit.get("wordcount", 0),
                    timestamp=hit.get("timestamp", ""),
                )
            )
        return results

    async def get_sections(self, title: str) -> list[dict[str, Any]]:
        """Fetch just the table of contents for a page (lightweight call)."""
        data = await self._get(
            {
                "action": "parse",
                "page": title,
                "prop": "sections",
                "redirects": 1,
            }
        )
        return [
            {
                "index": int(s.get("index", i)),
                "level": int(s.get("level", 2)),
                "heading": s.get("line", ""),
            }
            for i, s in enumerate(data.get("parse", {}).get("sections", []))
        ]

    async def get_page(
        self,
        title: str,
        section: int | None = None,
    ) -> PageContent:
        """Fetch rendered HTML + metadata for a page (or a single section).

        Args:
            title:   Exact page title (case-sensitive).
            section: Optional section index.  ``0`` = intro before first heading.
        """
        params: dict[str, Any] = {
            "action": "parse",
            "page": title,
            "prop": "text|sections|links|categories|displaytitle",
            "redirects": 1,
            "disabletoc": 1,
        }
        if section is not None:
            params["section"] = section

        data = await self._get(params)
        parse = data.get("parse", {})

        # Extract internal links (namespace 0 = main articles only).
        links = [
            link["*"]
            for link in parse.get("links", [])
            if link.get("ns", -1) == 0
        ]

        # Categories come as {"*": "Category_name"}.
        categories = [cat["*"] for cat in parse.get("categories", [])]

        # Sections: keep index, level, and heading text.
        sections = [
            {
                "index": int(s.get("index", i)),
                "level": int(s.get("level", 2)),
                "heading": s.get("line", ""),
            }
            for i, s in enumerate(parse.get("sections", []))
        ]

        # displaytitle may contain HTML spans — strip them.
        raw_title = parse.get("displaytitle", parse.get("title", title))
        clean_title = re.sub(r"<[^>]+>", "", raw_title)

        return PageContent(
            title=clean_title,
            html=parse.get("text", {}).get("*", ""),
            sections=sections,
            links=sorted(set(links)),
            categories=categories,
        )

    async def get_category_members(
        self,
        category: str,
        limit: int = 20,
    ) -> list[CategoryMember]:
        """List pages belonging to a wiki category.

        ``category`` can be passed with or without the ``Category:`` prefix.
        """
        if not category.startswith("Category:"):
            category = f"Category:{category}"

        data = await self._get(
            {
                "action": "query",
                "list": "categorymembers",
                "cmtitle": category,
                "cmlimit": min(limit, 100),
                "cmtype": "page|subcat",
                "redirects": 1,
            }
        )
        members: list[CategoryMember] = []
        for m in data.get("query", {}).get("categorymembers", []):
            members.append(CategoryMember(title=m["title"], pageid=m["pageid"]))
        return members

    async def suggest(self, prefix: str, limit: int = 5) -> list[str]:
        """Autocomplete page titles.  Returns titles only (no URLs)."""
        data = await self._get(
            {
                "action": "opensearch",
                "search": prefix,
                "limit": min(limit, 20),
                "redirects": "resolve",
            }
        )
        # OpenSearch returns [query, [titles], [descriptions], [urls]].
        if isinstance(data, list) and len(data) >= 2:
            return list(data[1])
        return []
