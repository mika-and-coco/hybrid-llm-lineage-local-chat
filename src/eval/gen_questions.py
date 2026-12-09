# -*- coding: utf-8 -*-
"""正解つきの質問集を、見本の正解（answer_key）から作る。利用方法 6 つ × 6 問 = 36 問（6 つ目の PR の判断は 2026-12-08 に追加）。
「期待する名前」は正解の表から機械的に出す（解析の結果は見ない）。不備の照会の 6 問だけは、仕込みの表の場所から手で決めた。
使い方: python gen_questions.py <プロジェクトの根>
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

root = Path(sys.argv[1])
rd = lambda n: list(csv.DictReader(open(root / "answer_key" / n, encoding="utf-8-sig")))
lt = [r for r in rd("lineage_table.csv") if r["program_id"] != "PKG_CTL_COMMON" and not r["table_name"].startswith("CTL_")]
reads, writes = defaultdict(set), defaultdict(set)
for r in lt:
    (reads if r["direction"] == "R" else writes)[r["program_id"]].add(r["table_name"])
nxt = defaultdict(set)  # 表 → その表を読むプログラムが書く表
for p in writes:
    for t in reads[p]:
        nxt[t] |= writes[p] - {t}


def down(t):
    seen, todo = set(), [t]
    while todo:
        for y in nxt[todo.pop()] - seen:
            seen.add(y)
            todo.append(y)
    return seen


jobs = rd("jobs.csv")
k = list(jobs[0].keys())
job_of = defaultdict(list)
for j in jobs:
    job_of[j[k[2]]].append(j["job"])
Q = []


def add(case, tool, target, question, expect, source):
    Q.append([f"Q{len(Q) + 1:02d}", case, tool, target, question, ";".join(sorted(expect)), source])


for t in ["STG_LN_BALANCE", "STG_CIF_CUSTOMER", "DWH_DELINQUENCY_DAILY", "STG_SIN_RATING", "DWH_COLLATERAL_ALLOC", "STG_ACC_BALANCE"]:
    add("影響調査", "impact", t, f"{t} の定義を変えたら、どの帳票の表（RPT_）に影響しますか？", {x for x in down(t) if x.startswith("RPT_")}, "lineage_table.csv の下流（RPT_ の表）")
col = {(r["target_table"], r["target_column"]): r for r in rd("lineage_column.csv")}
for key in [("RPT_RISK_LOAN_M", "DOUBTFUL_AMT"), ("RPT_PROVISION_M", "PROVISION_AMT"), ("RPT_LARGE_EXPOSURE_M", "EXPOSURE_AMT"),
            ("RPT_DELINQ_DAILY_LIST", "DELINQ_DAYS"), ("RPT_COLLECTION_NOTICE", "DEPOSIT_BAL"), ("RPT_INDUSTRY_LOAN_M", "LOAN_BAL")]:
    src = {x.split(".")[0] for x in col[key]["元の表.列"].split(";") if "." in x}
    add("出どころ", "origin", ".".join(key), f"{key[0]} の {key[1]} は、もとはどの表から来ていますか？", src, "lineage_column.csv の元の表")
for p in ["PRC_DWH_LOAN_BALANCE", "PKG_DELINQ_CALC", "PRC_MRT_COLLECTION_LIST", "PRC_LOAN_MONTH_END", "PKG_OBLIGOR_RATING", "PKG_RPT_RISK_LOAN"]:
    j = job_of[p][0]
    add("障害対応", "job_trouble", j, f"ジョブ {j} が異常終了しました。このジョブが作るはずだった表はどれですか？", writes[p], "jobs.csv と lineage_table.csv の書く表")
# 対象の欄は、検索だけの採点（LLM を使わない）で道具に渡す語。LLM を通す採点では、語は gemma4 が質問から決める
for t, q, e, s in [("PUBLIC", "PUBLIC に参照の権限が付いている表はありますか？", {"DWH_CUSTOMER_CONTACT"}, "S04"),
                   ("暗号キー", "暗号キー（PASSWORD）が設定されていないファイル転送はありますか？", {"CDWHS02"}, "S06"),
                   ("パスワード", "パスワードが平文で書かれている所はありますか？", {"run_plsql.sh"}, "S01"),
                   ("引当率", "引当率の桁数に問題はありますか？", {"PROVISION_RATE"}, "B05"),
                   ("流し直す", "流し直すとデータが二重に登録される処理はありますか？", {"PRC_DWH_REPAY_RESULT"}, "B02"),
                   ("マスク", "マスクが足りないビューはありますか？", {"V_CUSTOMER_MASKED"}, "S08")]:
    add("不備の照会", "findings", t, q, e, "defects.csv の " + s)
for p in ["PRC_DWH_REPAY_SCHEDULE", "PKG_MRT_PROVISION_BASE", "PRC_COLLATERAL_ALLOC", "PRC_MRT_LARGE_EXPOSURE", "PKG_DWH_CUSTOMER", "PRC_RPT_MGMT_MONTHLY"]:
    add("引き継ぎ", "handover", p, f"{p} を引き継ぎます。動かすジョブと、書き込む表を教えてください。", writes[p] | {job_of[p][0]}, "jobs.csv と lineage_table.csv")
# PR の判断: 変えるプログラムと表を並べて聞く。期待する名前は、変えるプログラムのジョブと、下流の帳票の表（RPT_）
for prog, tab in [("PRC_DWH_LOAN_BALANCE", "DWH_LOAN_BALANCE_DAILY"), ("PKG_DELINQ_CALC", "DWH_DELINQUENCY_DAILY"), ("PRC_COLLATERAL_ALLOC", "DWH_COLLATERAL_ALLOC"),
                  ("PKG_OBLIGOR_RATING", "DWH_OBLIGOR_RATING"), ("PKG_DWH_CUSTOMER", "DWH_CUSTOMER"), ("PRC_MRT_LARGE_EXPOSURE", "MRT_LARGE_EXPOSURE_M")]:
    assert tab in writes[prog], (prog, tab)
    exp = {job_of[prog][0]} | {x for t in writes[prog] | {tab} for x in down(t) if x.startswith("RPT_")}
    add("PR の判断", "pr_review", prog + ";" + tab, f"{prog} と {tab} の定義を変える PR です。マージの前に、流し直すジョブと、影響する帳票の表（RPT_）を教えてください。", exp, "jobs.csv と lineage_table.csv の下流（RPT_ の表）")
out = root / "data" / "questions.csv"
with out.open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["id", "利用方法", "期待する道具", "対象", "質問", "期待する名前", "正解のもと"])
    w.writerows(Q)
print(len(Q), "問、期待する名前", sum(len(q[5].split(";")) for q in Q), "個")
