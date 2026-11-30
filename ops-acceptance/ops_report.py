#!/usr/bin/env python3
"""One sentence in, November ops monthly report out (seven fixed segments).

The seven segments are a fixed SOP (wsl2's monthly script v1.1 shape) — the
orchestration is deterministic on purpose; the AGENT part is per-segment: each
segment is one natural-language question answered autonomously through the
semantic layer (LLM -> SQL via calibers -> guarded execute).

Usage: python3 ops_report.py ["一句自然语言"]   (default: the standard sentence)
"""
import subprocess, sys, os, datetime, re
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ASK = [sys.executable, os.path.join(ROOT, "scripts", "ask.py"),
       "--duckdb", os.path.join(HERE, "ops_replica.duckdb"),
       "--model", os.path.join(HERE, "weknora_ops.yaml"), "--lang", "en"]
SEGMENTS = [
    ("一、按天引用",
     "2026 年 11 月运营知识库每天的引用量（按天列表）"),
    ("二、总量与会话",
     "2026 年 11 月运营知识库的引用量、会话数、去重用户数、问题数各是多少？"),
    ("三、渠道分布",
     "2026 年 11 月运营知识库按渠道的会话数分布（渠道用 owner_auth_source 口径）"),
    ("四、形态分布",
     "2026 年 11 月运营知识库按形态（agent）的会话数分布"),
    ("五、用户归因 TOP",
     "2026 年 11 月引用量最高的前 10 个用户（用户用 UM 账号口径）"),
    ("六、会话深度分布",
     "2026 年 11 月运营知识库每会话问题数分布直方图：每个问题数档位（1 问、2 问、…）各有多少会话"),
    ("七、深挖会话清单（≥3 问）",
     "2026 年 11 月运营知识库中问题数不少于 3 的会话清单（会话 ID、问题数、用户），按问题数降序取前 15"),
]
def main():
    sentence = sys.argv[1] if len(sys.argv) > 1 else "出 11 月运营库月报"
    now = datetime.datetime.now()
    print(f"# WeKnora 运营库月报（2026-11）")
    print(f"> 触发语句：{sentence}")
    print(f"> 取数时刻：{now:%Y-%m-%d %H:%M:%S %Z}（活系统 ±1 漂移，以本时刻为准——口径 4）")
    print(f"> 数据源：ops_replica.duckdb（生产形态复刻；生产通路=只读直连或导出，见 COVERAGE.md）\n")
    for title, q in SEGMENTS:
        print(f"\n## {title}\n")
        r = subprocess.run(ASK + ["--ask", q], capture_output=True, text=True, timeout=240)
        out = r.stdout
        m = re.search(r"```sql\n(.*?)```", out, re.S)
        if m: print("```sql\n" + m.group(1).strip() + "\n```")
        for block in re.findall(r"(?m)^(?:\|.*\|\n)+$", out):
            print(block, end="")
        if r.returncode != 0:
            print(f"⚠ segment failed: {r.stderr.strip()[-300:]}")
    print("\n---")
    print("*口径随行：引用=assistant 行 knowledge_references 元素经 chunks 归属正身 KB（76414e83…），"
          "同名幽灵库不计；问题数=会话归因口径；用户=UM 三段串第三段/email 回退；渠道=owner_auth_source"
          "（channel 字段不可信）；一切行 deleted_at IS NULL。模型与口径版本：ops-acceptance/weknora_ops.yaml v1*")
if __name__ == "__main__":
    main()
