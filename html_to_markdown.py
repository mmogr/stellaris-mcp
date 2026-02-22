"""Convert MediaWiki rendered HTML to clean Markdown.

Uses BeautifulSoup (html.parser) for pre-processing and markdownify for
the heavy-lifting conversion.  Strips decorative UI clutter (icons, TOC,
edit links, hidden elements) and extracts internal wiki links as structured
metadata so the LLM knows which pages it can navigate to.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, Tag
from markdownify import MarkdownConverter, markdownify

# Small icon images to strip — these are decorative UI icons that produce
# useless alt-text like "▼" or single-emoji strings in Markdown.
_ICON_ALT_NOISE = re.compile(
    r"^(\s*▼\s*|"           # collapse arrows
    r"\s*►\s*|"             # expand arrows
    r"\s*●\s*|"             # bullets
    r"\s*.{0,3}\s*)$",      # any ≤3-char alt (icons, emoji)
    re.UNICODE,
)

# Match icon-class images Paradox wikis commonly use.
_ICON_CLASSES = {"icon", "resource-icon", "mod-icon", "mw-redirect"}

# Maximum pixel dimensions — images smaller than this are almost certainly
# inline icons rather than meaningful diagrams.
_ICON_MAX_PX = 28


def _is_decorative_icon(tag: Tag) -> bool:
    """Heuristic: is this <img> a small decorative icon?"""
    # Check explicit width/height attributes.
    for attr in ("width", "height"):
        val = tag.get(attr)
        if val is not None:
            try:
                if int(val) <= _ICON_MAX_PX:
                    return True
            except (ValueError, TypeError):
                pass

    # Check CSS classes that signal icon usage.
    classes = set(tag.get("class", []))
    if classes & _ICON_CLASSES:
        return True

    # Check alt text for noise patterns.
    alt = tag.get("alt", "")
    if _ICON_ALT_NOISE.match(alt):
        return True

    return False


@dataclass
class ParsedPage:
    """Result of converting wiki HTML to Markdown."""

    markdown: str
    linked_pages: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    sections: list[dict[str, object]] = field(default_factory=list)


class _WikiConverter(MarkdownConverter):
    """Custom markdownify converter that handles wiki tables cleanly."""

    def convert_img(self, el: Tag, text: str, parent_tags: set[str] | None = None) -> str:
        """Skip decorative icons; keep meaningful images as ![alt](src)."""
        if _is_decorative_icon(el):
            # For icons that carry a meaningful short label, keep the alt
            # text inline (e.g. resource names).  Otherwise drop entirely.
            alt = (el.get("alt") or "").strip()
            if alt and not _ICON_ALT_NOISE.match(alt):
                return alt
            return ""
        return super().convert_img(el, text, parent_tags or set())


def _clean_soup(soup: BeautifulSoup) -> list[str]:
    """Pre-process the HTML and return a list of internal wiki link titles."""
    linked_pages: list[str] = []

    # Remove elements that add noise.
    for selector in (
        "#toc",                        # table of contents
        ".toc",                        # alternate TOC class
        ".mw-editsection",             # [edit] links
        ".mw-empty-elt",               # empty placeholder elements
        ".nomobile",                   # mobile-hidden cruft
        ".version-box",                # version banner box
        ".mw-parser-output > .banner", # top-of-page banners
        "style",                       # inline stylesheets
        "script",                      # scripts
    ):
        for el in soup.select(selector):
            el.decompose()

    # Remove hidden elements.
    for el in soup.find_all(style=re.compile(r"display\s*:\s*none", re.I)):
        el.decompose()

    # Remove version verification banners (Paradox wiki "stellaris-outliner"
    # widget that says "This article has been verified for version X.Y").
    for el in soup.select(".stellaris-outliner"):
        el.decompose()

    # Remove banner/outliner images that convey no game data.
    for img in soup.find_all("img"):
        if isinstance(img, Tag):
            src = str(img.get("src", ""))
            alt = str(img.get("alt", "")).lower()
            if "outliner" in src.lower() or "outliner" in alt:
                # Remove the parent link if the image is the only child.
                parent = img.parent
                img.decompose()
                if parent and parent.name == "a" and not parent.get_text(strip=True):
                    parent.decompose()

    # Strip decorative icon images before conversion.
    for img in soup.find_all("img"):
        if isinstance(img, Tag) and _is_decorative_icon(img):
            alt = (img.get("alt") or "").strip()
            if alt and not _ICON_ALT_NOISE.match(alt):
                img.replace_with(alt)
            else:
                img.decompose()

    # Collect internal wiki links and simplify them.
    for a in soup.find_all("a"):
        if not isinstance(a, Tag):
            continue
        href = a.get("href", "")
        if isinstance(href, str) and href.startswith("/") and ":" not in href:
            # Internal wiki link like /Megastructures.
            page_title = href.lstrip("/").replace("_", " ")
            if page_title and page_title not in linked_pages:
                linked_pages.append(page_title)

    return linked_pages


def html_to_markdown(
    html: str,
    categories: list[str] | None = None,
    sections: list[dict[str, object]] | None = None,
) -> ParsedPage:
    """Convert MediaWiki rendered HTML to clean Markdown.

    Args:
        html:       Raw HTML string from ``action=parse&prop=text``.
        categories: Category names already extracted by the wiki client.
        sections:   Section metadata already extracted by the wiki client.

    Returns:
        A ``ParsedPage`` with the Markdown text, linked page titles,
        categories, and section metadata.
    """
    soup = BeautifulSoup(html, "html.parser")
    linked_pages = _clean_soup(soup)

    # Convert to Markdown using our custom converter.
    md: str = _WikiConverter(
        heading_style="ATX",
        bullets="-",
        strong_em_symbol="*",
        strip=["sup"],  # strip footnote superscripts
    ).convert_soup(soup)

    # Post-process: collapse excessive blank lines, strip trailing whitespace.
    md = re.sub(r"\n{3,}", "\n\n", md)
    md = re.sub(r"[ \t]+$", "", md, flags=re.MULTILINE)
    md = md.strip()

    return ParsedPage(
        markdown=md,
        linked_pages=sorted(set(linked_pages)),
        categories=categories or [],
        sections=sections or [],
    )
