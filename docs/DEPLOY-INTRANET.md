# Intranet deployment — wren-ops-mcp single image (M3, #30)

One image, one OpenAI-compatible LLM endpoint, WeKnora consumes via MCP. No node,
no vector store, no embedding endpoint, no internet (beyond the LLM endpoint if it
is a cloud one).

## Artifact
`dist/wren-ops-mcp-<ver>.tar.gz` (docker-saved, ~100MB) — built by CI on every push
(the `mcp-container-e2e` job both builds and acceptance-tests it against a
deterministic mock LLM: full wren_ask path, zero keys).

## Three steps
```bash
# 1) ferry the tar the same way WeKnora image tars travel, then:
docker load < wren-ops-mcp-0.3.0.tar.gz

# 2) run it (pick ONE backend — pinned server-side, clients never see DSNs)
docker run -d --name wren-ops-mcp -p 127.0.0.1:9102:9102 \
  -e MCP_TOKEN=<a-long-random-token> \
  -e WREN_BACKEND=pg -e WREN_PG_DSN="postgresql://ro_user:***@<weknora-pg>:5432/<kb-db>" \
  -e WREN_KB_ID=76414e83-62fb-4df8-a184-693918ba5972 \
  -e WREN_EXCLUDE_AGENT=ops-analyst -e WREN_APPLY_VIEWS=1 \
  -e WREN_LLM_BASE_URL=<openai-compatible-endpoint> \
  -e WREN_LLM_API_KEY=<key> wren-ops-mcp:0.3.0
# (shipped default backend = duckdb replica for offline demo; PG needs the
#  read-only role; WREN_APPLY_VIEWS=1 creates/replaces the two semantic views,
#  idempotent — or apply ops-acceptance/views_pg.sql by hand)

# 3) WeKnora side (config only, zero code): create the「运营分析师」agent,
#    add MCP tool -> http://<container-host>:9102/mcp, header
#    Authorization: Bearer <the same token>
```

Entrypoint self-check fails fast (exit 2) on: unreachable backend, missing views,
absent LLM key — check `docker logs wren-ops-mcp`.

## Governance
Every MCP ask lands in the engine ledger (`--ledger`, default inside the image at
`ops-acceptance/ledger.ndjson`; mount a volume to persist). `wren_ledger` lists and
`replay`s recorded asks through the same guards; calibers are versioned — caliber
edits are version bumps, never edits-in-place.

## Caliber v2 note
Views exclude the ops-analyst agent's own sessions (`IS DISTINCT FROM`, NULL-safe)
— WeKnora chat sessions asking ops questions do not pollute the next month's
numbers. Anchors on the shipped replica: 225 refs / 122 sessions / 42 users /
320 questions; `python ops-acceptance/reconcile.py` re-verifies 7/7 anytime.

## Acceptance first
Before wiring WeKnora, run `docs/INTRANET-TEST-A.md` (15-minute six-step pass/fail; the image ships it).
