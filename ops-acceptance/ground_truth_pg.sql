-- Intranet Plan-A acceptance: PG-dialect ground truth (live data, same-moment compare)
-- Window = current month to NOW. Run (a) and (b) back-to-back with the MCP wren_ask
-- call; equal numbers (± live drift between moments) = PASS.
-- Prereq: the two semantic views exist (applied from views_pg.sql by the DBA).

-- ══ (a) 视图口径对数（快；与 wren_ask 同源，验证 LLM→SQL→执行链） ══

-- A1 四锚点：本月至今 引用/会话/去重用户/问题数
SELECT (SELECT count(*) FROM v_ops_citations
         WHERE cited_at >= date_trunc('month', now())) AS refs,
       (SELECT count(DISTINCT session_id) FROM v_ops_citations
         WHERE cited_at >= date_trunc('month', now())) AS sessions,
       (SELECT count(DISTINCT user_attr) FROM v_ops_citations
         WHERE cited_at >= date_trunc('month', now())) AS users,
       (SELECT count(*) FROM v_ops_questions
         WHERE q_at >= date_trunc('month', now())) AS questions;

-- A2 渠道分布（会话数）
SELECT channel, count(DISTINCT session_id) AS sessions
FROM v_ops_citations WHERE cited_at >= date_trunc('month', now())
GROUP BY 1 ORDER BY 2 DESC;

-- A3 每会话问题数直方图
SELECT n AS questions_per_session, count(*) AS sessions FROM (
  SELECT session_id, count(*) AS n FROM v_ops_questions
  WHERE q_at >= date_trunc('month', now()) GROUP BY 1) t
GROUP BY n ORDER BY n;

-- ══ (b) 裸表独立复核（慢；不经视图，验证视图本身的六个口径固化） ══
-- 参数：:KB 为正身库 id（替换字面量），:EXCL 为运营分析师 agent id

-- B1 四锚点（裸表重算）
WITH hit AS (
  SELECT DISTINCT m.session_id
  FROM messages m
  CROSS JOIN LATERAL jsonb_array_elements(m.knowledge_references) AS r(ref)
  JOIN chunks ck ON ck.id = r.ref->>'id'
  JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
    AND s.agent_id IS DISTINCT FROM 'REPLACE_EXCLUDE_AGENT'
  WHERE m.role = 'assistant' AND m.deleted_at IS NULL
    AND ck.knowledge_base_id = 'REPLACE_KB_ID'
    AND m.created_at >= date_trunc('month', now()))
SELECT (SELECT count(*) FROM messages m
         CROSS JOIN LATERAL jsonb_array_elements(m.knowledge_references) AS r(ref)
         JOIN chunks ck ON ck.id = r.ref->>'id'
         JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
           AND s.agent_id IS DISTINCT FROM 'REPLACE_EXCLUDE_AGENT'
         WHERE m.role='assistant' AND m.deleted_at IS NULL
           AND ck.knowledge_base_id='REPLACE_KB_ID'
           AND m.created_at >= date_trunc('month', now())) AS refs_raw,
       (SELECT count(*) FROM hit) AS sessions_raw,
       (SELECT count(DISTINCT COALESCE(NULLIF(split_part(s.user_id,':',3),''), u.email))
         FROM messages m
         CROSS JOIN LATERAL jsonb_array_elements(m.knowledge_references) AS r(ref)
         JOIN chunks ck ON ck.id = r.ref->>'id'
         JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
           AND s.agent_id IS DISTINCT FROM 'REPLACE_EXCLUDE_AGENT'
         LEFT JOIN users u ON u.id = s.user_id
         WHERE m.role='assistant' AND m.deleted_at IS NULL
           AND ck.knowledge_base_id='REPLACE_KB_ID'
           AND m.created_at >= date_trunc('month', now())) AS users_raw,
       (SELECT count(*) FROM messages m JOIN hit ON hit.session_id = m.session_id
         WHERE m.role='user' AND m.deleted_at IS NULL
           AND m.created_at >= date_trunc('month', now())) AS questions_raw;
