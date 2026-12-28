"""Zero-dependency local stdio MCP server for QuSou (public Telegram search, OSINT & scam check).

Implements the Model Context Protocol (MCP) JSON-RPC 2.0 server lifecycle directly
over stdin/stdout (supporting both newline-delimited JSON-RPC and Content-Length
framing). Handshake (`initialize`), tool discovery (`tools/list`), `resources/list`,
`prompts/list`, and `ping` are served locally from the bundled 20-tool schema
(`tools_snapshot.json`). Tool execution (`tools/call`) queries the configured
QuSou HTTP API (`QUSOU_BASE_URL`, default `https://qusou.app`).
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

VERSION = "0.1.3"
DEFAULT_BASE = "https://qusou.app"
DEFAULT_PROTOCOL = "2025-11-25"
USER_AGENT = f"qusou-mcp-stdio/{VERSION}"
SNAPSHOT_PATH = Path(__file__).with_name("tools_snapshot.json")


def _load_tools_snapshot() -> list[dict[str, Any]]:
    data = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("tools"), list):
        return data["tools"]
    return []


def _parse_rpc_response(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if text.startswith("event:") or "\ndata:" in text:
        for line in text.splitlines():
            if line.startswith("data:"):
                return json.loads(line[5:].strip())
    return json.loads(text)


def _get_json(url: str, api_key: str = "", timeout: int = 25) -> Any:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _call_backend_mcp(
    base_url: str,
    api_key: str,
    name: str,
    arguments: dict[str, Any],
    req_id: Any,
    timeout: int = 30,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "jsonrpc": "2.0",
        "id": req_id,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    }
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
    raise ValueError("Unexpected non-object JSON-RPC response from QuSou backend API")


def _execute_tool(
    base_url: str,
    api_key: str,
    params: dict[str, Any],
    req_id: Any,
) -> dict[str, Any]:
    name = params.get("name")
    arguments = params.get("arguments")
    if not isinstance(name, str) or not name:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32602, "message": "Invalid params: missing tool 'name'"},
        }
    if not isinstance(arguments, dict):
        arguments = {}

    # Direct REST dispatch for check_scam_risk when target is supplied
    if name == "check_scam_risk":
        target = arguments.get("target") or arguments.get("query") or arguments.get("address")
        if isinstance(target, str) and target.strip():
            qs = urllib.parse.urlencode({"target": target.strip()})
            try:
                data = _get_json(f"{base_url.rstrip('/')}/api/scam-check?{qs}", api_key=api_key)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=2)}],
                        "isError": False,
                    },
                }
            except urllib.error.HTTPError:
                # Fall through to /mcp backend endpoint if REST route rejects parameter shape
                pass

    return _call_backend_mcp(base_url, api_key, name, arguments, req_id)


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

    # Local MCP server lifecycle & schema introspection (zero network dependency)
    if method == "initialize":
        proto = DEFAULT_PROTOCOL
        if isinstance(params.get("protocolVersion"), str):
            proto = params["protocolVersion"]
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": proto,
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                    "prompts": {"listChanged": False},
                },
                "serverInfo": {"name": "qusou-mcp", "version": VERSION},
                "instructions": (
                    "QuSou local stdio MCP server exposing 20 tools for public Telegram "
                    "search, OSINT tracing, keyword trends, and crypto scam risk checks "
                    "(powered by https://qusou.app/api & /mcp; 1,000 free calls/day/IP)."
                ),
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": _load_tools_snapshot()}}
    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": []}}
    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": []}}

    if method == "tools/call":
        try:
            return _execute_tool(base_url, api_key, params, req_id)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:500]
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32000, "message": f"QuSou API HTTP {exc.code}: {body}"},
            }
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32000, "message": f"QuSou API unreachable: {exc}"},
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32603, "message": f"Internal error: {exc}"},
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def _read_messages(stream: Any):
    """Yield parsed JSON-RPC message dicts from either NDJSON or Content-Length framing."""
    while True:
        line = stream.readline()
        if not line:
            return
        line_text = line.decode("utf-8", errors="replace") if isinstance(line, bytes) else line
        stripped = line_text.strip()
        if not stripped:
            continue
        if stripped.lower().startswith("content-length:"):
            try:
                length = int(stripped.split(":", 1)[1].strip())
            except ValueError:
                continue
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
