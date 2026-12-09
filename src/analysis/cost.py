# -*- coding: utf-8 -*-
"""段ごとのトークンの内訳に単価を掛けて、金額の見積もりを出す。
実際に動かしたのは Claude Code（定額のプラン）で、ここで出すのは「同じ量を従量課金で流したら」の計算値。
使い方: python cost.py <ai_usage_by_stage.csv> <prices.csv> <出力の CSV>
"""
import csv
import sys

stages = list(csv.DictReader(open(sys.argv[1], encoding="utf-8-sig")))
prices = list(csv.DictReader(open(sys.argv[2], encoding="utf-8-sig")))
rows = []
for p in prices:
    for s in stages:
        f = lambda k: int(s[k]) / 1e6
        usd = (f("input") * float(p["input"]) + f("output") * float(p["output"]) + f("cache_read") * float(p["cache_read"])
               + f("cache_write_5m") * float(p["cache_write_5m"]) + f("cache_write_1h") * float(p["cache_write_1h"]))
        rows.append([p["key"], s["stage"], round(usd, 2)])
with open(sys.argv[3], "w", encoding="utf-8-sig", newline="") as fo:
    w = csv.writer(fo, lineterminator="\n")
    w.writerow(["price_key", "stage", "usd"])
    w.writerows(rows)
for r in rows:
    print("%-18s %-36s %8.2f USD" % tuple(r))
