#!/usr/bin/env node
/**
 * Zero-dependency local stdio MCP server for QuSou (public Telegram search, OSINT & scam check).
 *
 * Implements MCP JSON-RPC 2.0 over stdin/stdout (both newline-delimited JSON-RPC and
 * Content-Length framing). Handshake (`initialize`), `tools/list` (20 bundled schemas),
 * `resources/list`, `prompts/list`, and `ping` run locally with zero network dependency.
 * `tools/call` executes against QUSOU_BASE_URL (default https://qusou.app).
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const VERSION = "0.1.0";
const DEFAULT_BASE = "https://qusou.app";
const DEFAULT_PROTOCOL = "2025-11-25";
const USER_AGENT = `qusou-mcp-npm/${VERSION}`;

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SNAPSHOT_PATH = path.resolve(__dirname, "../qusou_mcp_cli/tools_snapshot.json");

function loadToolsSnapshot() {
  const raw = JSON.parse(fs.readFileSync(SNAPSHOT_PATH, "utf-8"));
  if (Array.isArray(raw)) return raw;
  if (raw && Array.isArray(raw.tools)) return raw.tools;
  return [];
}

function parseRpcResponse(text) {
  const trimmed = text.trim();
  if (trimmed.startsWith("event:") || trimmed.includes("\ndata:")) {
    for (const line of trimmed.split(/\r?\n/)) {
      if (line.startsWith("data:")) {
        return JSON.parse(line.slice(5).trim());
      }
    }
  }
  return JSON.parse(trimmed);
}

async function callBackendMcp(baseUrl, apiKey, name, args, reqId) {
  const headers = {
    "Content-Type": "application/json",
    Accept: "application/json, text/event-stream",
    "User-Agent": USER_AGENT,
  };
  if (apiKey) headers.Authorization = `Bearer ${apiKey}`;

  const resp = await fetch(`${baseUrl.replace(/\/+$/, "")}/mcp`, {
    method: "POST",
    headers,
    body: JSON.stringify({
      jsonrpc: "2.0",
      id: reqId,
      method: "tools/call",
      params: { name, arguments: args },
    }),
  });
  const text = await resp.text();
  if (!resp.ok) {
    throw new Error(`QuSou API HTTP ${resp.status}: ${text.slice(0, 500)}`);
  }
  const parsed = parseRpcResponse(text);
  if (parsed && typeof parsed === "object") {
    parsed.id = reqId;
    return parsed;
  }
  throw new Error("Unexpected non-object JSON-RPC response from QuSou backend API");
}

async function executeTool(baseUrl, apiKey, params, reqId) {
  const name = params?.name;
  const args = params?.arguments && typeof params.arguments === "object" ? params.arguments : {};
  if (typeof name !== "string" || !name) {
    return {
      jsonrpc: "2.0",
      id: reqId,
      error: { code: -32602, message: "Invalid params: missing tool 'name'" },
    };
  }

  if (name === "check_scam_risk") {
    const target = args.target || args.query || args.address;
    if (typeof target === "string" && target.trim()) {
      const qs = new URLSearchParams({ target: target.trim() });
      const headers = { Accept: "application/json", "User-Agent": USER_AGENT };
      if (apiKey) headers.Authorization = `Bearer ${apiKey}`;
      try {
        const resp = await fetch(`${baseUrl.replace(/\/+$/, "")}/api/scam-check?${qs}`, { headers });
        if (resp.ok) {
          const data = await resp.json();
          return {
            jsonrpc: "2.0",
            id: reqId,
            result: {
              content: [{ type: "text", text: JSON.stringify(data, null, 2) }],
              isError: false,
            },
          };
        }
      } catch (err) {
        throw err;
      }
    }
  }

  return callBackendMcp(baseUrl, apiKey, name, args, reqId);
}

async function handleMessage(msg, baseUrl, apiKey) {
  const method = msg?.method;
  const reqId = msg?.id;
  const params = msg?.params && typeof msg.params === "object" ? msg.params : {};

  if (reqId === undefined || reqId === null || (typeof method === "string" && method.startsWith("notifications/"))) {
    return null;
  }
  if (typeof method !== "string") {
    return { jsonrpc: "2.0", id: reqId, error: { code: -32600, message: "Invalid Request: missing method" } };
  }

  if (method === "initialize") {
    const proto = typeof params.protocolVersion === "string" ? params.protocolVersion : DEFAULT_PROTOCOL;
    return {
      jsonrpc: "2.0",
      id: reqId,
      result: {
        protocolVersion: proto,
        capabilities: {
          tools: { listChanged: false },
          resources: { subscribe: false, listChanged: false },
          prompts: { listChanged: false },
        },
        serverInfo: { name: "qusou-mcp", version: VERSION },
        instructions:
          "QuSou local stdio MCP server exposing 20 tools for public Telegram search, OSINT tracing, keyword trends, and crypto scam risk checks (powered by https://qusou.app/api & /mcp; 1,000 free calls/day/IP).",
      },
    };
  }
  if (method === "ping") return { jsonrpc: "2.0", id: reqId, result: {} };
  if (method === "tools/list") return { jsonrpc: "2.0", id: reqId, result: { tools: loadToolsSnapshot() } };
  if (method === "resources/list") return { jsonrpc: "2.0", id: reqId, result: { resources: [] } };
  if (method === "prompts/list") return { jsonrpc: "2.0", id: reqId, result: { prompts: [] } };

  if (method === "tools/call") {
    try {
      return await executeTool(baseUrl, apiKey, params, reqId);
    } catch (err) {
      return {
        jsonrpc: "2.0",
        id: reqId,
        error: { code: -32000, message: err instanceof Error ? err.message : String(err) },
      };
    }
  }

  return { jsonrpc: "2.0", id: reqId, error: { code: -32601, message: `Method not found: ${method}` } };
}

function createParser(onMessage) {
  let buf = Buffer.alloc(0);
  return (chunk) => {
    buf = Buffer.concat([buf, chunk]);
    while (buf.length > 0) {
      // Skip leading CR/LF
      let start = 0;
      while (start < buf.length && (buf[start] === 10 || buf[start] === 13)) start++;
      if (start > 0) buf = buf.subarray(start);
      if (buf.length === 0) return;

      const head = buf.subarray(0, Math.min(buf.length, 32)).toString("ascii").toLowerCase();
      if (head.startsWith("content-length:")) {
        const sep = buf.indexOf("\r\n\r\n");
        const sepLen = sep !== -1 ? 4 : 2;
        const headerEnd = sep !== -1 ? sep : buf.indexOf("\n\n");
        if (headerEnd === -1) return;
        const header = buf.subarray(0, headerEnd).toString("ascii");
        const m = header.match(/content-length:\s*(\d+)/i);
        if (!m) {
          buf = buf.subarray(headerEnd + sepLen);
          continue;
        }
        const len = Number.parseInt(m[1], 10);
        const total = headerEnd + sepLen + len;
        if (buf.length < total) return;
        const body = buf.subarray(headerEnd + sepLen, total).toString("utf-8");
        buf = buf.subarray(total);
        onMessage(JSON.parse(body));
      } else {
        const nl = buf.indexOf("\n");
        if (nl === -1) return;
        const line = buf.subarray(0, nl).toString("utf-8").trim();
        buf = buf.subarray(nl + 1);
        if (line) onMessage(JSON.parse(line));
      }
    }
  };
}

const baseUrl = process.env.QUSOU_BASE_URL || DEFAULT_BASE;
const apiKey = process.env.QUSOU_API_KEY || "";

let queue = Promise.resolve();
const feed = createParser((msg) => {
  queue = queue
    .then(async () => {
      if (!msg || typeof msg !== "object") return;
      const resp = await handleMessage(msg, baseUrl, apiKey);
      if (resp !== null) {
        process.stdout.write(`${JSON.stringify(resp)}\n`);
      }
    })
    .catch((err) => {
      process.stderr.write(`qusou-mcp error: ${err instanceof Error ? err.message : String(err)}\n`);
    });
});

process.stdin.on("data", feed);
process.stdin.on("end", () => {
  queue.finally(() => process.exit(0));
});
