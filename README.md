# Stellaris Wiki MCP Server

An [MCP (Model Context Protocol)](https://modelcontextprotocol.io/) server that gives LLMs real-time access to the [Stellaris Wiki](https://stellaris.paradoxwikis.com/). Designed for agentic browsing — the LLM can search, scout page summaries, drill into specific sections, follow inter-page links, and browse categories to build deep understanding of game mechanics.

Built to work with [gglib](https://github.com/mmogr/gglib) or any MCP-compatible client (Claude Desktop, VS Code, etc.).

## Tools

| Tool | Purpose |
|------|---------|
| `search_stellaris_wiki` | Full-text search — find article titles by keyword |
| `get_page_summary` | Read the intro + table of contents + linked pages (the "scout" tool) |
| `get_page_section` | Read a single section by index — for targeted reading of large articles |
| `get_full_article` | Read an entire article (truncated at 40k chars with fallback guidance) |
| `browse_category` | List all pages in a wiki category (e.g. Megastructures, Ethics) |
| `suggest_pages` | Autocomplete — get title suggestions from a partial name |

## Setup

Requires Python 3.10+.

```bash
git clone https://github.com/mmogr/stellaris-mcp.git
cd stellaris-mcp
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Usage

### Test interactively

```bash
mcp dev stellaris_server.py
```

Opens the MCP inspector in your browser. Try:
- `search_stellaris_wiki` → query: `"Become the Crisis"`
- `get_page_summary` → title: `"Megastructures"`
- `get_page_section` → title: `"Megastructures"`, section_index: `1`

### Connect to Claude Desktop

Edit `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) or `%APPDATA%\Claude\claude_desktop_config.json` (Windows):

```json
{
  "mcpServers": {
    "stellaris_wiki": {
      "command": "/absolute/path/to/stellaris-mcp/venv/bin/python",
      "args": ["/absolute/path/to/stellaris-mcp/stellaris_server.py"]
    }
  }
}
```

### Connect to gglib

Register via the MCP management UI or API:
- **Command:** `/absolute/path/to/stellaris-mcp/venv/bin/python`
- **Args:** `["/absolute/path/to/stellaris-mcp/stellaris_server.py"]`
- **Transport:** stdio

gglib's existing `McpService` will spawn the process and discover the 6 tools automatically.

## How it works

1. **MediaWiki API** — queries `stellaris.paradoxwikis.com/api.php` using `action=parse` to get rendered HTML (preserving template-rendered stats, tables, and game data)
2. **HTML → Markdown** — BeautifulSoup strips noise (version banners, edit links, decorative icons, hidden elements), then markdownify converts to clean Markdown
3. **Rate limiting** — 0.5s minimum delay between API requests to be a good wiki citizen
4. **Redirect handling** — all API calls pass `redirects=1` so page aliases resolve transparently
5. **Link extraction** — internal wiki links are extracted as structured metadata so the LLM can navigate between related pages

## Architecture

```
stellaris_server.py     ← MCP server (6 tools, FastMCP, stdio transport)
    ↓
wiki_client.py          ← async MediaWiki API client (httpx, rate-limited)
    ↓
html_to_markdown.py     ← HTML → Markdown converter (BeautifulSoup + markdownify)
```

No database, no caching, no network ports. The server is ephemeral — spawned as a child process, communicates over stdin/stdout, dies when the parent disconnects.

## License

GPL-3.0 — see [LICENSE](LICENSE).
