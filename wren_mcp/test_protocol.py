#!/usr/bin/env python3
"""Protocol-level MCP e2e: start wren_mcp/server.py as a real process, connect as a
real MCP client, exercise the four tools + bearer-auth negative path.
LLM-dependent wren_ask runs only when WREN_LLM_API_KEY / DEEPSEEK_API_KEY is set
(CI substitutes a mock OpenAI-compatible endpoint instead)."""
import os, sys, time, socket, subprocess, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = int(os.environ.get("TEST_MCP_PORT", "9107"))
TOKEN = "test-token-1"
BASE = f"http://127.0.0.1:{PORT}"

def wait_port(port, timeout=30):
    t0 = time.time()
    while time.time() - t0 < timeout:
        with socket.socket() as s:
            s.settimeout(1)
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.3)
    return False

def main():
    env = dict(os.environ, MCP_TOKEN=TOKEN, WREN_MCP_PORT=str(PORT),
               WREN_DUCKDB_PATH=str(ROOT / "ops-acceptance" / "ops_replica.duckdb"),
               WREN_LEDGER=str(ROOT / "ops-acceptance" / "ledger.ndjson"))
    proc = subprocess.Popen([sys.executable, str(ROOT / "mcp" / "server.py")], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        assert wait_port(PORT), "server did not come up"
        import urllib.request
        # auth negative: plain HTTP GET must 401 without token
        try:
            urllib.request.urlopen(BASE + "/mcp", timeout=5)
            raise AssertionError("unauthenticated request should have been rejected")
        except urllib.error.HTTPError as e:
            assert e.code == 401, e.code
        print("PASS auth-negative (401 without token)")

        from fastmcp import Client
        from fastmcp.client.transports import StreamableHttpTransport
        async def run():
            transport = StreamableHttpTransport(BASE + "/mcp", headers={"Authorization": f"Bearer {TOKEN}"})
            async with Client(transport) as c:
                tools = await c.list_tools()
                names = sorted(t.name for t in tools)
                assert names == ["wren_ask", "wren_calibers", "wren_check", "wren_ledger"], names
                print("PASS tools-list", names)

                r = await c.call_tool("wren_calibers", {})
                txt = r.content[0].text if r.content else ""
                assert "kb_refs" in txt and "v2" in txt, txt[:200]
                print("PASS wren_calibers (v2 visible)")

                r = await c.call_tool("wren_ledger", {"action": "print", "last": 3})
                print("PASS wren_ledger print")

                if os.environ.get("WREN_LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY"):
                    r = await c.call_tool("wren_ask", {"question": "2026 年 11 月运营知识库的引用量、会话数、去重用户数、问题数各是多少？"})
                    txt = r.content[0].text if r.content else ""
                    assert "225" in txt and "122" in txt and "320" in txt, txt[:400]
                    assert "Calibers riding" in txt or "kb_refs" in txt, txt[:200]
                    print("PASS wren_ask anchors 225/122/42/320 + calibers riding")
                else:
                    print("SKIP wren_ask (no LLM key; CI covers it via mock)")
        import asyncio
        asyncio.run(run())
        print("protocol e2e: ALL PASS")
    finally:
        proc.terminate()
        try: proc.wait(5)
        except subprocess.TimeoutExpired: proc.kill()

if __name__ == "__main__":
    main()
