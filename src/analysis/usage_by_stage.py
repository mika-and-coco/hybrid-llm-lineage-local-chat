# -*- coding: utf-8 -*-
"""ai_usage_detail.csv を段ごとにまとめる。段は、担当が動き始めた時刻（UTC）で分ける。
使い方: python usage_by_stage.py <ai_usage_detail.csv> <出力の CSV>
"""
import csv
import sys

STAGES = [  # (段, 始まり, 終わり) 2026-12-08 の実行の時刻（UTC）
    ("1 棚卸し", "2026-12-08T01:46:00", "2026-12-08T02:06:00"),
    ("2 個別の設計書", "2026-12-08T02:06:00", "2026-12-08T02:43:20"),
    ("3 全体の設計書", "2026-12-08T02:43:20", "2026-12-08T03:13:55"),
    ("4 リネージ", "2026-12-08T03:13:55", "2026-12-08T03:33:30"),
    ("5 情報セキュリティと運用定義の点検", "2026-12-08T03:33:30", "2026-12-08T03:43:30"),
]
KEYS = ["input", "cache_write", "cache_write_5m", "cache_write_1h", "cache_read", "output"]
tot = {s[0]: dict(agents=0, responses=0, first="9", last="", **{k: 0 for k in KEYS}) for s in STAGES}
for r in csv.DictReader(open(sys.argv[1], encoding="utf-8-sig")):
    for name, a, b in STAGES:
        if a <= r["first_utc"] < b:
            t = tot[name]
            t["agents"] += 1
            t["responses"] += int(r["responses"])
            for k in KEYS:
                t[k] += int(r[k])
            t["first"], t["last"] = min(t["first"], r["first_utc"]), max(t["last"], r["last_utc"])
            break
    else:
        print("段の外:", r["agent"], r["first_utc"])
with open(sys.argv[2], "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["stage", "agents", "responses"] + KEYS + ["first_utc", "last_utc"])
    s = {k: 0 for k in ["agents", "responses"] + KEYS}
    for name, t in tot.items():
        w.writerow([name, t["agents"], t["responses"]] + [t[k] for k in KEYS] + [t["first"], t["last"]])
        for k in s:
            s[k] += t[k]
    w.writerow(["計", s["agents"], s["responses"]] + [s[k] for k in KEYS] + ["", ""])
