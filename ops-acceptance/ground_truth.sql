-- Ground-truth acceptance SQL v2 (wsl2 brief 2026-11-30 six rules + 7th pitfall session-attribution
-- + v2 self-pollution exclusion: ops-analyst agent rows excluded, NULL-safe; DuckDB dialect)
-- KB 身份：chunks.knowledge_base_id = '76414e83-62fb-4df8-a184-693918ba5972'
-- 一切行 deleted_at IS NULL；问题行 role='user'；引用=assistant 行 knowledge_references 数组元素
-- 用户 = COALESCE(NULLIF(split_part(user_id,':',3),''), users.email)；渠道只认 sessions.owner_auth_source

-- S1 按天引用（月报第 1 段）
SELECT date_trunc('day', m.created_at)::DATE AS d, count(*) AS refs
FROM messages m, UNNEST(json_extract_string(m.knowledge_references, '$[*].id')) AS u(cid)
JOIN chunks ck ON ck.id = u.cid
JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
  AND s.agent_id IS DISTINCT FROM 'ops-analyst'  -- v2: self-pollution exclusion
WHERE m.role = 'assistant' AND m.deleted_at IS NULL
  AND ck.knowledge_base_id = '76414e83-62fb-4df8-a184-693918ba5972'
  AND m.created_at >= TIMESTAMP '2026-11-01' AND m.created_at < TIMESTAMP '2026-12-01'
GROUP BY 1 ORDER BY 1;

-- S2 总量会话（月报第 2 段）：当月内该 KB 有引用产出的去重会话
SELECT count(DISTINCT m.session_id) AS qa_sessions
FROM messages m, UNNEST(json_extract_string(m.knowledge_references, '$[*].id')) AS u(cid)
JOIN chunks ck ON ck.id = u.cid
JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
  AND s.agent_id IS DISTINCT FROM 'ops-analyst'  -- v2: self-pollution exclusion
WHERE m.role = 'assistant' AND m.deleted_at IS NULL
  AND ck.knowledge_base_id = '76414e83-62fb-4df8-a184-693918ba5972'
  AND m.created_at >= TIMESTAMP '2026-11-01' AND m.created_at < TIMESTAMP '2026-12-01';

-- S3 渠道分布（月报第 3 段，owner_auth_source 口径）
SELECT s.owner_auth_source AS chan, count(DISTINCT m.session_id) AS sess
FROM messages m, UNNEST(json_extract_string(m.knowledge_references, '$[*].id')) AS u(cid)
JOIN chunks ck ON ck.id = u.cid
JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
  AND s.agent_id IS DISTINCT FROM 'ops-analyst'  -- v2: self-pollution exclusion
WHERE m.role = 'assistant' AND m.deleted_at IS NULL
  AND ck.knowledge_base_id = '76414e83-62fb-4df8-a184-693918ba5972'
  AND m.created_at >= TIMESTAMP '2026-11-01' AND m.created_at < TIMESTAMP '2026-12-01'
GROUP BY 1 ORDER BY 2 DESC;

-- S4 用户归因（月报第 5 段）：UM 账号 = 三段串第三段，原生用户回退 users.email
SELECT COALESCE(NULLIF(split_part(s.user_id, ':', 3), ''), u.email) AS usr,
       count(*) AS refs
FROM messages m, UNNEST(json_extract_string(m.knowledge_references, '$[*].id')) AS u(cid)
JOIN chunks ck ON ck.id = u.cid
JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
  AND s.agent_id IS DISTINCT FROM 'ops-analyst'  -- v2: self-pollution exclusion
LEFT JOIN users u ON u.id = s.user_id
WHERE m.role = 'assistant' AND m.deleted_at IS NULL
  AND ck.knowledge_base_id = '76414e83-62fb-4df8-a184-693918ba5972'
  AND m.created_at >= TIMESTAMP '2026-11-01' AND m.created_at < TIMESTAMP '2026-12-01'
GROUP BY 1 ORDER BY 2 DESC LIMIT 10;

-- S5 形态分布（月报第 4 段，agent 维度）
SELECT COALESCE(s.agent_id, '(none)') AS ag, count(DISTINCT m.session_id) AS sess
FROM messages m, UNNEST(json_extract_string(m.knowledge_references, '$[*].id')) AS u(cid)
JOIN chunks ck ON ck.id = u.cid
JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
  AND s.agent_id IS DISTINCT FROM 'ops-analyst'  -- v2: self-pollution exclusion
WHERE m.role = 'assistant' AND m.deleted_at IS NULL
  AND ck.knowledge_base_id = '76414e83-62fb-4df8-a184-693918ba5972'
  AND m.created_at >= TIMESTAMP '2026-11-01' AND m.created_at < TIMESTAMP '2026-12-01'
GROUP BY 1 ORDER BY 2 DESC;

-- D1 每会话问题数直方图（深度分布①）——会话归因口径：先取 11 月内 assistant 引用命中正身 KB 的会话集，
-- 再数这些会话里的 role='user' 行（user 行不携带引用，行级 unnest 会把问题行全丢掉——wsl2 坑清单之外的第 7 坑）
WITH hit AS (
  SELECT DISTINCT m.session_id
  FROM messages m, UNNEST(json_extract_string(m.knowledge_references, '$[*].id')) AS u(cid)
  JOIN chunks ck ON ck.id = u.cid
  JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
  AND s.agent_id IS DISTINCT FROM 'ops-analyst'  -- v2: self-pollution exclusion
  WHERE m.role = 'assistant' AND m.deleted_at IS NULL
    AND ck.knowledge_base_id = '76414e83-62fb-4df8-a184-693918ba5972'
    AND m.created_at >= TIMESTAMP '2026-11-01' AND m.created_at < TIMESTAMP '2026-12-01'
)
SELECT n, count(*) AS sessions FROM (
  SELECT m.session_id, count(*) AS n
  FROM messages m JOIN hit ON hit.session_id = m.session_id
  WHERE m.role = 'user' AND m.deleted_at IS NULL
    AND m.created_at >= TIMESTAMP '2026-11-01' AND m.created_at < TIMESTAMP '2026-12-01'
  GROUP BY m.session_id
) t GROUP BY n ORDER BY n;

-- D2 深挖会话清单（≥3 问，含 UM）
WITH hit AS (
  SELECT DISTINCT m.session_id
  FROM messages m, UNNEST(json_extract_string(m.knowledge_references, '$[*].id')) AS u(cid)
  JOIN chunks ck ON ck.id = u.cid
  JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
  AND s.agent_id IS DISTINCT FROM 'ops-analyst'  -- v2: self-pollution exclusion
  WHERE m.role = 'assistant' AND m.deleted_at IS NULL
    AND ck.knowledge_base_id = '76414e83-62fb-4df8-a184-693918ba5972'
    AND m.created_at >= TIMESTAMP '2026-11-01' AND m.created_at < TIMESTAMP '2026-12-01'
), qs AS (
  SELECT m.session_id, count(*) AS n
  FROM messages m JOIN hit ON hit.session_id = m.session_id
  WHERE m.role = 'user' AND m.deleted_at IS NULL
    AND m.created_at >= TIMESTAMP '2026-11-01' AND m.created_at < TIMESTAMP '2026-12-01'
  GROUP BY m.session_id HAVING count(*) >= 3
)
SELECT qs.session_id, qs.n, COALESCE(NULLIF(split_part(s.user_id, ':', 3), ''), u.email) AS usr
FROM qs JOIN sessions s ON s.id = qs.session_id
LEFT JOIN users u ON u.id = s.user_id
ORDER BY qs.n DESC LIMIT 15;

-- D3 汇总核对（对账锚点）——问题总数=直方图会话数与问题数之和（自洽检查）
WITH hit AS (
  SELECT DISTINCT m.session_id
  FROM messages m, UNNEST(json_extract_string(m.knowledge_references, '$[*].id')) AS u(cid)
  JOIN chunks ck ON ck.id = u.cid
  JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
  AND s.agent_id IS DISTINCT FROM 'ops-analyst'  -- v2: self-pollution exclusion
  WHERE m.role = 'assistant' AND m.deleted_at IS NULL
    AND ck.knowledge_base_id = '76414e83-62fb-4df8-a184-693918ba5972'
    AND m.created_at >= TIMESTAMP '2026-11-01' AND m.created_at < TIMESTAMP '2026-12-01'
)
SELECT
  (SELECT count(*) FROM messages m, UNNEST(json_extract_string(m.knowledge_references, '$[*].id')) AS u(cid)
   JOIN chunks ck ON ck.id = u.cid
   JOIN sessions s ON s.id=m.session_id AND s.deleted_at IS NULL
   AND s.agent_id IS DISTINCT FROM 'ops-analyst'  -- v2
   WHERE m.role='assistant' AND m.deleted_at IS NULL
     AND ck.knowledge_base_id='76414e83-62fb-4df8-a184-693918ba5972'
     AND m.created_at >= TIMESTAMP '2026-11-01' AND m.created_at < TIMESTAMP '2026-12-01') AS refs,
  (SELECT count(*) FROM hit) AS sess,
  (SELECT count(DISTINCT COALESCE(NULLIF(split_part(s.user_id,':',3),''), u.email))
   FROM messages m, UNNEST(json_extract_string(m.knowledge_references, '$[*].id')) AS u(cid)
   JOIN chunks ck ON ck.id = u.cid
   JOIN sessions s ON s.id=m.session_id AND s.deleted_at IS NULL
   AND s.agent_id IS DISTINCT FROM 'ops-analyst'  -- v2
   LEFT JOIN users u ON u.id=s.user_id
   WHERE m.role='assistant' AND m.deleted_at IS NULL
     AND ck.knowledge_base_id='76414e83-62fb-4df8-a184-693918ba5972'
     AND m.created_at >= TIMESTAMP '2026-11-01' AND m.created_at < TIMESTAMP '2026-12-01') AS users,
  (SELECT count(*) FROM messages m JOIN hit ON hit.session_id = m.session_id
   WHERE m.role='user' AND m.deleted_at IS NULL
     AND m.created_at >= TIMESTAMP '2026-11-01' AND m.created_at < TIMESTAMP '2026-12-01') AS questions;
