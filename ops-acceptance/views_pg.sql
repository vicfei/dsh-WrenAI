-- Production PG semantic views (v2) — template. Placeholders rendered at container
-- start by mcp/entrypoint.py when WREN_APPLY_VIEWS=1 (idempotent CREATE OR REPLACE):
--   {{KB_ID}}          the true ops KB id (ghost same-name KBs excluded by construction)
--   {{EXCLUDE_AGENT}}  the ops-analyst agent_id excluded by caliber v2 (NULL-safe)
CREATE OR REPLACE VIEW v_ops_citations AS
SELECT m.id AS msg_id, m.session_id, m.created_at AS cited_at,
       ck.knowledge_base_id AS kb_id, ref->>'id' AS chunk_id,
       COALESCE(NULLIF(split_part(s.user_id, ':', 3), ''), su.email) AS user_attr,
       s.owner_auth_source AS channel, COALESCE(s.agent_id, '(none)') AS agent_id
FROM messages m
CROSS JOIN LATERAL jsonb_array_elements(m.knowledge_references) AS refs(ref)
JOIN chunks ck ON ck.id = ref->>'id'
JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
  AND s.agent_id IS DISTINCT FROM '{{EXCLUDE_AGENT}}'
LEFT JOIN users su ON su.id = s.user_id
WHERE m.role = 'assistant' AND m.deleted_at IS NULL
  AND ck.knowledge_base_id = '{{KB_ID}}';

CREATE OR REPLACE VIEW v_ops_questions AS
WITH hit AS (
  SELECT DISTINCT m.session_id
  FROM messages m
  CROSS JOIN LATERAL jsonb_array_elements(m.knowledge_references) AS refs(ref)
  JOIN chunks ck ON ck.id = ref->>'id'
  JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
    AND s.agent_id IS DISTINCT FROM '{{EXCLUDE_AGENT}}'
  WHERE m.role = 'assistant' AND m.deleted_at IS NULL
    AND ck.knowledge_base_id = '{{KB_ID}}')
SELECT m.id AS msg_id, m.session_id, m.created_at AS q_at,
       COALESCE(NULLIF(split_part(s.user_id, ':', 3), ''), su.email) AS user_attr,
       s.owner_auth_source AS channel, COALESCE(s.agent_id, '(none)') AS agent_id
FROM messages m JOIN hit ON hit.session_id = m.session_id
JOIN sessions s ON s.id = m.session_id AND s.deleted_at IS NULL
LEFT JOIN users su ON su.id = s.user_id
WHERE m.role = 'user' AND m.deleted_at IS NULL;
