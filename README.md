# qusou-mcp-cli

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-wygogogo19-qusou-mcp-cli-1b3bc5cc/badge.svg)](https://www.tensorblock.co/mcp/servers/github-wygogogo19-qusou-mcp-cli-1b3bc5cc)

Zero-dependency Python CLI and ready-to-use Remote MCP client configs for **QuSou** — a free, no-login search engine for public Telegram channels, groups, and posts (680K+ public entities, 72M+ recent posts, 13 languages, SimHash deduplication).

- **Remote MCP endpoint**: https://qusou.app/mcp (Streamable HTTP, 20 read-only tools, **1,000 free calls/day/IP**)
- **Developer docs**: https://qusou.app/developers
- **Free scam & wallet risk check**: https://qusou.app/en/safety
- **Open ecosystem datasets (CC BY 4.0)**: https://qusou.app/datasets
- **Global multilingual digest**: https://qusou.app/daily/global
- **Official Telegram Bot**: https://t.me/qusouappbot

## Quick Start (MCP Clients)

Connect Claude Code in one line:

```bash
claude mcp add --transport http qusou https://qusou.app/mcp
```

For **Claude Desktop** or **Cursor**, copy `examples/claude_desktop_config.json` or `examples/cursor_mcp.json`.

## CLI Usage (Python 3.9+, zero dependencies)

```bash
pip install git+https://github.com/wygogogo19/qusou-mcp-cli.git

# Live index stats
qusou stats

# List all read-only MCP tools
qusou tools

# Search public Telegram posts via Remote MCP
qusou search "DeepSeek MCP" --limit 5

# Free scam/risk check for a @channel or TRC20/BTC/EVM address
qusou scam-check "@telegram"
```

You can also run directly without installing:

```bash
python3 -m qusou_mcp_cli.cli stats
```

## Available Data & Research Snapshots

- **Zenodo Dataset (DOI)**: https://zenodo.org/records/25651019 (Concept DOI: `10.5281/zenodo.25651018`)
- **Figshare Dataset (DOI)**: https://doi.org/10.6084/m9.figshare.35495197
- **Hugging Face**: https://huggingface.co/datasets/wygogogo/qusou-telegram-ecosystem-2026-12
- **Ecosystem Dormancy Study (Dev.to)**: https://dev.to/qusou/we-analyzed-592883-public-telegram-channels-208-havent-posted-in-6-months-3h2i

## Privacy & Scope

QuSou indexes **public broadcast Telegram data only**. It does not access private chats, phone numbers, personal user IDs, or non-public groups.

## License

MIT — see `LICENSE`.
