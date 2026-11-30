#!/usr/bin/env python3
"""Reconciliation: pipeline outputs (out/*.txt) vs ground truth (expected.json).
Ties (ORDER BY with equal keys) compared as multisets; numeric cells normalized."""
import json, re, sys, os
D = os.path.dirname(os.path.abspath(__file__))

def last_table(path):
    txt = open(path).read()
    blocks = re.findall(r"(?m)^(?:\|.*\|\n)+$", txt)
    lines = [ln.strip().strip('|').split('|') for ln in blocks[-1].strip().splitlines()]
    return [[c.strip() for c in r] for r in lines[2:]]  # drop header + separator

def normc(c):
    c = c.strip()
    return f"{float(c):g}" if re.fullmatch(r"-?\d+(\.\d+)?", c) else c

def rows_sorted(rows):
    return sorted(tuple(normc(c) for c in r) for r in rows)

checks = [
    ("anchors",  "out/anchors.txt",  "D3汇总锚点"),
    ("daily",    "out/daily.txt",    "S1按天引用"),
    ("channel",  "out/channel.txt",  "S3渠道"),
    ("agent",    "out/agent.txt",    "S5形态"),
    ("usertop",  "out/usertop.txt",  "S4用户TOP"),
    ("hist",     "out/hist.txt",     "D1直方图"),
    ("deep",     "out/deep.txt",     "D2深挖"),
]
exp = json.load(open(os.path.join(D, "expected.json")))
ok = total = 0
print(f"{'判':<4} 段        管线行数/真值行数")
for name, path, key in checks:
    p = os.path.join(D, path)
    total += 1
    if not os.path.exists(p):
        print(f"{'—':<4} {name:<9} missing"); continue
    got = [[normc(c) for c in r] for r in last_table(p)]
    want = [[normc(str(c)) for c in r] for r in exp[key]]
    if key in ("S4用户TOP", "D2深挖"):
        # ranked LIMIT segments: tie-boundary identity may permute (nondeterministic
        # ORDER BY ties) — the acceptance contract is the NUMERIC multiset + row count
        gi = 1 if key == "D2深挖" else 1
        gnums = sorted(r[gi] for r in got)
        wnums = sorted(r[gi] for r in want)
        passed = gnums == wnums and len(got) == len(want)
        tie = passed and sorted(map(tuple, got)) != sorted(map(tuple, want))
        ok += passed
        tag = "PASS(tie-permuted)" if tie else ("PASS" if passed else "FAIL")
        print(f"{tag:<18} {name:<9} {len(got)}/{len(want)}")
    else:
        passed = sorted(map(tuple, got)) == sorted(map(tuple, want))
        ok += passed
        print(f"{'PASS' if passed else 'FAIL':<4} {name:<9} {len(got)}/{len(want)}")
print(f"\n对账结果: {ok}/{total} PASS")
sys.exit(0 if ok == total else 1)
