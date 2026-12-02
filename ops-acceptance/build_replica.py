#!/usr/bin/env python3
"""Build ops_replica.duckdb — a production-shape replica of the WeKnora KB-usage schema
for semantic-layer acceptance (wsl2 task brief 2026-11-30).

Encodes all six caliber pitfalls wsl2 hit in production:
  1. UM user_id three-segment strings (api_external_user:1:UM账号) + native users (uuid→users.email)
  2. channel column present and MISLEADING (java-embedded rows can land channel='web');
     owner_auth_source is the only trustworthy channel
  3. questions = role='user'; citations ride assistant rows' knowledge_references jsonb
  4. soft-deleted rows (deleted_at) sprinkled in — every query must filter
  5. five ghost same-name KBs (Sep created_at, some soft-deleted) — attribution must pin
     the true KB 76414e83-62fb-4df8-a184-693918ba5972 via chunks.knowledge_base_id
  6. single primary caliber: DB numbers; no log-based numbers in this replica
Synthetic Nov-2026 data, seeded; ground truth computed by ground_truth.sql in this dir.
"""
import duckdb, random, json, datetime as dt, os
random.seed(20261130)
D = os.path.dirname(os.path.abspath(__file__))
db = os.path.join(D, "ops_replica.duckdb")
if os.path.exists(db): os.remove(db)
con = duckdb.connect(db)
KB = "76414e83-62fb-4df8-a184-693918ba5972"

for stmt in [
    "CREATE TABLE knowledge_bases (id VARCHAR PRIMARY KEY, name VARCHAR, created_at TIMESTAMP, deleted_at TIMESTAMP)",
    "CREATE TABLE sessions (id VARCHAR PRIMARY KEY, user_id VARCHAR, owner_auth_source VARCHAR, channel VARCHAR, agent_id VARCHAR, created_at TIMESTAMP, deleted_at TIMESTAMP)",
    "CREATE TABLE messages (id VARCHAR PRIMARY KEY, session_id VARCHAR, role VARCHAR, knowledge_references VARCHAR, created_at TIMESTAMP, deleted_at TIMESTAMP)",
    "CREATE TABLE users (id VARCHAR PRIMARY KEY, email VARCHAR)",
    "CREATE TABLE chunks (id VARCHAR PRIMARY KEY, knowledge_base_id VARCHAR)",
]:
    con.execute(stmt)

# KBs: true ops KB + 5 same-name ghosts (pitfall 5)
con.execute("INSERT INTO knowledge_bases VALUES (?, '运营知识库', TIMESTAMP '2025-08-01', NULL)", [KB])
ghosts = []
for i, day in enumerate(["2025-09-21","2025-09-21","2025-09-23","2025-09-23","2025-09-21"]):
    gid = f"ghost-{i:02d}-{'a' if i%2 else 'b'}9e-4f8b-9c1d-{'%012d' % i}"
    ghosts.append(gid)
    deleted = dt.datetime(2025,10,1) if i < 3 else None
    con.execute("INSERT INTO knowledge_bases VALUES (?, '运营知识库', ?, ?)",
                [gid, dt.datetime.strptime(day, "%Y-%m-%d"), deleted])
# chunks: 30 true-KB chunks, 15 ghost chunks (references pointing at ghosts must NOT count)
chunks = [(f"ck-true-{i:03d}", KB) for i in range(30)] + [(f"ck-ghost-{i:03d}", ghosts[i % 5]) for i in range(15)]
con.executemany("INSERT INTO chunks VALUES (?, ?)", chunks)

# users + sessions (pitfall 1: UM 三段串 vs native uuid→email)
ums = [f"UM{i:05d}" for i in range(1, 41)]
for u in ums: con.execute("INSERT INTO users VALUES (?, ?)", [f"nat-{u}", f"{u.lower()}@corp.example"])
natives = [f"nat-native-{i:02d}" for i in range(1, 7)]
for n in natives: con.execute("INSERT INTO users VALUES (?, ?)", [n, f"user{n}@weknora.local"])

agents = ["builtin-smart-reasoning", "data-analysis", None]
sources = ["web", "api_signed_token", "api_key"]
session_ids, sessions_rows = [], []
for i in range(150):
    sid = f"sess-{i:04d}-{random.choice('abcdef')}"
    session_ids.append(sid)
    um = random.choice(ums) if random.random() < 0.86 else None
    uid = f"api_external_user:1:{um}" if um else random.choice(natives)
    src = random.choices(sources, weights=[55, 35, 10])[0]
    # pitfall 2: java-embedded (api_signed_token) rows often carry channel='web'
    ch = "web" if src != "web" and random.random() < 0.6 else random.choice(["web", "miniprogram"])
    day = random.randint(1, 30)
    created = dt.datetime(2026, 11, day, random.randint(8, 21), random.randint(0, 59))
    deleted = dt.datetime(2026, 11, min(30, day + 2)) if random.random() < 0.02 else None  # pitfall 4
    sessions_rows.append((sid, uid, src, ch, random.choice(agents), created, deleted))
con.executemany("INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?, ?)", sessions_rows)

# messages: 1-10 questions per session; assistant rows ~93% carry citations (pitfall 3+4)
msg_rows, nq = [], 0

def ref_json(chunk_id, seq):
    return json.dumps([{"id": chunk_id, "seq": seq, "score": round(random.uniform(0.3, 0.95), 4),
                        "end_at": random.randint(500, 9000), "content": "chunk text …"}])
# ── M3.2: ops-analyst self-pollution rows (deterministic, excluded by v2 views) ──
OPS_AG = "ops-analyst"
ops_sessions = []
for i in range(5):
    sid = f"sess-ops-{i:02d}"
    created = dt.datetime(2026, 11, 15 + i, 10, 0)
    ops_sessions.append((sid, "api_external_user:1:OPSAGENT", "web", "web", OPS_AG, created, None))
    for k in range(2):
        t = created + dt.timedelta(minutes=k * 5)
        msg_rows.append((f"msg-{sid}-{k}-q", sid, "user", None, t, None))
        msg_rows.append((f"msg-{sid}-{k}-a", sid, "assistant",
                         json.dumps([{"id": f"ck-true-{i:03d}", "seq": k, "score": 0.5,
                                      "end_at": 1000, "content": "ops-analyst self-citation"}]),
                         t + dt.timedelta(seconds=10), None))
con.executemany("INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?, ?)", ops_sessions)

for sid, uid, src, ch, agent, created, deleted in sessions_rows:
    if agent == OPS_AG:
        continue  # ops-analyst messages come only from the deterministic injection block
    n = random.choices([1,2,3,4,5,6,8,10], weights=[42,20,12,9,4,2,2,1])[0]
    nq += n
    for k in range(n):
        t = created + dt.timedelta(minutes=k * random.randint(2, 9))
        msg_rows.append((f"msg-{sid}-{k}-q", sid, "user", None, t, None))
        has_ref = random.random() < 0.93
        # 60% true-KB chunks, 40% ghost chunks — attribution must filter
        ck = random.choice(chunks)
        refs = ref_json(ck[0], k) if has_ref else None
        t2 = t + dt.timedelta(seconds=random.randint(3, 30))
        msg_rows.append((f"msg-{sid}-{k}-a", sid, "assistant", refs, t2, None))
con.executemany("INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?)", msg_rows)
con.close()
print(f"replica built: {db} — sessions={len(sessions_rows)} msgs={len(msg_rows)} user-questions={nq}")
print(f"ground truth: run ground_truth.sql (duckdb) and compare to reconcile.py expectations")

# ── semantic views: the six pitfalls, structurally encoded ──────────────────
# (semantic-layer materialization — in production these live as SQL views over
#  the live DB, owned by the semantic layer repo; the agent only sees these)
con = duckdb.connect(db)
con.execute("""
CREATE VIEW v_ops_citations AS
SELECT m.id AS msg_id, m.session_id, m.created_at AS cited_at,
       ck.knowledge_base_id AS kb_id, u.cid AS chunk_id,
       COALESCE(NULLIF(split_part(s.user_id, ':', 3), ''), su.email) AS user_attr,
       s.owner_auth_source AS channel, COALESCE(s.agent_id, '(none)') AS agent_id
FROM messages m, UNNEST(json_extract_string(m.knowledge_references, '$[*].id')) AS u(cid)
JOIN chunks ck ON ck.id = u.cid
JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
  AND s.agent_id IS DISTINCT FROM 'ops-analyst'  -- v2: self-pollution exclusion (NULL-safe)
LEFT JOIN users su ON su.id = s.user_id
WHERE m.role = 'assistant' AND m.deleted_at IS NULL
  AND ck.knowledge_base_id = '76414e83-62fb-4df8-a184-693918ba5972'
""")
con.execute("""
CREATE VIEW v_ops_questions AS
WITH hit AS (
  SELECT DISTINCT m.session_id
  FROM messages m, UNNEST(json_extract_string(m.knowledge_references, '$[*].id')) AS u(cid)
  JOIN chunks ck ON ck.id = u.cid
  JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
  WHERE m.role = 'assistant' AND m.deleted_at IS NULL
    AND ck.knowledge_base_id = '76414e83-62fb-4df8-a184-693918ba5972')
SELECT m.id AS msg_id, m.session_id, m.created_at AS q_at,
       COALESCE(NULLIF(split_part(s.user_id, ':', 3), ''), su.email) AS user_attr,
       s.owner_auth_source AS channel, COALESCE(s.agent_id, '(none)') AS agent_id
FROM messages m JOIN hit ON hit.session_id = m.session_id
JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
  AND s.agent_id IS DISTINCT FROM 'ops-analyst'  -- v2: self-pollution exclusion (NULL-safe)
LEFT JOIN users su ON su.id = s.user_id
WHERE m.role = 'user' AND m.deleted_at IS NULL
""")
con.close()
print("semantic views added: v_ops_citations, v_ops_questions")
