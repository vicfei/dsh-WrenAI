#!/usr/bin/env python3
"""Container entrypoint: self-check (backend / views / LLM best-effort), optional
view bootstrap (WREN_APPLY_VIEWS=1, pg backend only), then serve MCP."""
import os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

BACKEND = os.environ.get("WREN_BACKEND", "duckdb")
ok = True

def fail(msg):
    global ok; ok = False; print(f"SELF-CHECK FAIL: {msg}", flush=True)

def check_duck():
    import duckdb
    p = os.environ.get("WREN_DUCKDB_PATH", str(ROOT / "ops-acceptance" / "ops_replica.duckdb"))
    con = duckdb.connect(p, read_only=True)
    for v in ("v_ops_citations", "v_ops_questions"):
        if not con.execute("SELECT count(*) FROM information_schema.tables WHERE table_name=?", [v]).fetchone()[0]:
            fail(f"duckdb {p}: view {v} missing")
    print(f"SELF-CHECK OK backend=duckdb ({p})")

def check_pg():
    import pgwire
    dsn = os.environ.get("WREN_PG_DSN", "")
    if not dsn: return fail("WREN_BACKEND=pg requires WREN_PG_DSN")
    con = pgwire.connect(dsn)
    try:
        _, rows = con.query("SELECT count(*) FROM information_schema.views WHERE table_name IN ('v_ops_citations','v_ops_questions')")
        have = rows[0][0]
        if have < 2:
            if os.environ.get("WREN_APPLY_VIEWS") == "1":
                ddl = (ROOT / "ops-acceptance" / "views_pg.sql").read_text()
                ddl = (ddl.replace("{{KB_ID}}", os.environ.get("WREN_KB_ID", ""))
                          .replace("{{EXCLUDE_AGENT}}", os.environ.get("WREN_EXCLUDE_AGENT", "ops-analyst")))
                for stmt in [s.strip() for s in ddl.split(";") if s.strip().upper().startswith("CREATE")]:
                    con.query(stmt)
                print("SELF-CHECK views applied (CREATE OR REPLACE)")
            else:
                fail("pg views missing — set WREN_APPLY_VIEWS=1 or apply ops-acceptance/views_pg.sql by hand")
        else:
            print("SELF-CHECK OK backend=pg (views present)")
    finally:
        con.close()

def check_llm():
    base = (os.environ.get("WREN_LLM_BASE_URL") or os.environ.get("WREN_BASE_URL") or "https://api.deepseek.com").rstrip("/")
    key = os.environ.get("WREN_LLM_API_KEY") or os.environ.get("WREN_API_KEY") or os.environ.get("DEEPSEEK_API_KEY") or ""
    if not key:
        print("SELF-CHECK WARN: no LLM key in env — wren_ask will fail until provided")
    else:
        os.environ.setdefault("WREN_LLM_API_KEY", key)
        os.environ.setdefault("WREN_LLM_BASE_URL", base)
        print(f"SELF-CHECK OK llm endpoint configured ({base})")

if BACKEND == "pg":
    check_pg()
else:
    check_duck()
check_llm()
if not ok:
    sys.exit(2)

from wren_mcp.server import main
main()
