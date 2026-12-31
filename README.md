# qusou-mcp-cli

[![PyPI version](https://img.shields.io/pypi/v/qusou-mcp-cli.svg)](https://pypi.org/project/qusou-mcp-cli/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**QuSou MCP Server (`qusou-mcp`)** is a zero-dependency Python **local stdio MCP server** — plus a companion `qusou` CLI — for querying **QuSou's** public Telegram search, OSINT tracing, keyword trend, and crypto scam-check APIs (761K+ public entities — 759K+ channels & 2.5K+ groups — and 89.5M+ indexed posts, 13 languages, SimHash spam filtering, **1,000 free calls/day/IP**, no login required).

- **PyPI package**: https://pypi.org/project/qusou-mcp-cli/
- **Developer docs**: [Telegram MCP server documentation](https://qusou.app/developers)
- **Free scam & wallet risk check**: [free Telegram scam and wallet risk check](https://qusou.app/en/safety)
- **Open ecosystem datasets (CC BY 4.0)**: [open Telegram channel dataset](https://qusou.app/datasets/telegram-chinese-channel-index)
- **Official Telegram Bot**: https://t.me/qusouappbot

---

## 1. Run the Local Stdio MCP Server (`qusou-mcp`)

This repository implements the MCP JSON-RPC 2.0 stdio server directly in [`qusou_mcp_cli/mcp_stdio.py`](qusou_mcp_cli/mcp_stdio.py) using only Python's standard library (zero third-party runtime dependencies).

- Supports both **newline-delimited JSON-RPC 2.0** and **`Content-Length:`-framed** stdio messages.
- Serves `initialize`, `tools/list` (all 20 tool schemas from `qusou_mcp_cli/tools_snapshot.json`), `resources/list`, `prompts/list`, and `ping` **locally** with zero network dependency.
- Executes `tools/call` against the QuSou public HTTP API (`QUSOU_BASE_URL`, default `https://qusou.app`, with direct REST dispatch for `check_scam_risk` via `/api/scam-check`).

Run it in any of four ways:

```bash
# 1. Install from PyPI and start stdio MCP server
pip install qusou-mcp-cli
qusou-mcp

# 2. Run ephemerally with uvx
uvx --from qusou-mcp-cli qusou-mcp

# 3. Run directly from a repo checkout
python3 -m qusou_mcp_cli.mcp_stdio

# 4. Run via Docker (uses included Dockerfile)
docker build -t qusou-mcp .
docker run -i --rm qusou-mcp
```

### Environment Variables (Optional)

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `QUSOU_BASE_URL` | `https://qusou.app` | Upstream QuSou API base URL |
| `QUSOU_API_KEY` | *(empty)* | Optional prepaid API key (`Authorization: Bearer ...`) for higher quota |

---

## 2. MCP Client Configuration (Local Stdio)

Add the local stdio server to **Claude Desktop** or **Cursor** (see [`examples/claude_desktop_stdio_config.json`](examples/claude_desktop_stdio_config.json)):

```json
{
  "mcpServers": {
    "qusou": {
      "command": "uvx",
      "args": ["--from", "qusou-mcp-cli", "qusou-mcp"]
    }
  }
}
```

Or if installed with `pip install qusou-mcp-cli`:

```json
{
  "mcpServers": {
    "qusou": {
      "command": "qusou-mcp"
    }
  }
}
```

---

## 3. Repository Architecture

| Path | Role |
| :--- | :--- |
| `qusou_mcp_cli/mcp_stdio.py` | Local stdio MCP JSON-RPC 2.0 server (`qusou-mcp` entrypoint) |
| `qusou_mcp_cli/tools_snapshot.json` | Bundled JSON Schema definitions for all 20 MCP tools |
| `qusou_mcp_cli/cli.py` | Companion zero-dependency CLI (`qusou` entrypoint) |
| `Dockerfile` | Minimal `python:3.12-slim` image running `python3 -m qusou_mcp_cli.mcp_stdio` |
| `glama.json` | Glama maintainer & schema declaration |
| `examples/` | Ready-to-use local stdio and optional hosted HTTP client configs |

---

## 4. Implemented Tools (20 Tools)

- **Search & Discovery**: `search_telegram_posts`, `search_telegram_channels`, `semantic_search_posts`, `search_posts_advanced`
- **Channel Intelligence & Digests**: `get_channel_dossier`, `get_channel_digest`, `get_daily_board`, `compare_entities_report`, `batch_intelligence_scan`
- **OSINT & Risk Analysis**: `check_scam_risk` *(direct REST `/api/scam-check`)*, `trace_message_spread`, `enrich_crypto_address`, `extract_address_feed`
- **Trends & Signals**: `get_keyword_trends`, `get_alpha_radar`, `watch_keyword_delta`, `extract_leads_and_contacts`, `find_b2b_leads`
- **Alert & Taxonomy Management**: `subscribe_watch_webhook`, `list_topics_and_categories`

---

## 5. Companion CLI & Optional Hosted Remote Endpoint

You can also query QuSou directly from the terminal with the companion `qusou` CLI:

```bash
# Live index stats
qusou stats

# List all MCP tools
qusou tools

# Search public Telegram posts
qusou search "DeepSeek MCP" --limit 5

# Free scam/risk check for a @channel or TRC20/BTC/EVM address
qusou scam-check "@telegram"
```

If you prefer not to run the local stdio server, a hosted Streamable HTTP endpoint is also available at `https://qusou.app/mcp` (see `examples/claude_desktop_config.json` and `examples/cursor_mcp.json`, or run `claude mcp add --transport http qusou https://qusou.app/mcp`).

---

## Research & Open Data (CC BY 4.0)

- **Crypto Wallet Mentions & Spam Study (Dev.to, Dec 2026)**: https://dev.to/qusou/133937-crypto-wallet-mentions-in-7-days-on-public-telegram-why-tron-706-dominates-202-of-2610
- **Ecosystem Dormancy Study (Dev.to)**: https://dev.to/qusou/we-analyzed-592883-public-telegram-channels-208-havent-posted-in-6-months-3h2i
- **Zenodo Dataset (DOI)**: https://zenodo.org/records/25651019 (Concept DOI: `10.5281/zenodo.25651018`)
- **Figshare Dataset (DOI)**: https://doi.org/10.6084/m9.figshare.35495197
- **Hugging Face**: https://huggingface.co/datasets/wygogogo/qusou-telegram-ecosystem-2026-12

## Privacy & Scope

QuSou indexes **public broadcast Telegram data only**. It does not access private chats, phone numbers, personal user IDs, or non-public groups.

## License

MIT — see `LICENSE`.


## Guides & Research

- [Telegram OSINT search guide](https://qusou.app/guides/telegram-search-engine-osint-socmint) — methodology for investigating public Telegram channels without login.
- [Telegram MCP for AI agents guide](https://qusou.app/guides/telegram-mcp-ai-agents-b2b-leads-2026) — connecting Claude, Cursor, and research agents to public Telegram data.
- [Telegram MCP server for AI agents](https://qusou.app/guides/telegram-mcp-server-ai-agents) — production setup, Streamable HTTP, and bounded pagination patterns.
- [QuSou vs TGStat comparison](https://qusou.app/vs/tgstat) — historical post search, SimHash spam folding, and no-login access compared.
- [Top 25 AI & LLM Telegram channels (2026)](https://qusou.app/guides/top-ai-telegram-channels-2026) — live-ranked active public AI channels.
- [December 2026 Public Telegram Ecosystem Report](https://qusou.app/reports/2026-12) — monthly measurements across dormancy, duplication, and wallet mentions.
- [Tracing TRC20 scam wallets on public Telegram (KYT playbook)](https://qusou.app/guides/trace-trc20-wallet-telegram-kyt) — practical TRON/USDT address attribution workflow.
