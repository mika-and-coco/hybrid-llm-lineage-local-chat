# -*- coding: utf-8 -*-
"""問い合わせの答えを、モデル・スキルの有無で比べるための道具。

  dump   <run.jsonl> <出力.jsonl>
         1 問 1 行で {"id", "system", "user"} を書き出す（同じ指示文をほかのモデルに渡すため）
  pack   <出力フォルダ> <束の数> <名前=ファイル> ...
         名前（例 g12_base）ごとの答えを質問ごとに集め、順番を質問ごとに入れ替えて A・B・C… の札にし、
         束（採点役 1 人分）に分けて書く。札とモデルの対応は <出力フォルダ>/_key/key.csv（採点役には渡さない）
         ファイルは run_eval の .jsonl（answer_llm を使う）か、{"id", "response"} の .jsonl
  tally  <出力フォルダ> <採点の JSON Lines> ...
         採点役の出力（data/chat_rubric.md の形）を key.csv で戻し、名前ごとに数える
"""
import csv
import json
import random
import sys
from collections import OrderedDict, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def _read_jsonl(p):
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]


def _questions():
    qs = OrderedDict()
    for f in ("questions.csv", "questions_fresh.csv", "questions_holdout.csv", "questions_round4.csv"):
        p = ROOT / "data" / f
        if p.exists():
            for r in csv.DictReader(open(p, encoding="utf-8-sig")):
                qs[r["質問"]] = r
    return qs


def _answers(path):
    """id → 要約の文章。run_eval の記録は質問文から id を引く。"""
    qs = _questions()
    out = {}
    for r in _read_jsonl(path):
        if "response" in r:
            out[r["id"]] = r["response"].strip()
        elif r.get("question") in qs:
            out[qs[r["question"]]["id"]] = (r.get("answer_llm") or r.get("answer") or "").strip()
    return out


def dump(run, dst):
    qs = _questions()
    n = 0
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        for r in _read_jsonl(run):
            if r.get("answer_user") and r.get("question") in qs:
                f.write(json.dumps({"id": qs[r["question"]]["id"], "system": r["answer_system"],
                                    "user": r["answer_user"]}, ensure_ascii=False) + "\n")
                n += 1
    print(f"{n} 問の指示文 → {dst}")


def _full_result(q, run_rec):
    """採点のもと: その質問で道具が返した検索結果の全体（切り詰める前）。記録の道具と対象で引き直す。"""
    from chat import tools
    tool, target = run_rec.get("tool"), run_rec.get("target")
    if not target:
        return None
    if tool == "findings":
        return tools.findings(target, keywords=run_rec.get("keywords") or [])
    res = tools.run_tool(tool, target)
    # スキルが道具で足す事実（指摘の内訳・当局向けの数）も、正しさのもとに入れる
    from chat import skills
    sk = skills.load_all().get(tool)
    if sk:
        facts = skills.facts(tools, sk, res, q["質問"])
        if facts:
            res = dict(res)
            res["道具が数えた事実（指摘の内訳・送信ファイル）"] = facts
    return res


def pack(outdir, n_packs, pairs, base_run):
    outdir = Path(outdir)
    (outdir / "_key").mkdir(parents=True, exist_ok=True)
    names = [p.split("=", 1)[0] for p in pairs]
    ans = {p.split("=", 1)[0]: _answers(p.split("=", 1)[1]) for p in pairs}
    qs = {r["id"]: r for r in _questions().values()}
    recs = {}
    for r in _read_jsonl(base_run):
        for q in qs.values():
            if q["質問"] == r.get("question"):
                recs[q["id"]] = r
    ids = [i for i in qs if all(i in ans[n] for n in names) and i in recs]
    rnd = random.Random(20261209)
    key = []
    packs = [[] for _ in range(n_packs)]
    for k, qid in enumerate(ids):
        order = names[:]
        rnd.shuffle(order)
        full = _full_result(qs[qid], recs[qid])
        block = [f"===== {qid}（{qs[qid]['利用方法']}）", f"質問: {qs[qid]['質問']}", "",
                 "検索結果の全体（正しさのもと）:", json.dumps(full, ensure_ascii=False, indent=0), ""]
        for j, n in enumerate(order):
            label = "ABCDEFGH"[j]
            key.append([qid, label, n])
            block += [f"--- 答え {label}", ans[n][qid] or "（空）", ""]
        packs[k % n_packs].append("\n".join(block))
    for i, p in enumerate(packs, 1):
        (outdir / f"pack_{i:02d}.txt").write_text("\n".join(p), encoding="utf-8", newline="\n")
    with open(outdir / "_key" / "key.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["qid", "label", "name"])
        w.writerows(key)
    print(f"{len(ids)} 問 × {len(names)} 通り → {outdir}（束 {n_packs}）。質問が欠けた名前: "
          + str({n: sorted(set(qs) - set(ans[n])) for n in names if set(qs) - set(ans[n])}))


def pack2(outdir, n_packs, base_run, triples, only_prefix=""):
    """pack と同じだが、答えごとに「そのモデルに実際に渡した入力」も付ける（名前=答えのファイル=指示文のファイル）。
    「分かりません」「省略されています」と書いた文を、渡した入力で確かめられるようにするため。"""
    outdir = Path(outdir)
    (outdir / "_key").mkdir(parents=True, exist_ok=True)
    names, ans, prom = [], {}, {}
    for t in triples:
        n, af, pf = t.split("=")
        names.append(n)
        ans[n] = _answers(af)
        prom[n] = {r["id"]: r["user"] for r in _read_jsonl(pf)}
    qs = {r["id"]: r for r in _questions().values()}
    recs = {}
    for r in _read_jsonl(base_run):
        for q in qs.values():
            if q["質問"] == r.get("question"):
                recs[q["id"]] = r
    ids = [i for i in qs if i.startswith(only_prefix) and all(i in ans[n] for n in names) and i in recs]
    rnd = random.Random(20261210)
    key, packs = [], [[] for _ in range(n_packs)]
    for k, qid in enumerate(ids):
        order = names[:]
        rnd.shuffle(order)
        full = _full_result(qs[qid], recs[qid])
        inputs = []  # 同じ入力は 1 回だけ載せる
        for n in names:
            if prom[n][qid] not in inputs:
                inputs.append(prom[n][qid])
        block = [f"===== {qid}（{qs[qid]['利用方法']}）", f"質問: {qs[qid]['質問']}", "",
                 "検索結果の全体（切り詰める前。数字・名前・中身の正しさのもと）:", json.dumps(full, ensure_ascii=False, indent=0), ""]
        for i, t in enumerate(inputs, 1):
            block += [f"--- モデルに渡した入力 {i}（短くまとめた検索結果。モデルが見たのはこれだけ）", t, ""]
        for j, n in enumerate(order):
            label = "ABCDEFGH"[j]
            key.append([qid, label, n])
            block += [f"--- 答え {label}（渡した入力は {inputs.index(prom[n][qid]) + 1}）", ans[n][qid] or "（空）", ""]
        packs[k % n_packs].append("\n".join(block))
    for i, p in enumerate(packs, 1):
        (outdir / f"pack_{i:02d}.txt").write_text("\n".join(p), encoding="utf-8", newline="\n")
    with open(outdir / "_key" / "key.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["qid", "label", "name"])
        w.writerows(key)
    print(f"{len(ids)} 問 × {len(names)} 通り → {outdir}（束 {n_packs}）")


def tally(outdir, score_files):
    outdir = Path(outdir)
    key = {(r["qid"], r["label"]): r["name"] for r in csv.DictReader(open(outdir / "_key" / "key.csv", encoding="utf-8-sig"))}
    qs = {r["id"]: r for r in _questions().values()}
    rows, seen = [], set()
    for f in score_files:
        for r in _read_jsonl(f):
            k = (r["qid"], r["label"])
            if k not in key or k in seen:
                print("対応の無い・重なった行:", k)
                continue
            seen.add(k)
            rows.append(dict(r, name=key[k], use=qs[r["qid"]]["利用方法"], fresh=r["qid"].startswith("F")))
    print(f"採点 {len(rows)} 行／札 {len(key)}。欠け: {sorted(set(key) - seen)[:10]}")
    # 判定し直し（rejudge.jsonl）: 「分かりません」「省略」と書いた文を、モデルに実際に渡した入力で確かめ直したもの。
    # 取り消す誤りの数を引き、誤りが 0 になった答えは、要点と「質問に答えたか」で 合う／落ちた を決め直す
    rj = outdir / "rejudge.jsonl"
    if rj.exists():
        fix = {(r["qid"], r["label"]): r for r in _read_jsonl(rj)}
        n_fix = 0
        for r in rows:
            f = fix.get((r["qid"], r["label"]))
            if not f or not f.get("cancel_wrong"):
                continue
            c = int(f["cancel_wrong"])
            w = int(r.get("wrong") or 0)
            u = int(r.get("unsupported") or 0)
            r["wrong"] = max(0, w - c)
            r["unsupported"] = max(0, u - max(0, c - w))
            r["note"] = (r.get("note") or "") + f" ／判定し直し: 誤り {c} を取り消し（{f.get('reason', '')}）"
            if r["verdict"] == "誤り" and r["wrong"] + r["unsupported"] == 0:
                full = int(r.get("points_covered") or 0) >= int(r.get("points_applicable") or 0)
                r["verdict"] = "合う" if full and str(r.get("answers_question")).lower() != "false" else "落ちた"
                n_fix += 1
        print(f"判定し直し {len(fix)} 件のうち、誤り → 合う・落ちた に変わった答え {n_fix}")
    with open(outdir / "items.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        cols = ["qid", "use", "name", "label", "verdict", "sentences", "wrong", "unsupported", "broken",
                "points_applicable", "points_covered", "answers_question", "note"]
        w.writerow(cols)
        for r in sorted(rows, key=lambda r: (r["qid"], r["name"])):
            w.writerow([r.get(c, "") for c in cols])
    with open(outdir / "summary.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["質問集", "名前", "答えの数", "合う", "落ちた", "誤り", "合うの割合", "文の数", "誤りの文", "無いことを書いた文",
                    "当てはまる要点", "触れた要点", "要点に触れた割合"])
        for part, cond in (("36 問（調整に使った）", lambda r: r["qid"].startswith("Q")), ("初見 12 問", lambda r: r["qid"].startswith("F")),
                           ("持ち越し 24 問", lambda r: r["qid"].startswith("H")), ("4 回目の初見 24 問", lambda r: r["qid"].startswith("N")),
                           ("全部", lambda r: True)):
            by = defaultdict(list)
            for r in rows:
                if cond(r):
                    by[r["name"]].append(r)
            for n, rs in by.items():
                v = lambda x: sum(1 for r in rs if r["verdict"] == x)
                s = lambda c: sum(int(r.get(c) or 0) for r in rs)
                w.writerow([part, n, len(rs), v("合う"), v("落ちた"), v("誤り"), "%.1f%%" % (100 * v("合う") / len(rs)),
                            s("sentences"), s("wrong"), s("unsupported"), s("points_applicable"), s("points_covered"),
                            "%.1f%%" % (100 * s("points_covered") / max(1, s("points_applicable")))])
    print((outdir / "summary.csv").read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "dump":
        dump(sys.argv[2], sys.argv[3])
    elif cmd == "pack":
        # pack <出力フォルダ> <束の数> <検索結果を引き直すもとの run.jsonl> <名前=ファイル> ...
        pack(sys.argv[2], int(sys.argv[3]), sys.argv[5:], sys.argv[4])
    elif cmd == "pack2":
        # pack2 <出力フォルダ> <束の数> <検索結果を引き直すもとの run.jsonl> <id の頭（例 H）> <名前=答え=指示文> ...
        pack2(sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[6:], sys.argv[5])
    elif cmd == "tally":
        tally(sys.argv[2], sys.argv[3:])
