"""Quick smoke test — hits the live Stellaris wiki API."""

import asyncio
from wiki_client import WikiClient
from html_to_markdown import html_to_markdown


async def main() -> None:
    client = WikiClient()

    # 1. Search
    print("=" * 60)
    print("TEST: search('Megastructures')")
    print("=" * 60)
    results = await client.search("Megastructures", limit=3)
    for r in results:
        print(f"  {r.title} ({r.wordcount} words)")
    assert len(results) > 0, "Search returned no results"
    print("  ✅ PASS\n")

    # 2. Suggest
    print("=" * 60)
    print("TEST: suggest('mega')")
    print("=" * 60)
    suggestions = await client.suggest("mega", limit=5)
    for s in suggestions:
        print(f"  {s}")
    assert len(suggestions) > 0, "Suggest returned no results"
    assert all(isinstance(s, str) for s in suggestions), "Suggest should return strings"
    print("  ✅ PASS\n")

    # 3. Get page summary (section 0)
    print("=" * 60)
    print("TEST: get_page('Megastructures', section=0)")
    print("=" * 60)
    page = await client.get_page("Megastructures", section=0)
    parsed = html_to_markdown(page.html, categories=page.categories, sections=page.sections)
    print(f"  Title: {page.title}")
    print(f"  Markdown length: {len(parsed.markdown)} chars")
    print(f"  Sections: {len(page.sections)}")
    print(f"  Linked pages: {len(parsed.linked_pages)}")
    print(f"  Categories: {parsed.categories}")
    print(f"  Preview: {parsed.markdown[:200]}...")
    assert len(parsed.markdown) > 50, "Summary too short"
    print("  ✅ PASS\n")

    # 4. Get a specific section
    print("=" * 60)
    print("TEST: get_page('Megastructures', section=1)")
    print("=" * 60)
    sec = await client.get_page("Megastructures", section=1)
    sec_parsed = html_to_markdown(sec.html)
    print(f"  Section markdown length: {len(sec_parsed.markdown)} chars")
    print(f"  Preview: {sec_parsed.markdown[:200]}...")
    assert len(sec_parsed.markdown) > 10, "Section too short"
    print("  ✅ PASS\n")

    # 5. Full article
    print("=" * 60)
    print("TEST: get_page('Ethics') — full article")
    print("=" * 60)
    full = await client.get_page("Ethics")
    full_parsed = html_to_markdown(full.html, categories=full.categories)
    print(f"  Full markdown length: {len(full_parsed.markdown)} chars")
    print(f"  Linked pages: {len(full_parsed.linked_pages)}")
    assert len(full_parsed.markdown) > 100, "Full article too short"
    print("  ✅ PASS\n")

    # 6. Category browsing
    print("=" * 60)
    print("TEST: get_category_members('Game_concepts')")
    print("=" * 60)
    members = await client.get_category_members("Game_concepts", limit=5)
    for m in members:
        print(f"  {m.title} (pageid={m.pageid})")
    assert len(members) > 0, "Category returned no members"
    print("  ✅ PASS\n")

    # 7. Redirect handling
    print("=" * 60)
    print("TEST: redirect — get_page('Mega-Engineering')")
    print("=" * 60)
    redir = await client.get_page("Mega-Engineering")
    redir_parsed = html_to_markdown(redir.html)
    print(f"  Resolved title: {redir.title}")
    print(f"  Content length: {len(redir_parsed.markdown)} chars")
    print("  ✅ PASS\n")

    await client.close()
    print("=" * 60)
    print("All tests passed! 🎉")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
