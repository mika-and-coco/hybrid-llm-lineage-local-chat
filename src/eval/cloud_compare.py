# -*- coding: utf-8 -*-
"""問い合わせ 30 問で gemma4 が使ったトークンを、同じ量だけクラウド（Bedrock の Claude Opus 5.5）に流した場合の金額にする。
実際にクラウドへは流していない。計算値。トークンの数え方はモデルごとに違うので、目安として読む。
使い方: python cloud_compare.py <採点の記録 llm_*.jsonl> <prices.csv> <出力の CSV>
"""
import csv
import json
import sys

recs = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
tin = tout = 0
for r in recs:
    for k in ("route", "answer"):
        u = (r.get("llm") or {}).get(k) or {}
        tin += int(u.get("prompt_tokens") or 0)
        tout += int(u.get("output_tokens") or 0)
n = len(recs)
rows = [["問い合わせの数", n, ""], ["入力トークン（振り分け＋答え）", tin, "1 問 %.0f" % (tin / n)], ["出力トークン", tout, "1 問 %.0f" % (tout / n)]]
for p in csv.DictReader(open(sys.argv[2], encoding="utf-8-sig")):
    if not p["key"].startswith("bedrock"):
        continue
    usd = tin / 1e6 * float(p["input"]) + tout / 1e6 * float(p["output"])
    rows.append([p["key"] + " の金額（USD、キャッシュなし）", round(usd, 4), "1 問 %.4f" % (usd / n)])
    for users, per_day, days in ((50, 10, 20), (300, 10, 20), (1000, 10, 20)):
        q = users * per_day * days
        rows.append(["%s: %d 人 × 1 日 %d 問 × %d 日 = 月 %d 問" % (p["key"], users, per_day, days, q), round(usd / n * q, 2), "USD / 月"])
with open(sys.argv[3], "w", encoding="utf-8-sig", newline="") as f:
    csv.writer(f, lineterminator="\n").writerows([["項目", "値", "備考"]] + rows)
for r in rows:
    print(*r, sep=" | ")
