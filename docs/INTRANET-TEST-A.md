# Plan-A intranet acceptance — 15-minute runbook (single operator + one DBA action)

Answers "does Plan A have the conditions to succeed" with a six-step pass/fail.
Every step names its expected output and what a failure rules out.

## Step 0 — ferry & load the image
```bash
docker load < wren-ops-mcp-0.3.0.tar.gz && docker images | grep wren-ops-mcp
```
Expected: `wren-ops-mcp   0.3.0`. Fail → delivery channel problem; Plans A/B both blocked.

## Step 1 — the load-bearing unknown: an OpenAI-compatible LLM endpoint
```bash
curl -s -m 10 <LLM_BASE_URL>/chat/completions -H "Authorization: Bearer <key>" \
  -H 'Content-Type: application/json' \
  -d '{"model":"<model>","messages":[{"role":"user","content":"ping"}]}'
```
Expected: JSON with `choices[0].message.content`. Fail → **the critical condition is missing**:
without an intranet vLLM/Ollama-class endpoint AND without egress to a cloud endpoint,
both A and B stall at every `wren_ask`. This is the first thing to establish.

## Step 2 — DBA one-time: read-only role + the two semantic views
Run the SQL from `ops-acceptance/views_pg.sql` (placeholders replaced:
`{{KB_ID}}` = the true ops KB id, `{{EXCLUDE_AGENT}}` = the ops-analyst agent id),
plus the minimal grant:
```sql
CREATE ROLE wern_ro … /* per runbook appendix */ GRANT SELECT ON the 5 modeled tables …
```
Expected: `\dv` lists `v_ops_citations`, `v_ops_questions`. Fail → DBA process is the
blocker (organizational, not technical).

## Step 3 — start the container (fail-fast self-check is the gate)
```bash
docker run -d --name wren-ops-mcp-test --restart no \
  -p 127.0.0.1:9102:9102 --env-file /opt/wren/wren.env wren-ops-mcp:0.3.0
docker logs wren-ops-mcp-test
```
Expected three lines: `SELF-CHECK OK backend=pg (views present)` / `SELF-CHECK OK llm
endpoint configured` / `Uvicorn running …:9102`. Each named failure in the log maps 1:1
to its condition (PG unreachable / views missing / LLM key absent).

## Step 4 — protocol & auth smoke
```bash
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:9102/mcp      # expect 401
curl -s http://127.0.0.1:9102/mcp -H "Authorization: Bearer $MCP_TOKEN" …  # expect tool listing
```

## Step 5 — calibers (zero LLM, proves the semantic layer serves)
MCP `wren_calibers` → expect the four v2 calibers with the self-pollution clause.

## Step 6 — same-moment number verification (the verdict)
Run, back to back, within the same minute:
1. `psql "<kb-db>" -f ops-acceptance/ground_truth_pg.sql` (placeholders replaced; uses the
   current-month window) → note A1's four anchors;
2. MCP `wren_ask`: "本月至今运营知识库的引用量、会话数、去重用户数、问题数各是多少？"
3. Compare. Equal (or ±1 with both取数时刻 recorded) → **Plan A passes**.
   Divergent → run B1 (raw-table independent recomputation): if B1 agrees with psql-A1,
   the views are right and the divergence is drift; if B1 disagrees with A1, the views
   (KB id / excluded agent placeholders) were rendered wrong — recheck Step 2.

## Verdict table
| all green | Plan A stands — switch the test container to `--restart unless-stopped`, wire WeKnora |
| stuck at 1 | no LLM endpoint: the single hard blocker (A and B share it) |
| stuck at 2 | DBA process: Plan B needs no persistent role — fall back to the export route |
| stuck at 3 | per named self-check line (PG net / views / key) |
| 6 divergent | placeholder rendering, per the B1 triage above |
