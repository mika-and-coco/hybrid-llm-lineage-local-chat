# -*- coding: utf-8 -*-
"""質問集を流して採点する。
  --search-only : LLM を使わず、期待する道具と対象で検索だけ行う（道具と知識ベースの層の上限を見る）
  何も付けない   : engine.ask で、振り分け → 検索 → 答え を gemma4 に通す
採点: 期待する名前が、検索結果に入っている割合と、答えの文章に入っている割合。全部入っていれば正答。
使い方: python run_eval.py <プロジェクトの根> [--search-only]
"""
import csv
import json
import sys
import time
from pathlib import Path

root = Path(sys.argv[1])
sys.path.insert(0, str(root / "src"))
from chat import engine, tools  # noqa: E402

search_only = "--search-only" in sys.argv
def _opt(flag, default):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


# --questions <ファイル名>（data/ の中）、--tag <記録の名前の頭>
qfile = _opt("--questions", "questions.csv")
tag = _opt("--tag", "llm")
qs = list(csv.DictReader(open(root / "data" / qfile, encoding="utf-8-sig")))
name = "search_only" if search_only else time.strftime(tag + "_%Y%m%d_%H%M%S")
out = root / "runs" / "eval" / (name + ".csv")
rows = []
use_skills = "--skills" in sys.argv  # 答えを書くときにスキル（skills/<名前>/SKILL.md）を使う
if use_skills:
    from chat import skills as skillmod
eng = None if search_only else engine.Engine(log_path=str(root / "runs" / "eval" / (name + ".jsonl")),
                                             skills=skillmod.load_all() if use_skills else None)
for q in qs:
    exp = [x for x in q["期待する名前"].split(";") if x]
    if search_only:
        res = tools.compact(tools.run_tool(q["期待する道具"], q["対象"]), 2500)
        rec = {"tool": q["期待する道具"], "result": res, "answer": "", "timings": {}}
    else:
        rec = eng.ask(q["質問"])
    rs = json.dumps(rec.get("result"), ensure_ascii=False)
    hit_s = [x for x in exp if x in rs]
    hit_a = [x for x in exp if x in (rec.get("answer") or "")]
    t = rec.get("timings", {})
    la = (rec.get("llm") or {}).get("answer") or {}
    rows.append([q["id"], q["利用方法"], q["期待する道具"], rec.get("tool"), int(rec.get("tool") == q["期待する道具"]), len(exp), len(hit_s), len(hit_a),
                 int(len(hit_s) == len(exp)), int(len(hit_a) == len(exp)), t.get("route_s", ""), t.get("answer_s", ""), t.get("total_s", ""),
                 la.get("prompt_tokens", ""), la.get("output_tokens", ""), ";".join(x for x in exp if x not in hit_a),
                 sum(1 for x in exp if x in (rec.get("answer_llm") or ""))])
    print(rows[-1][:10], flush=True)
with out.open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["id", "利用方法", "期待する道具", "選ばれた道具", "道具が合った", "期待する名前の数", "検索結果にあった数", "答えにあった数",
                "検索で全部", "答えで全部", "振り分けの秒", "答えの秒", "合計の秒", "答えの入力トークン", "答えの出力トークン", "答えに無かった名前", "LLM の文章にあった数"])
    w.writerows(rows)
n = len(rows)
print("%d 問: 道具が合った %d／検索で全部そろった %d／答えで全部そろった %d／名前の単位 検索 %d・答え %d／期待 %d → %s" % (
    n, sum(r[4] for r in rows), sum(r[8] for r in rows), sum(r[9] for r in rows), sum(r[6] for r in rows), sum(r[7] for r in rows), sum(r[5] for r in rows), out.name))
