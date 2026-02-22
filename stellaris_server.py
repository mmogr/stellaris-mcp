"""Stellaris Wiki MCP Server.

Exposes the Stellaris Paradox Wiki to LLMs via the Model Context Protocol,
providing 6 tools for agentic browsing: search, summarise, read sections,
read full articles, browse categories, and autocomplete page titles.

Transport: stdio (spawned as a child process by gglib or Claude Desktop).
"""

from __future__ import annotations

import html as html_module
import re

from mcp.server.fastmcp import FastMCP

from html_to_markdown import html_to_markdown
from wiki_client import WikiClient

# -- constants ------------------------------------------------------------- #

MAX_ARTICLE_CHARS = 40_000
TRUNCATION_NOTICE = (
    "\n\n---\n⚠️ **Article truncated** (exceeded {limit} characters). "
    "Use `get_page_section` with a specific section index to read "
    "individual sections instead."
)

# -- server ---------------------------------------------------------------- #

mcp = FastMCP("Stellaris Expert")
wiki = WikiClient()


def _strip_html_tags(text: str) -> str:
    """Remove HTML tags from search snippets."""
    return html_module.unescape(re.sub(r"<[^>]+>", "", text))


# -- tools ----------------------------------------------------------------- #


@mcp.tool()
async def search_stellaris_wiki(query: str, limit: int = 8) -> str:
    """Search the Stellaris Wiki for game mechanics, events, ships, or any
    in-game concept.

    **Use this first** to find the exact article title you need.  Returns
    titles, word counts, and short snippets.  For strategic advice, search
    for the mechanic name, then call ``get_page_summary`` to understand the
    article before diving deeper.

    Args:
        query: Search terms (e.g. "pop growth", "Become the Crisis").
        limit: Maximum number of results (default 8, max 50).
    """
    results = await wiki.search(query, limit=limit)
    if not results:
        return f"No results found for '{query}'."

    lines = [f"Search results for '{query}':\n"]
    for r in results:
        snippet = _strip_html_tags(r.snippet)
        lines.append(f"- **{r.title}** ({r.wordcount} words) — {snippet}")
    return "\n".join(lines)


@mcp.tool()
async def get_page_summary(title: str) -> str:
    """Get the introduction and table of contents for a Stellaris Wiki article.

    Returns the summary text (content before the first heading), a numbered
    list of sections you can fetch individually with ``get_page_section``,
    and a list of related pages you can navigate to.

    **Use this before ``get_full_article``** to decide whether you need the
    entire page or just specific sections.

    Args:
        title: Exact article title (case-sensitive).  Get this from
               ``search_stellaris_wiki`` or ``suggest_pages``.
    """
    page = await wiki.get_page(title, section=0)
    # Section 0 doesn't return the TOC — fetch it separately.
    sections = await wiki.get_sections(title)
    parsed = html_to_markdown(
        page.html,
        categories=page.categories,
        sections=sections,
    )

    parts = [f"# {page.title}\n\n{parsed.markdown}"]

    # Table of contents so the LLM can pick sections.
    if sections:
        parts.append("\n\n## Sections in this article\n")
        for s in sections:
            indent = "  " * (int(s.get("level", 2)) - 2)  # type: ignore[arg-type]
            parts.append(f"{indent}- [{s['index']}] {s['heading']}")

    # Related pages for agentic navigation.
    if parsed.linked_pages:
        shown = parsed.linked_pages[:30]
        parts.append(f"\n\n## Related pages ({len(parsed.linked_pages)} total)\n")
        parts.append(", ".join(shown))
        if len(parsed.linked_pages) > 30:
            parts.append(f"  … and {len(parsed.linked_pages) - 30} more")

    return "\n".join(parts)


@mcp.tool()
async def get_page_section(title: str, section_index: int) -> str:
    """Get a specific section of a Stellaris Wiki article.

    Use the section index numbers from ``get_page_summary``'s table of
    contents.  This returns only the requested section as clean Markdown,
    plus links to related pages found within that section.

    **Prefer this over ``get_full_article``** for large articles — read only
    the parts you need.

    Args:
        title:         Exact article title.
        section_index: Section number from the table of contents (0 = intro).
    """
    page = await wiki.get_page(title, section=section_index)
    parsed = html_to_markdown(page.html)

    parts = [parsed.markdown]

    if parsed.linked_pages:
        shown = parsed.linked_pages[:20]
        parts.append(f"\n\n**Related pages:** {', '.join(shown)}")

    return "\n".join(parts)


@mcp.tool()
async def get_full_article(title: str) -> str:
    """Get the complete text of a Stellaris Wiki article.

    ⚠️ Some articles are **very long** (5 000+ words).  If the output is
    truncated, use ``get_page_summary`` to see the table of contents, then
    ``get_page_section`` to read specific sections.

    Returns the full Markdown text, all linked page titles, and categories.

    Args:
        title: Exact article title.
    """
    page = await wiki.get_page(title)
    parsed = html_to_markdown(
        page.html,
        categories=page.categories,
        sections=page.sections,
    )

    md = parsed.markdown
    truncated = False
    if len(md) > MAX_ARTICLE_CHARS:
        md = md[:MAX_ARTICLE_CHARS]
        truncated = True

    parts = [f"# {page.title}\n\n{md}"]

    if truncated:
        parts.append(TRUNCATION_NOTICE.format(limit=MAX_ARTICLE_CHARS))
        # Show the TOC so the LLM knows what sections to request.
        if page.sections:
            parts.append("\n**Sections available:**\n")
            for s in page.sections:
                parts.append(f"- [{s['index']}] {s['heading']}")

    if parsed.categories:
        parts.append(f"\n\n**Categories:** {', '.join(parsed.categories)}")

    if parsed.linked_pages:
        shown = parsed.linked_pages[:40]
        parts.append(f"\n\n**Related pages ({len(parsed.linked_pages)} total):** {', '.join(shown)}")

    return "\n".join(parts)


@mcp.tool()
async def browse_category(category: str, limit: int = 20) -> str:
    """Browse all articles in a Stellaris Wiki category.

    Categories group related pages (e.g. ``Megastructures``, ``Game_concepts``,
    ``Ethics``, ``Technologies``).  Returns page titles you can then fetch
    with ``get_page_summary`` or ``get_full_article``.

    Use this to discover related content when search doesn't find what you
    need.

    Args:
        category: Category name, with or without the ``Category:`` prefix.
        limit:    Maximum pages to return (default 20, max 100).
    """
    members = await wiki.get_category_members(category, limit=limit)
    if not members:
        return f"No pages found in category '{category}'."

    clean_cat = category.removeprefix("Category:")
    lines = [f"Pages in category '{clean_cat}' ({len(members)} shown):\n"]
    for m in members:
        lines.append(f"- {m.title}")
    return "\n".join(lines)


@mcp.tool()
async def suggest_pages(prefix: str, limit: int = 5) -> str:
    """Get page title suggestions for a partial name.

    Use this when you are unsure of the exact article title.  For example,
    ``suggest_pages("mega")`` returns titles like *Megastructures*,
    *MegaCorp*, *Mega-Engineering*.

    Args:
        prefix: Beginning of the page title to autocomplete.
        limit:  Maximum suggestions (default 5, max 20).
    """
    titles = await wiki.suggest(prefix, limit=limit)
    if not titles:
        return f"No suggestions for '{prefix}'."
    return "\n".join(f"- {t}" for t in titles)


# -- entrypoint ------------------------------------------------------------ #

if __name__ == "__main__":
    mcp.run()
