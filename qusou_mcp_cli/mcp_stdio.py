"""Zero-dependency stdio MCP bridge for QuSou Remote MCP (https://qusou.app/mcp).

Supports both newline-delimited JSON-RPC 2.0 (standard MCP stdio transport) and
Content-Length-framed messages. Forwards requests to QUSOU_BASE_URL/mcp when
network access is available, and falls back to the bundled read-only tool
snapshot during offline introspection (e.g., sandboxed registry checks).
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

VERSION = "0.1.2"
DEFAULT_BASE = "https://qusou.app"
DEFAULT_PROTOCOL = "2025-11-25"
USER_AGENT = f"qusou-mcp-stdio/{VERSION}"
SNAPSHOT_PATH = Path(__file__).with_name("tools_snapshot.json")


def _load_tools_snapshot() -> list[dict[str, Any]]:
    try:
        data = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("tools"), list):
            return data["tools"]
    except Exception:
        pass
    return []


def _parse_rpc_response(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if text.startswith("event:") or "\ndata:" in text:
        for line in text.splitlines():
            if line.startswith("data:"):
                return json.loads(line[5:].strip())
    return json.loads(text)


def _forward_mcp(
    base_url: str,
    api_key: str,
    method: str,
    params: dict[str, Any] | None,
    req_id: Any,
    timeout: int = 30,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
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
        base_url.rstrip("/") + "/mcp",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    parsed = _parse_rpc_response(raw)
    if isinstance(parsed, dict):
        parsed["id"] = req_id
        return parsed
    raise ValueError("Unexpected non-object JSON-RPC response from remote MCP")


def _offline_fallback(method: str, params: dict[str, Any] | None, req_id: Any) -> dict[str, Any] | None:
    if method == "initialize":
        proto = DEFAULT_PROTOCOL
        if isinstance(params, dict) and isinstance(params.get("protocolVersion"), str):
            proto = params["protocolVersion"]
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": proto,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "qusou-mcp", "version": VERSION},
                "instructions": (
                    "QuSou MCP provides 20 tools across 684K+ public Telegram entities "
                    "and 72M+ posts (https://qusou.app/developers). Connect with network "
                    "access to execute live queries (1,000 free calls/day/IP)."
                ),
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": _load_tools_snapshot()}}
    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": []}}
    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": []}}
    return None


def _handle_message(msg: dict[str, Any], base_url: str, api_key: str) -> dict[str, Any] | None:
    method = msg.get("method")
    req_id = msg.get("id")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    # Notifications carry no id and expect no response.
    if req_id is None or (isinstance(method, str) and method.startswith("notifications/")):
        return None
    if not isinstance(method, str):
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32600, "message": "Invalid Request: missing method"},
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    try:
        return _forward_mcp(base_url, api_key, method, params, req_id)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        fb = _offline_fallback(method, params, req_id)
        if fb is not None:
            return fb
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32000, "message": f"Remote MCP unreachable: {exc}"},
        }
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:500]
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32000, "message": f"HTTP {exc.code}: {body}"},
        }
    except Exception as exc:  # noqa: BLE001
        fb = _offline_fallback(method, params, req_id)
        if fb is not None:
            return fb
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32603, "message": f"Internal error: {exc}"},
        }


def _read_messages(stream: Any):
    """Yield parsed JSON-RPC message dicts from either NDJSON or Content-Length framing."""
    while True:
        line = stream.readline()
        if not line:
            return
        if isinstance(line, bytes):
            line_text = line.decode("utf-8", errors="replace")
        else:
            line_text = line
        stripped = line_text.strip()
        if not stripped:
            continue
        if stripped.lower().startswith("content-length:"):
            try:
                length = int(stripped.split(":", 1)[1].strip())
            except ValueError:
                continue
            # Drain remaining headers until blank line.
            while True:
                hline = stream.readline()
                if not hline or hline in (b"\r\n", b"\n", "\r\n", "\n"):
                    break
            body = stream.read(length)
            if not body:
                return
            if isinstance(body, bytes):
                body = body.decode("utf-8", errors="replace")
            yield json.loads(body)
        else:
            yield json.loads(stripped)


def main() -> int:
    base_url = os.environ.get("QUSOU_BASE_URL", DEFAULT_BASE)
    api_key = os.environ.get("QUSOU_API_KEY", "")
    stdin = sys.stdin.buffer
    for msg in _read_messages(stdin):
        if not isinstance(msg, dict):
            continue
        resp = _handle_message(msg, base_url, api_key)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
