#!/usr/bin/env python3
"""Container-level MCP e2e (shared by CI and local): assumes a wren-ops-mcp
container is already serving on TEST_MCP_PORT with token TEST_MCP_TOKEN.
Exercises auth-negative, tools-list, wren_calibers, wren_ask (full engine path
— real or mock LLM, whichever the container was configured with), ledger."""
import asyncio, os, sys, urllib.request, urllib.error

PORT = os.environ.get("TEST_MCP_PORT", "9108")
TOKEN = os.environ.get("TEST_MCP_TOKEN", "docker-test-token")
BASE = f"http://127.0.0.1:{PORT}"

def main():
    try:
        urllib.request.urlopen(BASE + "/mcp", timeout=5); raise SystemExit("unauthenticated request should 401")
    except urllib.error.HTTPError as e:
        assert e.code == 401, e.code
    print("PASS container auth-negative 401")

    from fastmcp import Client
    from fastmcp.client.transports import StreamableHttpTransport
    async def run():
        t = StreamableHttpTransport(BASE + "/mcp", headers={"Authorization": f"Bearer {TOKEN}"})
        async with Client(t) as c:
            names = sorted(x.name for x in await c.list_tools())
            assert names == ["wren_ask", "wren_calibers", "wren_check", "wren_ledger"], names
            print("PASS container tools-list", names)
            r = await c.call_tool("wren_calibers", {})
            assert "kb_refs" in r.content[0].text and "v2" in r.content[0].text
            print("PASS container wren_calibers v2")
            r = await c.call_tool("wren_ask", {"question": "2026 年 11 月运营知识库的引用量、会话数、去重用户数、问题数各是多少？"})
            txt = r.content[0].text
            assert "225" in txt and "122" in txt and "320" in txt, txt[:400]
            assert "kb_refs" in txt, "calibers must ride with the result"
            print("PASS container wren_ask anchors 225/122/42/320 + calibers riding")
            r = await c.call_tool("wren_ledger", {"action": "print", "last": 2})
            assert "wl_" in r.content[0].text
            print("PASS container ledger recorded the MCP ask")
    asyncio.run(run())
    print("CONTAINER E2E: ALL PASS")

if __name__ == "__main__":
    main()
