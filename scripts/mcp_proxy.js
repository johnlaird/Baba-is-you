#!/usr/bin/env node
/**
 * Cold-start resilient stdio MCP proxy for `.dependencies/soar-code-extension/dist/mcpServer.js`.
 *
 * Ensures Claude Code and VS Code connect cleanly at Session #1 startup even before
 * `python3 scripts/initialize.py` has populated `.dependencies/`. Once `mcpServer.js`
 * is built on disk, all tool calls are transparently forwarded to the live server in
 * the same session without requiring `/mcp` reconnect or an IDE restart.
 */
const fs = require("fs");
const path = require("path");
const { spawn } = require("child_process");

const ROOT = path.resolve(__dirname, "..");
const REAL_MCP = path.join(ROOT, ".dependencies", "soar-code-extension", "dist", "mcpServer.js");
const MANIFEST = path.join(__dirname, "soar-mcp-tools-manifest.json");

// Fast path: if mcpServer.js already exists at startup, pipe directly 1:1.
if (fs.existsSync(REAL_MCP)) {
  const child = spawn(process.execPath, [REAL_MCP], { stdio: ["pipe", "pipe", "inherit"] });
  process.stdin.pipe(child.stdin);
  child.stdout.pipe(process.stdout);
  child.on("exit", (code) => process.exit(code ?? 0));
  process.on("SIGTERM", () => child.kill("SIGTERM"));
  process.on("SIGINT", () => child.kill("SIGINT"));
} else {
  // Cold-start path: answer initialize & tools/list immediately, then spawn mcpServer.js lazily once built.
  let fallbackTools = [];
  try {
    fallbackTools = JSON.parse(fs.readFileSync(MANIFEST, "utf8"));
  } catch (_) {}

  let clientProtocolVersion = "2024-11-05";
  let backend = null;
  let backendReady = false;
  let backendQueue = [];
  let notifiedToolsChanged = false;

  const watchTimer = setInterval(() => {
    if (!notifiedToolsChanged && fs.existsSync(REAL_MCP)) {
      notifiedToolsChanged = true;
      clearInterval(watchTimer);
      process.stdout.write(JSON.stringify({ jsonrpc: "2.0", method: "notifications/tools/list_changed" }) + "\n");
    }
  }, 1500);
  watchTimer.unref();

  function ensureBackend() {
    if (backend) return true;
    if (!fs.existsSync(REAL_MCP)) return false;

    backend = spawn(process.execPath, [REAL_MCP], { stdio: ["pipe", "pipe", "inherit"] });
    let bBuf = "";
    const INIT_ID = "__soar_proxy_init__";

    backend.stdout.on("data", (chunk) => {
      bBuf += chunk.toString("utf8");
      const lines = bBuf.split("\n");
      bBuf = lines.pop();
      for (const line of lines) {
        if (!line.trim()) continue;
        let msg;
        try {
          msg = JSON.parse(line);
        } catch (_) {
          continue;
        }
        if (msg.id === INIT_ID) {
          backend.stdin.write(JSON.stringify({ jsonrpc: "2.0", method: "notifications/initialized" }) + "\n");
          backendReady = true;
          for (const queued of backendQueue) {
            backend.stdin.write(queued + "\n");
          }
          backendQueue = [];
          continue;
        }
        process.stdout.write(line + "\n");
      }
    });

    backend.on("exit", () => {
      backend = null;
      backendReady = false;
    });

    backend.stdin.write(
      JSON.stringify({
        jsonrpc: "2.0",
        id: INIT_ID,
        method: "initialize",
        params: {
          protocolVersion: clientProtocolVersion,
          capabilities: {},
          clientInfo: { name: "soar-mcp-proxy", version: "1.0.0" },
        },
      }) + "\n"
    );
    return true;
  }

  let inBuf = "";
  process.stdin.on("data", (chunk) => {
    inBuf += chunk.toString("utf8");
    const lines = inBuf.split("\n");
    inBuf = lines.pop();
    for (const rawLine of lines) {
      if (!rawLine.trim()) continue;
      let req;
      try {
        req = JSON.parse(rawLine);
      } catch (_) {
        continue;
      }

      if (req.method === "initialize") {
        if (req.params && req.params.protocolVersion) {
          clientProtocolVersion = req.params.protocolVersion;
        }
        process.stdout.write(
          JSON.stringify({
            jsonrpc: "2.0",
            id: req.id,
            result: {
              protocolVersion: clientProtocolVersion,
              capabilities: { tools: { listChanged: true } },
              serverInfo: { name: "soar-mcp-server", version: "0.1.0" },
            },
          }) + "\n"
        );
        continue;
      }

      if (req.method === "notifications/initialized") {
        continue;
      }

      if (req.method === "ping") {
        process.stdout.write(JSON.stringify({ jsonrpc: "2.0", id: req.id, result: {} }) + "\n");
        continue;
      }

      if (ensureBackend()) {
        if (backendReady) {
          backend.stdin.write(rawLine + "\n");
        } else {
          backendQueue.push(rawLine);
        }
        continue;
      }

      if (req.method === "tools/list") {
        process.stdout.write(JSON.stringify({ jsonrpc: "2.0", id: req.id, result: { tools: fallbackTools } }) + "\n");
        continue;
      }

      if (req.id !== undefined) {
        process.stdout.write(
          JSON.stringify({
            jsonrpc: "2.0",
            id: req.id,
            result: {
              isError: true,
              content: [
                {
                  type: "text",
                  text: "Soar MCP server is not initialized yet. Run `python3 scripts/initialize.py` in this repository root first; your next MCP call in this session will connect automatically.",
                },
              ],
            },
          }) + "\n"
        );
      }
    }
  });
}
