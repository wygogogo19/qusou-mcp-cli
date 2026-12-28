"""Command-line client for QuSou public Telegram search, scam check, and Remote MCP."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_BASE = "https://qusou.app"
USER_AGENT = "qusou-mcp-cli/0.1.0"


def _get_json(url: str, timeout: int = 20) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _mcp_call(base: str, method: str, params: dict[str, Any] | None = None, api_key: str = "") -> Any:
    payload = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        payload["params"] = params
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "User-Agent": USER_AGENT,
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(
        base.rstrip("/") + "/mcp",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8", errors="replace").strip()
    if raw.startswith("event:") or "\ndata:" in raw:
        for line in raw.splitlines():
            if line.startswith("data:"):
                return json.loads(line[5:].strip())
    return json.loads(raw)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="qusou",
        description="Query QuSou public Telegram search, free scam check, and Remote MCP (https://qusou.app/developers).",
    )
    ap.add_argument("--base-url", default=DEFAULT_BASE, help="QuSou base URL (default: https://qusou.app)")
    ap.add_argument("--api-key", default="", help="Optional prepaid API key for higher MCP limits")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("stats", help="Fetch live public index statistics")
    sub.add_parser("tools", help="List available read-only Remote MCP tools")

    p_search = sub.add_parser("search", help="Search public Telegram posts via Remote MCP")
    p_search.add_argument("query", help="Search keyword or phrase")
    p_search.add_argument("--limit", type=int, default=5, help="Max results (default: 5)")

    p_scam = sub.add_parser("scam-check", help="Check a @channel or TRC20/BTC/EVM address for risk signals")
    p_scam.add_argument("target", help="Channel @username or wallet address")

    args = ap.parse_args(argv)
    try:
        if args.cmd == "stats":
            out = _get_json(f"{args.base_url.rstrip('/')}/api/stats")
        elif args.cmd == "tools":
            out = _mcp_call(args.base_url, "tools/list", {}, api_key=args.api_key)
        elif args.cmd == "search":
            out = _mcp_call(
                args.base_url,
                "tools/call",
                {"name": "search_telegram_posts", "arguments": {"query": args.query, "limit": args.limit}},
                api_key=args.api_key,
            )
        elif args.cmd == "scam-check":
            qs = urllib.parse.urlencode({"target": args.target})
            out = _get_json(f"{args.base_url.rstrip('/')}/api/scam-check?{qs}")
        else:
            ap.error(f"Unknown command: {args.cmd}")
            return 2
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:500]
        print(f"HTTP {exc.code}: {body}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
