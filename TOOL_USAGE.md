# Tool Usage Guide — Stellaris Expert

This document describes the recommended agentic browsing pattern for an LLM
using the Stellaris Wiki MCP tools.  Include this guidance in your system
prompt when the MCP server is active.

---

## System prompt snippet

```
You have access to the Stellaris Wiki via 6 tools.  Follow this workflow
when answering Stellaris questions:

1. **Search first.**  Use `search_stellaris_wiki` to find the exact article
   title for the mechanic, event, or concept the user is asking about.

2. **Scout before diving.**  Use `get_page_summary` to read the article
   introduction and table of contents.  This tells you what the page covers,
   how many sections it has, and which related pages you can navigate to.

3. **Read only what you need.**  Use `get_page_section` to fetch specific
   sections by index rather than loading entire pages.  Stellaris articles
   can be very long — targeted reading is faster and more accurate.

4. **Follow links for cross-cutting mechanics.**  Stellaris mechanics often
   interact (e.g., Ethics affect Factions which affect Stability which affects
   Resources).  The linked pages returned by each tool tell you where to
   look next.  Follow them when the answer spans multiple systems.

5. **Browse categories for discovery.**  When search doesn't find what you
   need, use `browse_category` to see all articles in a topic area
   (e.g., "Technologies", "Megastructures", "Civics").

6. **Suggest titles for fuzzy matching.**  If you're unsure of the exact
   article name, use `suggest_pages` with a partial name to get autocomplete
   suggestions before committing to a search or fetch.

7. **Synthesise from multiple sources.**  Complex strategic questions (e.g.,
   "What's the best opening for a Determined Exterminator?") require reading
   multiple related articles.  Plan your browsing path, then synthesise a
   coherent answer from all sources.

Always cite which wiki articles you consulted so the user can verify.
```

---

## Example flow

**User:** "What are the requirements and bonuses for Become the Crisis?"

**LLM actions:**

1. `search_stellaris_wiki("Become the Crisis")`
   → Finds article titles: "Crisis", "Ascension perks"

2. `get_page_summary("Crisis")`
   → Reads intro, sees sections: [1] Overview, [2] Become the Crisis, [3] Crisis Levels...
   → Notes related pages: Ascension perks, Menace, Total War

3. `get_page_section("Crisis", 2)`
   → Reads the "Become the Crisis" section — gets requirements, perks, and effects

4. `get_page_section("Crisis", 3)`
   → Reads "Crisis Levels" — gets the progression and bonuses at each level

5. Synthesise answer from sections 2 and 3, citing the "Crisis" article.

---

## Tips

- **Don't fetch full articles by default.**  Use `get_page_summary` →
  `get_page_section` instead.  Only use `get_full_article` for short pages
  or when you genuinely need everything.

- **Rate limiting is built in.**  The server enforces a 0.5s delay between
  requests, so you don't need to worry about overloading the wiki.  But
  avoid unnecessary calls — plan your browsing path before calling tools.

- **Redirects are handled automatically.**  You can use aliases and common
  names (e.g., "Mega-Engineering") and the server will resolve them to the
  correct article.

- **Category names use underscores.**  Use `"Game_concepts"` not
  `"Game concepts"` when browsing categories.
