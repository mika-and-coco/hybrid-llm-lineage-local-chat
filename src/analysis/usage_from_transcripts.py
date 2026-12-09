# -*- coding: utf-8 -*-
"""サブエージェントの記録（JSONL）から、担当ごとのトークンの内訳を数える。
記録の中身は出さず、数だけを CSV に書く。
使い方: python usage_from_transcripts.py <subagents のフォルダ> <出力の CSV> [この時刻以降 ISO]
"""
import csv
import json
import sys
from pathlib import Path

src, out = Path(sys.argv[1]), Path(sys.argv[2])
since = sys.argv[3] if len(sys.argv) > 3 else ""
rows = []
for f in sorted(src.rglob("*.jsonl")):
    seen, first, last, desc, model = {}, "", "", "", ""
    for line in f.open(encoding="utf-8"):
        try:
            o = json.loads(line)
        except ValueError:
            continue
        ts = o.get("timestamp", "")
        if ts:
            first = first or ts
            last = ts
        m = o.get("message") or {}
        if o.get("type") == "user" and not desc and isinstance(m.get("content"), str):
            desc = m["content"][:40].replace("\n", " ").replace(",", "、")
        u = m.get("usage")
        if o.get("type") == "assistant" and u:
            model = m.get("model", model)
            seen[m.get("id") or o.get("uuid")] = u  # 同じ応答が複数行に分かれるので、応答 ID で 1 回だけ数える
    if not seen or (since and last < since):
        continue
    us = list(seen.values())
    g = lambda k: sum(int(x.get(k) or 0) for x in us)
    c = lambda k: sum(int((x.get("cache_creation") or {}).get(k) or 0) for x in us)  # キャッシュ書き込みの内訳（5 分・1 時間）
    lu = us[-1]
    rows.append([f.stem, model, len(us), g("input_tokens"), g("cache_creation_input_tokens"), g("cache_read_input_tokens"),
                 g("output_tokens"), c("ephemeral_5m_input_tokens"), c("ephemeral_1h_input_tokens"),
                 sum(int(lu.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")),
                 first[:19], last[:19], desc])
with out.open("w", encoding="utf-8-sig", newline="") as fo:
    w = csv.writer(fo, lineterminator="\n")
    w.writerow(["agent", "model", "responses", "input", "cache_write", "cache_read", "output", "cache_write_5m", "cache_write_1h", "last_context", "first_utc", "last_utc", "prompt_head"])
    w.writerows(rows)
print("担当:", len(rows))
