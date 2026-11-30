# WeKnora 运营库月报（2026-11）
> 触发语句：出 11 月运营库月报
> 取数时刻：2026-11-30 19:46:06 （活系统 ±1 漂移，以本时刻为准——口径 4）
> 数据源：ops_replica.duckdb（生产形态复刻；生产通路=只读直连或导出，见 COVERAGE.md）


## 一、按天引用

```sql
SELECT DATE(cited_at) AS day, COUNT(*) AS citation_count FROM v_ops_citations WHERE cited_at >= TIMESTAMP '2026-11-01 00:00:00' AND cited_at < TIMESTAMP '2026-12-01 00:00:00' GROUP BY DATE(cited_at) ORDER BY day
```
| day | citation_count |
|---|---|
| 2026-11-01 | 15 |
| 2026-11-02 | 5 |
| 2026-11-03 | 15 |
| 2026-11-04 | 6 |
| 2026-11-05 | 7 |
| 2026-11-06 | 6 |
| 2026-11-07 | 5 |
| 2026-11-08 | 11 |
| 2026-11-09 | 9 |
| 2026-11-10 | 9 |
| 2026-11-11 | 7 |
| 2026-11-12 | 2 |
| 2026-11-13 | 16 |
| 2026-11-14 | 4 |
| 2026-11-15 | 6 |
| 2026-11-16 | 7 |
| 2026-11-17 | 7 |
| 2026-11-18 | 11 |
| 2026-11-19 | 16 |
| 2026-11-20 | 4 |
| 2026-11-21 | 4 |
| 2026-11-22 | 6 |
| 2026-11-23 | 9 |
| 2026-11-24 | 3 |
| 2026-11-25 | 3 |
| 2026-11-26 | 8 |
| 2026-11-27 | 5 |
| 2026-11-28 | 4 |
| 2026-11-29 | 5 |
| 2026-11-30 | 10 |

## 二、总量与会话

```sql
SELECT COUNT(*) AS citation_cnt, COUNT(DISTINCT session_id) AS session_cnt, COUNT(DISTINCT user_attr) AS user_cnt, (SELECT COUNT(*) FROM v_ops_questions q WHERE q.q_at >= TIMESTAMP '2026-11-01' AND q.q_at < TIMESTAMP '2026-12-01') AS question_cnt FROM v_ops_citations c WHERE c.cited_at >= TIMESTAMP '2026-11-01' AND c.cited_at < TIMESTAMP '2026-12-01'
```
| citation_cnt | session_cnt | user_cnt | question_cnt |
|---|---|---|---|
| 225 | 122 | 42 | 320 |

## 三、渠道分布

```sql
SELECT channel, COUNT(DISTINCT session_id) AS sessions FROM v_ops_questions WHERE q_at >= TIMESTAMP '2026-11-01 00:00:00' AND q_at < TIMESTAMP '2026-12-01 00:00:00' GROUP BY channel ORDER BY sessions DESC
```
| channel | sessions |
|---|---|
| web | 66 |
| api_signed_token | 45 |
| api_key | 11 |

## 四、形态分布

```sql
SELECT COALESCE(agent_id, '(none)') AS agent, COUNT(DISTINCT session_id) AS session_cnt FROM v_ops_questions WHERE q_at >= TIMESTAMP '2026-11-01 00:00:00' AND q_at < TIMESTAMP '2026-12-01 00:00:00' GROUP BY COALESCE(agent_id, '(none)') ORDER BY session_cnt DESC
```
| agent | session_cnt |
|---|---|
| data-analysis | 46 |
| (none) | 39 |
| builtin-smart-reasoning | 37 |

## 五、用户归因 TOP

```sql
SELECT user, COUNT(*) AS citation_count FROM v_ops_citations WHERE cited_at >= TIMESTAMP '2026-11-01 00:00:00' AND cited_at < TIMESTAMP '2026-12-01 00:00:00' GROUP BY user ORDER BY citation_count DESC LIMIT 10
```
| user | citation_count |
|---|---|
| duckdb | 225 |

## 六、会话深度分布

```sql
SELECT q_cnt AS questions_per_session, COUNT(*) AS session_count FROM (SELECT session_id, COUNT(*) AS q_cnt FROM v_ops_questions WHERE q_at >= TIMESTAMP '2026-11-01 00:00:00' AND q_at < TIMESTAMP '2026-12-01 00:00:00' GROUP BY session_id) t GROUP BY q_cnt ORDER BY q_cnt
```
| questions_per_session | session_count |
|---|---|
| 1 | 43 |
| 2 | 26 |
| 3 | 19 |
| 4 | 22 |
| 5 | 4 |
| 6 | 4 |
| 8 | 2 |
| 10 | 2 |

## 七、深挖会话清单（≥3 问）

```sql
SELECT session_id, COUNT(*) AS question_count, MIN(user_attr) AS user_attr FROM v_ops_questions WHERE q_at >= TIMESTAMP '2026-11-01 00:00:00' AND q_at < TIMESTAMP '2026-12-01 00:00:00' GROUP BY session_id HAVING COUNT(*) >= 3 ORDER BY question_count DESC LIMIT 15
```
| session_id | question_count | user_attr |
|---|---|---|
| sess-0011-f | 10 | UM00025 |
| sess-0115-d | 10 | UM00006 |
| sess-0072-b | 8 | UM00010 |
| sess-0089-c | 8 | usernat-native-05@weknora.local |
| sess-0116-b | 6 | UM00035 |
| sess-0113-a | 6 | UM00010 |
| sess-0136-f | 6 | UM00012 |
| sess-0006-b | 6 | UM00007 |
| sess-0123-a | 5 | usernat-native-06@weknora.local |
| sess-0026-b | 5 | UM00006 |
| sess-0017-e | 5 | UM00016 |
| sess-0056-a | 5 | UM00021 |
| sess-0050-d | 4 | usernat-native-06@weknora.local |
| sess-0055-b | 4 | UM00002 |
| sess-0042-e | 4 | usernat-native-01@weknora.local |

---
*口径随行：引用=assistant 行 knowledge_references 元素经 chunks 归属正身 KB（76414e83…），同名幽灵库不计；问题数=会话归因口径；用户=UM 三段串第三段/email 回退；渠道=owner_auth_source（channel 字段不可信）；一切行 deleted_at IS NULL。模型与口径版本：ops-acceptance/weknora_ops.yaml v1*
