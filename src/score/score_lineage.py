# -*- coding: utf-8 -*-
"""解析が出したリネージを、見本の正解（answer_key）と突き合わせる。
  表の単位: (プログラム, 表, 読む/書く) の組を比べる
  列の単位: 正解の 23 項目について、解析の流れを出力の列から上流へたどり、正解の「元の表.列」が入っているかを見る
使い方: python score_lineage.py <プロジェクトの根> <出力フォルダ>
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
rd = lambda p, enc="utf-8-sig": list(csv.DictReader(open(root / p, encoding=enc)))
edges = rd("runs/analysis/ai/CDWH/lineage/edges.csv")
tables = {r["table_name"] for r in rd("answer_key/tables.csv")} | {"STG_SIN_RATING_EXT"}


def prog(p):
    if p.endswith(".sh"):
        return "SH_" + p[:-3].upper()
    return p.split(".")[0]


def split_cols(s):
    return [x.strip() for x in s.split(";") if "." in x]


# ---- 表の単位 ----
# 数え方をそろえる決まり（正解と解析の両方に同じように当てる）:
#   1) 実行管理の共通部品（PKG_CTL_COMMON）と、それが読み書きする表（COMMON）は比べない。
#      解析は「共通部品を通して読む」を呼び出し元にも書き、正解は共通部品にだけ書いているため
#   2) 自分が書く表を自分で読む（消してから入れる、MERGE の突き合わせ）は読みに数えない
#   3) パーティション操作の共通部品（PKG_PARTITION_UTIL）の書きは、呼び出し元が 1 つならその呼び出し元の書きにする。
#      呼び出し元が複数（TRUNCATE_FOR）なら、呼び出し元が自分で書いているので数えない
key0 = {(r["program_id"], r["table_name"], r["direction"]) for r in rd("answer_key/lineage_table.csv")}
COMMON = {t for p, t, d in key0 if p == "PKG_CTL_COMMON"}
calls = rd("runs/analysis/ai/CDWH/lineage/calls.csv", "utf-8")
ck = list(calls[0].keys())
callers = defaultdict(set)
for c in calls:
    callers[c[ck[1]]].add(prog(c[ck[0]]))
ai0 = set()
for e in edges:
    p = prog(e["process"])
    if e["target_dataset"] in COMMON and p == "PKG_CTL_COMMON":
        continue  # 共通部品の記録の行は、呼び出し元の分をまとめて書いてあるので使わない
    if p == "PKG_PARTITION_UTIL":
        who = callers.get(e["process"], set()) - {"PKG_PARTITION_UTIL"}
        if len(who) == 1 and e["target_dataset"] in tables:
            ai0.add((next(iter(who)), e["target_dataset"], "W"))
        continue
    if e["target_dataset"] in tables and (e["source_kind"] != "none" or e["mark"] == "不明"):
        ai0.add((p, e["target_dataset"], "W"))
    if e["source_dataset"] in tables:
        ai0.add((p, e["source_dataset"], "R"))
    for c in split_cols(e["condition_columns"]):
        if c.split(".")[0] in tables:
            ai0.add((p, c.split(".")[0], "R"))


def norm(s):
    s = {x for x in s if x[0] != "PKG_CTL_COMMON" and x[1] not in COMMON}
    return {x for x in s if not (x[2] == "R" and (x[0], x[1], "W") in s)}


key, ai = norm(key0), norm(ai0)
print("比べない表（共通部品が読み書きする）:", sorted(COMMON), "／呼び出しの列:", ck[:2])
rows = [[*k, "一致"] for k in sorted(key & ai)] + [[*k, "解析に無い"] for k in sorted(key - ai)] + [[*k, "正解に無い"] for k in sorted(ai - key)]
with open(out / "lineage_table_diff.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["program", "table", "direction", "結果"])
    w.writerows(rows)
for d in "RW":
    k, a = {x for x in key if x[2] == d}, {x for x in ai if x[2] == d}
    print("表の単位 %s: 正解 %d / 解析 %d / 一致 %d（再現率 %.1f%%、適合率 %.1f%%）" % (d, len(k), len(a), len(k & a), 100 * len(k & a) / len(k), 100 * len(k & a) / len(a)))

# ---- 列の単位 ----
up_val, up_all = defaultdict(set), defaultdict(set)
for e in edges:
    t = e["target_dataset"] + "." + e["target_column"]
    if e["source_kind"] == "column" and e["source_dataset"]:
        for c in e["source_column"].split(";"):
            up_val[t].add(e["source_dataset"] + "." + c.strip())
    conds = set(split_cols(e["condition_columns"]))
    tgt = [t] if e["target_column"] != "*" else []
    for x in tgt:
        up_all[x] |= conds
    if e["target_column"] == "*":
        up_all[e["target_dataset"] + ".*"] |= conds
for t in list(up_val):
    up_all[t] |= up_val[t]


def closure(start, up, star):
    seen, todo = set(), [start]
    while todo:
        x = todo.pop()
        nxt = set(up.get(x, ()))
        if star:
            nxt |= up.get(x.split(".")[0] + ".*", set())
        for y in nxt - seen:
            seen.add(y)
            todo.append(y)
    return seen


res, tot, hit_v, hit_a = [], 0, 0, 0
for r in rd("answer_key/lineage_column.csv"):
    t = r["target_table"] + "." + r["target_column"]
    want = set(split_cols(r["元の表.列"]))
    cv, ca = closure(t, up_val, False), closure(t, up_all, True)
    tot += len(want); hit_v += len(want & cv); hit_a += len(want & ca)
    res.append([t, len(want), len(want & cv), len(want & ca), ";".join(sorted(want - ca)), ";".join(sorted(want & ca - cv))])
with open(out / "lineage_column_score.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["出力の列", "正解の元の列の数", "値の流れだけでたどれた数", "条件も入れてたどれた数", "たどれなかった元の列", "条件としてだけたどれた元の列"])
    w.writerows(res)
full_v = sum(1 for x in res if x[1] == x[2]); full_a = sum(1 for x in res if x[1] == x[3])
print("列の単位: %d 項目・元の列 %d。値の流れだけ: %d（%.1f%%、全部そろった項目 %d）／条件も入れて: %d（%.1f%%、全部そろった項目 %d）" % (len(res), tot, hit_v, 100 * hit_v / tot, full_v, hit_a, 100 * hit_a / tot, full_a))
