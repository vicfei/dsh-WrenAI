#!/usr/bin/env python3
"""wren-ops-mcp — MCP server exposing the dsh-wrenai semantic layer (M3.1, #30).

Company-intranet consumption shape: one process, backend pinned server-side
(clients pass questions only, never DSNs), Bearer token when MCP_TOKEN is set,
every ask lands in the engine ledger. Tools shell out to scripts/ask.py — the
same surface lib/index.js drives — so engine behavior is identical everywhere.
"""
from __future__ import annotations
import os, subprocess, sys
from pathlib import Path

from fastmcp import FastMCP

ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / "scripts" / "ask.py"
MODEL = os.environ.get("WREN_MODEL", str(ROOT / "ops-acceptance" / "weknora_ops.yaml"))
BACKEND = os.environ.get("WREN_BACKEND", "duckdb")          # duckdb | pg — pinned here, not by clients
DSN = os.environ.get("WREN_PG_DSN", "")
DUCK = os.environ.get("WREN_DUCKDB_PATH", str(ROOT / "ops-acceptance" / "ops_replica.duckdb"))
TOKEN = os.environ.get("MCP_TOKEN", "")                     # empty = auth off (local dev only)
LEDGER = os.environ.get("WREN_LEDGER", str(ROOT / "ops-acceptance" / "ledger.ndjson"))
PORT = int(os.environ.get("WREN_MCP_PORT", "9102"))
ASK_TIMEOUT = int(os.environ.get("WREN_ASK_TIMEOUT_S", "300"))


def _backend_args() -> list[str]:
    if BACKEND == "pg":
        if not DSN:
            raise RuntimeError("WREN_BACKEND=pg requires WREN_PG_DSN")
        return ["--pg", DSN]
    return ["--duckdb", DUCK]


def _run(args: list[str], timeout: int = ASK_TIMEOUT) -> str:
    cmd = [sys.executable, str(ENGINE), "--model", MODEL, *_backend_args(), *args]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=str(ROOT))
    out = r.stdout or ""
    if r.returncode != 0:
        out += f"\n[engine exit {r.returncode}] {r.stderr[-800:]}"
    return out


mcp = FastMCP("wren-ops", instructions=(
    "WeKnora KB-usage ops analytics over the dsh-wrenai semantic layer. "
    "Every answer ships with the calibers (metric definitions, versioned) that produced it."))


@mcp.tool
def wren_ask(question: str, lang: str = "en") -> str:
    """Ask one natural-language question about WeKnora KB usage (ops analytics).

    Returns numbers WITH the versioned calibers that produced them and the SQL
    used (single guarded SELECT). Takes 5-120s (one LLM call + self-heal retry).
    """
    args = ["--ask", question, "--lang", lang, "--ledger", LEDGER]
    return _run(args)


@mcp.tool
def wren_check() -> str:
    """Drift check: do the semantic model's table/column claims still hold against the live backend? (zero LLM)"""
    return _run(["--check"], timeout=120)


@mcp.tool
def wren_calibers() -> str:
    """List the model's metrics with their caliber text and versions. (zero LLM)"""
    return _run(["--calibers-print"], timeout=30)


@mcp.tool
def wren_ledger(action: str = "print", entry_id: str = "", last: int = 10) -> str:
    """Governance surface. action='print' lists the last N recorded asks;
    action='replay' re-executes a recorded ask's SQL through the same guards now
    (numbers + caliber versions side by side). (zero LLM)"""
    if action == "replay":
        if not entry_id:
            return "replay needs entry_id (a wl_XXXXXXXX ledger id; use action='print' to list)"
        return _run(["--replay", entry_id], timeout=120)
    return _run(["--ledger-print", str(last)], timeout=30)


class _BearerAuth:
    """Token gate wrapped as ASGI middleware on the FastMCP HTTP app."""

    def __init__(self, app, token: str):
        self.app, self.token = app, token

    async def __call__(self, scope, receive, send):
        if scope.get("type") == "http" and self.token:
            headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
            if headers.get("authorization") != f"Bearer {self.token}":
                await send({"type": "http.response.start", "status": 401,
                            "headers": [(b"content-type", b"application/json")]})
                await send({"type": "http.response.body",
                            "body": b'{"error":"unauthorized: missing or wrong bearer token"}'})
                return
        await self.app(scope, receive, send)


def main() -> None:
    app = _BearerAuth(mcp.http_app(), TOKEN) if TOKEN else mcp.http_app()
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="info")


if __name__ == "__main__":
    main()
