"""知識ベース（out/kb.sqlite）を引く検索の道具。

つながりをたどる処理は全部ここで行い、LLM には結果をまとめさせるだけにする。
どの道具も、名前（物理名・論理名・表.列・ジョブ名など）を 1 つ受け取り、JSON にできる dict を返す。
存在しない名前のときは例外にせず、{"見つからない": True, "候補": [...]} を返す。

道具:
    resolve(文字列)      名前の引き当て
    impact(対象)         影響調査（下流）
    origin(対象)         出どころ（上流）
    job_trouble(ジョブ)  障害対応
    findings(語・対象)   不備の照会
    handover(対象)       引き継ぎ
    compact(結果)        LLM に渡せる大きさ（既定 2,500 文字）に切る
"""
import json
import os
import re
import sqlite3
from collections import OrderedDict, deque

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_KB = os.path.join(ROOT, "out", "kb.sqlite")
SUPPLEMENT = "ctl_columns（機械で補った）"

_conn = {}


def db(path=None):
    """知識ベースへの接続（読み取りだけ）。パスは引数 → 環境変数 KB_PATH → out/kb.sqlite。"""
    path = path or os.environ.get("KB_PATH") or DEFAULT_KB
    if path not in _conn:
        if not os.path.exists(path):
            raise FileNotFoundError(f"知識ベースがありません: {path}（src/kb/build_kb.py を先に流す）")
        c = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
        c.row_factory = sqlite3.Row
        _conn[path] = c
    return _conn[path]


def q(sql, args=()):
    return db().execute(sql, args).fetchall()


def _short(s, n=160):
    s = (s or "").replace("\n", " ").strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def _uniq(xs):
    return list(OrderedDict.fromkeys(x for x in xs if x))


# ---------------------------------------------------------------- 名前の引き当て

KIND_GROUP = {
    "表": "dataset", "ファイル": "dataset", "出力": "dataset", "列": "column",
    "プログラム": "program", "サブプログラム": "program", "シェル": "program",
    "ジョブネット": "unit", "ジョブ": "unit", "異常通知ジョブ": "unit", "グループ": "unit",
    "HULFT の ID": "hulft", "制御ファイル": "dataset", "指摘": "issue",
}
# 同点のときに先に出す種類
KIND_ORDER = ["表", "列", "プログラム", "ジョブネット", "ジョブ", "ファイル", "シェル", "サブプログラム",
              "出力", "HULFT の ID", "異常通知ジョブ", "制御ファイル", "指摘", "グループ"]


def _clean(text):
    t = (text or "").strip().strip("`'\"「」『』（）() 　")
    t = re.sub(r"(テーブル|表|列|カラム|ジョブネット|ジョブ|プログラム|の)$", "", t).strip()
    return t


def resolve(text, limit=10):
    """文字列から、知識ベースにある名前の候補を返す（よく合うものから）。

    score: 100 完全一致 / 90 表.列 を表と列に分けて一致 / 70 前方一致 / 60 部分一致 / 50 文字列の中に名前がある
    """
    raw = _clean(text)
    out = {}
    if not raw:
        return {"query": text, "candidates": []}
    low = raw.lower()

    def add(row, score):
        ref = row["ref"]
        key = (ref, KIND_GROUP.get(row["kind"], row["kind"]))
        cur = out.get(key)
        if cur is None or cur["score"] < score:
            out[key] = {"name": row["name"], "ref": ref, "kind": row["kind"], "label": row["label"] or "",
                        "score": score}

    for r in q("SELECT * FROM names WHERE lower(name)=?", (low,)):
        add(r, 100)
    # 表.列（論理名どうしでもよい）
    if "." in raw or "の" in raw:
        for sep in (".", "の"):
            if sep not in raw:
                continue
            tpart, cpart = [x.strip() for x in raw.rsplit(sep, 1)]
            tabs = [r["ref"] for r in q("SELECT ref FROM names WHERE lower(name)=? AND kind IN ('表','ファイル')",
                                        (tpart.lower(),))]
            for t in _uniq(tabs):
                for r in q("SELECT * FROM names WHERE kind='列' AND ref LIKE ? AND "
                           "(lower(name)=? OR label=?)", (t + ".%", f"{t}.{cpart}".lower(), cpart)):
                    add(r, 90)
    if len(raw) >= 2:
        for r in q("SELECT * FROM names WHERE lower(name) LIKE ? LIMIT 200", (low + "%",)):
            add(r, 70 - min(len(r["name"]) - len(raw), 15) * 0.1)
        for r in q("SELECT * FROM names WHERE lower(name) LIKE ? LIMIT 200", ("%" + low + "%",)):
            add(r, 60 - min(len(r["name"]) - len(raw), 30) * 0.1)
    # 質問文のような長い文字列の中に名前があるとき
    if len(raw) >= 6:
        for r in q("SELECT * FROM names WHERE length(name)>=4 AND instr(lower(?), lower(name))>0", (raw,)):
            add(r, 50 + min(len(r["name"]), 40) * 0.1)
    cands = sorted(out.values(), key=lambda c: (-c["score"], KIND_ORDER.index(c["kind"])
                                                if c["kind"] in KIND_ORDER else 99, c["ref"]))
    return {"query": text, "candidates": cands[:limit]}


def scan_names(text, min_len=4):
    """質問文の中に出てくる知識ベースの名前を、長いものから重ならないように拾う（LLM が名前を拾えなかったときの代わり）。"""
    rows = q("SELECT name, kind, ref FROM names WHERE length(name)>=? AND instr(lower(?), lower(name))>0",
             (min_len, text))
    rows = sorted(rows, key=lambda r: (-len(r["name"]), KIND_ORDER.index(r["kind"])
                                       if r["kind"] in KIND_ORDER else 99))
    taken, found = [], []
    low = text.lower()
    for r in rows:
        i = low.find(r["name"].lower())
        span = (i, i + len(r["name"]))
        if any(not (span[1] <= a or span[0] >= b) for a, b in taken):
            continue
        taken.append(span)
        found.append({"name": r["name"], "kind": r["kind"], "ref": r["ref"], "pos": i})
    return sorted(found, key=lambda f: f["pos"])


_NOTE = {"note": ""}


def _cap(xs, n):
    """リストを n 件までにし、残りの件数を末尾に書く。"""
    xs = list(xs)
    return xs if len(xs) <= n else xs[:n] + [f"…ほか {len(xs) - n} 件"]


_LAST = {"issues": []}


def _cap_issues(ids, n):
    """指摘の番号を n 件までにする。切る前の全部は _LAST に残す（スキルが内訳を数えるのに使う。結果そのものは変えない）。"""
    _LAST["issues"] = list(ids)
    return _cap(ids, n)


def last_issue_ids():
    """直前の impact・origin・pr_review が見つけた指摘の番号の全部（切る前）。"""
    return list(_LAST["issues"])


def _with_note(res):
    if _NOTE.get("note"):
        res["注記"] = _NOTE["note"]
        _NOTE["note"] = ""
    return res


def _pick(target, groups):
    """対象の文字列を、groups（dataset/column/program/unit/issue/hulft）のどれかの実体に決める。

    決まれば (ref, kind, None)、決まらなければ (None, None, 見つからないときの dict)。
    """
    res = resolve(target, limit=30)
    cands = [c for c in res["candidates"] if KIND_GROUP.get(c["kind"]) in groups]
    if not cands:
        return None, None, {"見つからない": True, "対象": target,
                            "候補": [f"{c['ref']}（{c['kind']}）" for c in res["candidates"][:8]]}
    top = cands[0]["score"]
    best = [c for c in cands if c["score"] == top]
    refs = _uniq(c["ref"] for c in best)
    if len(refs) == 1 or top >= 90:
        c = best[0]
        _NOTE["note"] = ""
        raw = _clean(target)
        if "." in raw and KIND_GROUP.get(c["kind"]) != "column" and c["ref"].lower() != raw.lower():
            _NOTE["note"] = f"「{raw}」という列は知識ベースに無いので、{c['ref']}（{c['kind']}）として調べた"
        return c["ref"], c["kind"], None
    return None, None, {"見つからない": True, "あいまい": True, "対象": target,
                        "候補": [f"{c['ref']}（{c['kind']}{'・' + c['label'] if c['label'] else ''}）"
                               for c in cands[:8]]}


def _split_col(ref):
    """'表.列' を分ける。ファイル名に . があるので、datasets にある一番長い頭を表とみなす。"""
    for i in range(len(ref) - 1, 0, -1):
        if ref[i] == "." and q("SELECT 1 FROM datasets WHERE name=?", (ref[:i],)):
            return ref[:i], ref[i + 1:]
    return ref.rsplit(".", 1)


def _ds_info(name):
    r = q("SELECT * FROM datasets WHERE name=?", (name,))
    return r[0] if r else None


def _label(name):
    r = _ds_info(name)
    if r and r["logical_name"]:
        return f"{name}（{r['logical_name']}）"
    p = q("SELECT logical_name FROM processes WHERE name=?", (name,))
    if p and p[0]["logical_name"]:
        return f"{name}（{p[0]['logical_name']}）"
    return name


def _jobs_of_programs(programs):
    out = []
    for p in programs:
        for r in q("SELECT jp.unit, u.comment FROM job_programs jp LEFT JOIN units u ON u.unit=jp.unit "
                   "WHERE jp.program=? ORDER BY jp.unit", (p,)):
            out.append((r["unit"], r["comment"] or "", p))
    return out


def _issues_for(names, limit=None):
    """名前（表・表.列・プログラム・ジョブ）に関わる指摘の番号を返す。"""
    ids = []
    for n in _uniq(names):
        for r in q("SELECT DISTINCT issue FROM issue_refs WHERE ref=? OR ref LIKE ? OR ref LIKE ? ORDER BY issue",
                   (n, n + ".%", n + "(%")):
            ids.append(r["issue"])
    return _uniq(ids)[:limit] if limit else _uniq(ids)


_ISSUE_PREFIX_ORDER = {"D": 0, "SEC": 1, "OPS": 2, "U": 3, "B": 4}


def _issue_sort_key(iid):
    """指摘の並び: 不具合の可能性（D）→ 情報セキュリティ（SEC）→ 運用（OPS）→ 不明（U）→ 業務の意図（B）。"""
    m = re.match(r"([A-Z]+)-?(\d+)", iid)
    return (_ISSUE_PREFIX_ORDER.get(m.group(1), 9), int(m.group(2))) if m else (9, 0)


def _issue_brief(iid):
    r = q("SELECT * FROM issues WHERE id=?", (iid,))
    if r:
        r = r[0]
        return {"番号": iid, "種類": r["kind"], "内容": _short(r["content"], 150), "根拠": _short(r["evidence"], 80)}
    r = q("SELECT * FROM findings WHERE id=?", (iid,))
    if r:
        r = r[0]
        return {"番号": iid, "種類": r["face"] + "・" + r["aspect"], "重さ": r["severity"],
                "内容": _short(r["content"], 150), "根拠": f"{r['files']} {r['lines']}"}
    return {"番号": iid}


def _issue_counts(ids):
    cnt = OrderedDict()
    for iid in ids:
        b = _issue_brief(iid)
        k = b.get("種類", "?").split("・")[0]
        cnt[k] = cnt.get(k, 0) + 1
    return dict(cnt)


NAMES_KEY = "名前の一覧（略さない）"
LAYERS = ["STG", "DWH", "MRT", "RPT", "CTL", "MST"]


def _layer(name):
    """表・ファイルの層（STG_ など物理名の頭）。ファイルは「ファイル」、それ以外は「そのほか」。"""
    d = _ds_info(name)
    if d and d["kind"] != "table":
        return "ファイル"
    head = name.split("_")[0]
    return head if head in LAYERS else "そのほか"


def _by_layer(names):
    """名前を層ごとに分ける（STG → DWH → MRT → RPT → CTL → MST → そのほか → ファイルの順）。"""
    order = LAYERS + ["そのほか", "ファイル"]
    out = OrderedDict((k, []) for k in order)
    for n in _uniq(names):
        out[_layer(n)].append(n)
    return OrderedDict((k, v) for k, v in out.items() if v)


def _start_nodes(ref, kind):
    """影響調査・出どころの始まりの (表, 列) の並び。列が '*' なら表の全体。"""
    g = KIND_GROUP.get(kind)
    if g == "column":
        return [_split_col(ref)]
    if g == "dataset":
        return [(ref, "*")]
    return []


# ---------------------------------------------------------------- 影響調査

def impact(target):
    """その表・列（またはプログラム）を変えたとき、下流のどこに届くか。"""
    ref, kind, err = _pick(target, {"dataset", "column", "program"})
    if err:
        return dict(err, 道具="impact")
    reached, skipped, issues, starts, _marks = _impact_walk(ref, kind)
    return _impact_result(ref, kind, reached, skipped, issues, starts)


def _impact_walk(ref, kind):
    """影響のたどり（下流へ。値と条件）。返り: (届く先 dict, 除いた運用の出力, 辺の指摘, 始まり, 印のある辺)。"""
    marks = []
    if KIND_GROUP[kind] == "program":
        outs = [r["target_dataset"] for r in q(
            "SELECT DISTINCT e.target_dataset FROM edges e JOIN datasets d ON d.name=e.target_dataset "
            "WHERE e.program=? AND d.role<>'ops_output' ORDER BY 1", (ref,))]
        starts = [(o, "*") for o in outs]
    else:
        starts = _start_nodes(ref, kind)
    reached = OrderedDict()  # 表 → 情報
    skipped = set()
    visited = set(starts)
    queue = deque((s, 0, "値") for s in starts)
    issues = []
    while queue:
        (ds, col), depth, via = queue.popleft()
        if col == "*":
            val = q("SELECT * FROM edges WHERE superseded=0 AND source_kind='column' AND source_dataset=?", (ds,))
            cond = q("SELECT DISTINCT e.* FROM cond_refs c JOIN edges e ON e.id=c.edge "
                     "WHERE e.superseded=0 AND c.dataset=?", (ds,))
        else:
            val = q("SELECT * FROM edges WHERE superseded=0 AND source_kind='column' AND source_dataset=? "
                    "AND (source_column=? OR source_column='*')", (ds, col))
            cond = q("SELECT DISTINCT e.* FROM cond_refs c JOIN edges e ON e.id=c.edge "
                     "WHERE e.superseded=0 AND c.dataset=? AND (c.column=? OR c.column='*')", (ds, col))
        for e, how in [(e, "値") for e in val] + [(e, "条件") for e in cond]:
            td, tc = e["target_dataset"], e["target_column"]
            if td == ds:
                continue  # 同じ表への書き戻し（条件で自分を読む）は数えない
            info = _ds_info(td)
            if info is None or info["role"] == "ops_output":
                skipped.add(td)
                continue
            path_how = "値" if (via == "値" and how == "値") else "条件"
            h = reached.setdefault(td, {"名前": _label(td), "段": depth + 1, "届き方": path_how, "列": [],
                                        "書くプログラム": [], "根拠": [], "_kind": info["kind"]})
            if path_how == "値":
                h["届き方"] = "値"
            if tc not in h["列"]:
                h["列"].append(tc)
            if e["program"] not in h["書くプログラム"]:
                h["書くプログラム"].append(e["program"])
            if len(h["根拠"]) < 2:
                h["根拠"].append(e["evidence"].split(";")[0])
            if e["mark"] in ("推測", "不明"):
                h.setdefault("印", set()).add(f"【{e['mark']}】")
                marks.append(f"{e['source_dataset'] or '（元の表の無い書き）'} → {td}【{e['mark']}】"
                             f"（{e['program']}、{e['evidence'].split(';')[0]}）")
            issues += [x for x in (e["issue"] or "").split(";") if x]
            # 条件として効いた先は、行の選び方が変わるので表全体（*）から先へ、値・条件の両方でたどる
            nxt = (td, tc) if how == "値" else (td, "*")
            if nxt not in visited:
                visited.add(nxt)
                queue.append((nxt, depth + 1, path_how))
    return reached, skipped, issues, starts, _uniq(marks)


def _impact_result(ref, kind, reached, skipped, issues, starts):
    targets = list(reached.values())
    for h in targets:
        if "印" in h:
            h["印"] = "".join(sorted(h["印"]))
        h["列"] = h["列"][:8] + ([f"ほか {len(h['列']) - 8} 列"] if len(h["列"]) > 8 else [])
    targets.sort(key=lambda h: (h["段"], h["届き方"] != "値", h["名前"]))
    sends = []
    for name in reached:
        d = _ds_info(name)
        if d["send_id"]:
            sends.append({"ファイル": name, "送信のID": d["send_id"], "送り先": d["send_dest"],
                          "根拠": d["evidence"].split(";")[0]})
    progs = _uniq(p for h in targets for p in h["書くプログラム"])
    jobs = _jobs_of_programs(progs)
    rel = _issues_for([ref] + ([s[0] for s in starts] if KIND_GROUP[kind] != "column" else []))
    all_issues = sorted(_uniq(issues + rel), key=_issue_sort_key)
    lines = []
    for h in targets:
        # 印と根拠を列の並びより前に置く（まとめで後ろが切られても残るように）
        lines.append(f"段{h['段']}・{h['届き方']}: {h['名前']} ← {', '.join(h['書くプログラム'][:3])}"
                     f"{h.get('印', '')}（{h['根拠'][0] if h['根拠'] else ''}） 列[{', '.join(h['列'])}]")
    names = OrderedDict()
    names["値として届く先（層ごと）"] = _by_layer([k for k, h in reached.items() if h["届き方"] == "値"])
    names["条件として効く先（結合・絞り込みに使われ、その先へ流れる。層ごと）"] = _by_layer(
        [k for k, h in reached.items() if h["届き方"] == "条件"])
    names["送信ファイルと送り先"] = [f"{x['ファイル']} → {x['送り先']}（{x['送信のID']}）" for x in sends]
    return _with_note({
        NAMES_KEY: names,
        "道具": "impact", "対象": _label(ref), "対象の種類": kind,
        "まとめ": {"届く表・ファイル": len(targets),
                "うち値が流れる": sum(1 for h in targets if h["届き方"] == "値"),
                "うち条件だけで関わる": sum(1 for h in targets if h["届き方"] == "条件"),
                "書き込むプログラム": len(progs), "ジョブ": len(_uniq(j[0] for j in jobs)),
                "送信ファイル": len(sends)},
        "送信ファイルの根拠": [f"{x['送信のID']}: {x['根拠']}" for x in sends],
        "届く先（段・届き方・根拠）": _cap(lines, 25),
        "プログラムを動かすジョブ": _cap(_uniq(f"{u.split('/')[-1]}（{c}）: {p}" for u, c, p in jobs), 20),
        "関係する指摘": _cap_issues(all_issues, 20),
        "除いたもの": f"ログなど運用の出力 {len(skipped)} 件は数えていない" if skipped else "",
        "説明": "段は対象から何段目か。届き方「値」は値がそのまま・加工されて流れる、「条件」は抽出・結合の条件として行の選び方に効く。",
    })


# ---------------------------------------------------------------- 出どころ

def origin(target):
    """その帳票・ファイル・列が、どこから来たか（上流へ。値の流れと条件を分ける）。"""
    ref, kind, err = _pick(target, {"dataset", "column"})
    if err:
        return dict(err, 道具="origin")
    starts = _start_nodes(ref, kind)
    visited = set(starts)
    queue = deque((s, 0) for s in starts)
    flows, conds, nonval, links = [], OrderedDict(), [], OrderedDict()
    used_supp = 0
    marks = set()
    issues = []
    while queue:
        (ds, col), depth = queue.popleft()
        if col == "*":
            rows = q("SELECT * FROM edges WHERE superseded=0 AND target_dataset=? ORDER BY id", (ds,))
        else:
            rows = q("SELECT * FROM edges WHERE superseded=0 AND target_dataset=? AND "
                     "(target_column=? OR target_column='*') ORDER BY id", (ds, col))
        for e in rows:
            issues += [x for x in (e["issue"] or "").split(";") if x]
            # 印は値の流れの行だけで数える（条件だけの行の印は、値の出どころの確かさとは別）
            if e["mark"] in ("推測", "不明") and e["source_kind"] != "condition":
                marks.add(f"【{e['mark']}】{e['source_dataset'] or e['source_kind']}→{e['target_dataset']}")
            if e["mark"] == "補い":
                used_supp += 1
            for c in [x for x in (e["condition_columns"] or "").split(";") if x]:
                conds.setdefault(c, [])
                if e["program"] not in conds[c]:
                    conds[c].append(e["program"])
            if e["source_kind"] == "column" and e["source_dataset"] == e["target_dataset"]:
                continue  # 同じ表の中の受け渡し（前の値を引き継ぐなど）は、出どころとしては数えない
            if e["source_kind"] == "column":
                sd, sc = e["source_dataset"], e["source_column"]
                key = (sd, e["target_dataset"])
                lk = links.setdefault(key, {"元": _label(sd), "先": _label(e["target_dataset"]), "プログラム": [],
                                            "列の数": 0, "段": depth + 1})
                lk["列の数"] += 1
                if e["program"] not in lk["プログラム"]:
                    lk["プログラム"].append(e["program"])
                mark = "【補い】" if e["mark"] == "補い" else (
                    f"【{e['mark']}】" if e["mark"] in ("推測", "不明") else "")
                iss = [x for x in (e["issue"] or "").split(";") if x]
                # 印と根拠を前に置く（まとめで文字列の後ろが切られても残るように）
                step = (f"段{depth + 1}: {sd}.{sc} → {e['target_dataset']}.{e['target_column']} "
                        f"［{e['program']}］{mark}（{e['evidence'].split(';')[0]}）"
                        + f" 加工: {_short(e['transform'], 45)}")
                flows.append((depth + 1, step))
                if (sd, sc) not in visited:
                    visited.add((sd, sc))
                    queue.append(((sd, sc), depth + 1))
            elif e["source_kind"] != "condition":
                mk = f"【{e['mark']}】" if e["mark"] in ("推測", "不明") else ""
                nonval.append(f"{e['target_dataset']}.{e['target_column']} ← {e['source_kind']}{mk}"
                              f"（{e['evidence'].split(';')[0]}）: {_short(e['transform'], 70)}")
    # 条件として関わる表を、さらに上流へ（値の流れと条件の両方で）入口までたどる。
    # 実行管理の表（CTL_）は名前を並べるだけで、その先はたどらない（前のジョブの確認まで広がるため）
    cond_tables, cond_visited = OrderedDict(), set()
    cq = deque()
    for c in conds:
        dsn, coln = (c.rsplit(".", 1) + ["*"])[:2] if "." in c else (c, "*")
        cq.append((dsn, coln))
    while cq:
        node = cq.popleft()
        if node in cond_visited or node in visited:
            continue
        cond_visited.add(node)
        ds, col = node
        cond_tables.setdefault(ds, True)
        if ds.startswith("CTL_"):
            continue
        if col == "*":
            rows = q("SELECT * FROM edges WHERE superseded=0 AND target_dataset=?", (ds,))
        else:
            rows = q("SELECT * FROM edges WHERE superseded=0 AND target_dataset=? AND "
                     "(target_column=? OR target_column='*')", (ds, col))
        for e in rows:
            if e["source_kind"] == "column" and e["source_dataset"] != ds:
                cq.append((e["source_dataset"], e["source_column"]))
            for c in [x for x in (e["condition_columns"] or "").split(";") if x]:
                dsn, coln = (c.rsplit(".", 1) + ["*"])[:2] if "." in c else (c, "*")
                if dsn != ds:
                    cq.append((dsn, coln))
    # 入口（受信ファイル）
    recv = []
    cond_recv = []
    for (ds, _c) in list(cond_visited):
        d = _ds_info(ds)
        if d and d["kind"] == "file" and d["recv_id"] and ds not in cond_recv and                 not any(v[0] == ds for v in visited):
            cond_recv.append(ds)
    for (ds, _c) in visited:
        d = _ds_info(ds)
        if d and d["kind"] == "file" and (d["recv_id"] or d["role"] == "input"):
            if not any(r["_ds"] == ds for r in recv):
                h = q("SELECT src FROM hulft WHERE kind='RCVFILE' AND id=?", (d["recv_id"],))
                recv.append({"_ds": ds, "ファイル": _label(ds), "受信のID": d["recv_id"], "送り元": d["recv_from"],
                             "根拠": h[0]["src"] if h else d["evidence"].split(";")[0]})
    for r in recv:
        r.pop("_ds")
    # 入口の表（それより上流が無い表）
    tops = []
    for (ds, c) in visited:
        if (ds, c) in starts:
            continue
        has_up = q("SELECT 1 FROM edges WHERE superseded=0 AND target_dataset=? AND source_kind='column' LIMIT 1",
                   (ds,))
        d = _ds_info(ds)
        if not has_up and d and d["kind"] == "table" and _label(ds) not in tops:
            tops.append(_label(ds))
    cond_by_ds = OrderedDict()
    for c, progs in conds.items():
        dsn, coln = (c.rsplit(".", 1) + ["*"])[:2]
        cond_by_ds.setdefault(dsn, []).append(coln)
    link_list = [f"段{l['段']}: {l['元']} → {l['先']}［{', '.join(l['プログラム'])}］列 {l['列の数']} 個"
                 for l in sorted(links.values(), key=lambda x: x["段"])]
    flows = [f for _d, f in sorted(flows, key=lambda x: x[0])]
    is_col = KIND_GROUP[kind] == "column"
    # 入口から対象までの経路を 1 行にする（段の深いものから。同じ段の表は「・」でつなぐ）
    levels = OrderedDict()
    for (sd, _td), l in links.items():
        levels.setdefault(l["段"], [])
        if sd not in levels[l["段"]]:
            levels[l["段"]].append(sd)
    seen_ds, chain = set(), []
    for d in sorted(levels, reverse=True):
        names = [x for x in levels[d] if x not in seen_ds]
        seen_ds.update(names)
        if names:
            chain.append("・".join(names[:4]) + (f"ほか{len(names) - 4}" if len(names) > 4 else ""))
    chain.append(_split_col(ref)[0] if is_col else ref)
    if chain and recv:
        r0 = [r for r in recv if r["ファイル"].startswith(chain[0].split("・")[0])]
        if r0 and r0[0]["受信のID"]:
            chain[0] += f"（{r0[0]['送り元']} から受信、{r0[0]['受信のID']}）"
    start_ds = {s[0] for s in starts}
    val_src = [sd for (sd, _td) in links.keys() if sd not in start_ds]
    cond_src = [d for d in list(cond_by_ds) + list(cond_tables) if d not in start_ds]
    names = OrderedDict()
    names["受信ファイル（入口）"] = [f"{r['ファイル']}（{r['送り元']}、{r['受信のID']}）" if r["受信のID"]
                             else r["ファイル"] for r in recv]
    names["値の流れの元（層ごと）"] = _by_layer(val_src)
    names["条件として関わる表（結合・絞り込み・区分の判定。その上流も入口まで。層ごと）"] = _by_layer(cond_src)
    if cond_recv:
        names["条件の側の入口（受信ファイル）"] = [
            f"{_label(x)}（{_ds_info(x)['recv_from']}、{_ds_info(x)['recv_id']}）" for x in sorted(cond_recv)]
    res = {
        NAMES_KEY: names,
        "道具": "origin", "対象": _label(ref), "対象の種類": kind,
        "経路（入口から対象まで。値の流れ）": " → ".join(chain),
        "まとめ": {"受信ファイル": len(recv), "通る表・ファイル": len(_uniq(l["元"] for l in links.values())),
                "値の流れ（列）": len(flows), "条件として関わる表・ファイル（上流も含む。一覧と同じ数）": sum(len(v) for v in _by_layer(cond_src).values()), "うち直接の条件の表": len(cond_by_ds),
                "制御ファイルで補ったつながり": used_supp,
                "印のある所": _cap(sorted(marks), 4) or "なし"},
        "受信ファイル（入口）": recv,
        "上流の表（これより上が無い表）": tops,
    }
    if is_col:
        # 長いときは中ほどを略す（出どころの答えには、対象のすぐ上と入口の受信ファイルの両端が要る）
        if len(flows) > 9:
            flows = flows[:4] + [f"…中略 {len(flows) - 9} 件…"] + flows[-5:]
        res["値の流れ"] = flows
    else:
        res["表のつながり"] = _cap(link_list, 20)
        res["値の流れ"] = _cap(flows, 6)
    res["値が列から来ないもの（定数・システム値など）"] = _cap(nonval, 4)
    res["条件として関わる列"] = _cap([f"{d}: {', '.join(_uniq(cs)[:5])}" for d, cs in cond_by_ds.items()],
                              6 if is_col else 10)
    res["関係する指摘"] = _cap_issues(sorted(_uniq(issues + _issues_for([ref])), key=_issue_sort_key), 12)
    res["説明"] = "段は対象から上流へ何段目か。値の流れ＝値の元、条件＝行の選び方に効く列。補い＝解析では不明だった受信ファイル→STG_ を制御ファイルの定義で機械で補ったもの。"
    return _with_note(res)


# ---------------------------------------------------------------- 障害対応

def _unit(path):
    r = q("SELECT * FROM units WHERE unit=?", (path,))
    return r[0] if r else None


def _children(path):
    return [r for r in q("SELECT * FROM units WHERE unit LIKE ? ORDER BY unit", (path + "/%",))]


def _order_of(path):
    """ユニットの先行・後続（同じ階層の順序、待ち合わせ、ajsentry）。"""
    u = _unit(path)
    preds, succs = [], []
    if u:
        for r in q("SELECT * FROM unit_order WHERE jobnet=? AND succ=?", (u["parent"], u["short"])):
            preds.append({"ユニット": f"{u['parent']}/{r['pred']}", "種類": r["kind"], "根拠": r["src"]})
        for r in q("SELECT * FROM unit_order WHERE jobnet=? AND pred=?", (u["parent"], u["short"])):
            succs.append({"ユニット": f"{u['parent']}/{r['succ']}", "種類": r["kind"], "根拠": r["src"]})
    for r in q("SELECT * FROM unit_order WHERE jobnet='' AND succ=?", (path,)):
        preds.append({"ユニット": r["pred"], "種類": r["kind"], "根拠": r["src"]})
    for r in q("SELECT * FROM unit_order WHERE jobnet='' AND pred=?", (path,)):
        succs.append({"ユニット": r["succ"], "種類": r["kind"], "根拠": r["src"]})
    # シェルからの起動（ajsentry）: このユニットのジョブが呼ぶシェルが登録するジョブネット
    for jp in q("SELECT DISTINCT shell FROM job_programs WHERE unit=? OR unit LIKE ?", (path, path + "/%")):
        for r in q("SELECT * FROM unit_order WHERE jobnet='' AND pred LIKE ?", ("%/" + jp["shell"],)):
            succs.append({"ユニット": r["succ"], "種類": r["kind"] + f"（{jp['shell']}）", "根拠": r["src"]})
    return preds, succs


def _downstream_units(path):
    """そのユニットが止まったとき、動かなくなるユニット（異常通知 rj を除く）。"""
    stopped = []
    seen = set()
    frontier = [path]
    # 上の階層へもたどる: 自分 → 親のジョブネットも終わらないので、親の後続も動かない
    p = path
    while p:
        frontier.append(p)
        u = _unit(p)
        p = u["parent"] if u and u["parent"] else ""
    queue = deque(frontier)
    while queue:
        cur = queue.popleft()
        _p, succs = _order_of(cur)
        for s in succs:
            n = s["ユニット"]
            u = _unit(n)
            if n in seen or (u and u["kind"] == "rj"):
                continue
            seen.add(n)
            stopped.append((n, s["種類"]))
            queue.append(n)
            for c in _children(n):
                if c["kind"] != "rj" and c["unit"] not in seen:
                    seen.add(c["unit"])
                    stopped.append((c["unit"], "上のジョブネットが動かない"))
    return stopped


def _program_file(p):
    """プログラムのソースファイル（processes.evidence の最初のパス）。"""
    r = q("SELECT evidence FROM processes WHERE name=?", (p,))
    if not r or not r[0]["evidence"]:
        return ""
    return r[0]["evidence"].split(";")[0].split(":")[0]


def _via_common_parts(p):
    """プログラム p が共通部品（例 PKG_PARTITION_UTIL.EXCHANGE_FOR）を呼んで書く表。

    共通部品の書きの行（edges）のうち、根拠に p のソースファイルが出てくるものを p の書きとみなす
    （例: PRC_DWH_LOAN_BALANCE が作業表 DWH_LOAN_BALANCE_WK と DWH_LOAN_BALANCE_DAILY のパーティションを交換する）。
    """
    f = _program_file(p)
    if not f:
        return []
    callees = _uniq(r["callee"] for r in q(
        "SELECT DISTINCT callee FROM calls WHERE (caller=? OR caller LIKE ?) AND callee NOT LIKE ? "
        "AND callee NOT LIKE 'PKG_CTL_COMMON%' ORDER BY 1", (p, p + ".%", p + ".%")))
    out = []
    for c in callees:
        for r in q("SELECT DISTINCT target_dataset FROM edges WHERE process=? AND instr(evidence, ?)>0 "
                   "ORDER BY 1", (c, f)):
            out.append((r["target_dataset"], c))
    return out


def _outputs_of_programs(programs, include_ops=False, via=None):
    """プログラムが書く表・ファイル（共通部品を通した書きも含む）。via に dict を渡すと、共通部品の経由を記録する。"""
    outs = OrderedDict()
    for p in programs:
        rows = [(r["target_dataset"], None) for r in
                q("SELECT DISTINCT e.target_dataset FROM edges e WHERE e.program=? ORDER BY 1", (p,))]
        rows += _via_common_parts(p)
        for ds, part in rows:
            d = _ds_info(ds)
            if d is None or (d["role"] == "ops_output" and not include_ops):
                continue
            outs.setdefault(ds, p)
            if part and via is not None and ds not in via:
                via[ds] = f"{p} → {part}"
    return outs


def _rerun_notes(programs):
    """設計書の「止まったときと再実行」から、そのプログラムの行を抜く。"""
    notes = []
    for p in programs:
        pk = [r["package"] for r in q("SELECT package FROM doc_targets WHERE program=?", (p,))]
        for pkg in pk:
            secs = q("SELECT * FROM doc_sections WHERE package=? AND file LIKE '%20-basic-design.md' "
                     "AND heading LIKE '%再実行%'", (pkg,))
            funcs = q("SELECT * FROM doc_sections WHERE package=? AND file LIKE '%20-basic-design.md' "
                      "AND heading LIKE '%機能の一覧%'", (pkg,))
            fids = set()
            for f in funcs:
                for ln in f["text"].splitlines():
                    if p in ln:
                        m = re.match(r"\|\s*([FS]\d+)\s*\|", ln)
                        if m:
                            fids.add(m.group(1))
            for s in secs:
                for ln in s["text"].splitlines():
                    m = re.match(r"\|\s*([FS]\d+)\s*\|", ln)
                    if m and (not fids or m.group(1) in fids):
                        cells = [c.strip() for c in ln.strip("|").split("|")]
                        notes.append({"プログラム": p, "機能": m.group(1),
                                      "止まったとき": _short(cells[1] if len(cells) > 1 else "", 120),
                                      "流し直すと": _short(cells[2] if len(cells) > 2 else "", 140),
                                      "根拠": f"{s['file']}:{s['start_line']}"})
    return notes


def job_trouble(target):
    """そのジョブ・ジョブネットが止まったとき: 何を呼び何を書くか、先行・後続、作られなくなるもの、流し直しの注意。"""
    ref, kind, err = _pick(target, {"unit", "program"})
    if err:
        return dict(err, 道具="job_trouble")
    if KIND_GROUP[kind] == "program":
        jobs = _uniq(j[0] for j in _jobs_of_programs([ref]))
        if not jobs:
            return {"道具": "job_trouble", "見つからない": True, "対象": target,
                    "候補": [], "理由": f"{ref} を呼ぶジョブが知識ベースに無い"}
        ref, kind = jobs[0], "ジョブ"
    u = _unit(ref)
    jobs = [u] if u["kind"] in ("j", "rj") else [c for c in _children(ref) if c["kind"] == "j"]
    job_list, programs = [], []
    for j in jobs:
        jp = q("SELECT * FROM job_programs WHERE unit=?", (j["unit"],))
        ps = _uniq(r["program"] for r in jp)
        programs += [p for p in ps]
        shell = f"{jp[0]['shell']} {jp[0]['params']}".strip() if jp else j["sc"]
        called = [_label(p) for p in ps if p != (jp[0]["shell"] if jp else "")]
        job_list.append(f"{j['short']}（{j['comment']}）: {shell}" + (f" → {', '.join(called)}" if called else "")
                        + f"（{jp[0]['src'] if jp else j['src']}）")
    programs = _uniq(programs)
    via = {}
    writes = _outputs_of_programs(programs, via=via)
    preds, succs = _order_of(ref)
    sched = []
    p = ref
    while p:
        for s in q("SELECT * FROM schedule WHERE unit=?", (p,)):
            sched.append(f"{s['unit']}: {s['text']}（{s['src']}）")
        uu = _unit(p)
        p = uu["parent"] if uu and uu["parent"] else ""
    down = _downstream_units(ref)
    down_jobs = [n for n, _ in down if (_unit(n) or {"kind": ""})["kind"] == "j"]
    down_progs = _uniq(r["program"] for n in down_jobs for r in q("SELECT program FROM job_programs WHERE unit=?",
                                                                  (n,)))
    lost = _outputs_of_programs(down_progs)
    lost_tables = [_label(n) for n in lost if (_ds_info(n)["kind"] == "table") and n not in writes]
    lost_sends = []
    for n in list(writes) + list(lost):
        d = _ds_info(n)
        if d["send_id"]:
            lost_sends.append(f"{n} → {d['send_dest']}（{d['send_id']}）")
    notify = [c["unit"] for c in q("SELECT * FROM units WHERE kind='rj' AND parent=? AND short=?",
                                   (u["parent"] or ref, "R_" + u["short"]))]
    if not notify:
        pp = u["parent"]
        while pp and not notify:
            pu = _unit(pp)
            if pu:
                notify = [c["unit"] for c in q("SELECT * FROM units WHERE kind='rj' AND short=?",
                                               ("R_" + pu["short"],))]
            pp = pu["parent"] if pu else ""
    rel_ids = _issues_for(programs + [ref, u["short"]] + [j["short"] for j in jobs] + list(writes))
    rel_ids = sorted(rel_ids, key=lambda i: (0 if i.startswith("D") else 1 if i.startswith(("OPS", "SEC")) else 2,
                                             _issue_sort_key(i)))
    def ord_line(x):
        uu = _unit(x["ユニット"])
        k = "異常通知（rj。異常で終わったときに動く）" if uu and uu["kind"] == "rj" else x["種類"]
        c = f"（{uu['comment']}）" if uu and uu["comment"] else ""
        return f"{x['ユニット']}{c}: {k}［{x['根拠']}］"

    reruns = [f"{n['プログラム']} {n['機能']}: 止まったとき＝{n['止まったとき']}／流し直すと＝{n['流し直すと']}（{n['根拠']}）"
              for n in _rerun_notes(programs)]
    briefs = []
    for i in rel_ids[:5]:
        b = _issue_brief(i)
        briefs.append(f"{i}（{b.get('種類', '')}{'・重さ ' + b['重さ'] if '重さ' in b else ''}）: "
                      f"{_short(b.get('内容', ''), 110)}")
    names = OrderedDict()
    names["このジョブが書く表・ファイル（共通部品を通した書きも含む）"] = _by_layer(writes)
    if via:
        names["共通部品を通した書き"] = [f"{ds}（{v}）" for ds, v in via.items()]
    names["止まったとき作られなくなる表（後続の分。層ごと）"] = _by_layer(
        [n for n in lost if _ds_info(n)["kind"] == "table" and n not in writes])
    names["止まったとき送られなくなるファイルと送り先"] = _uniq(lost_sends)
    return _with_note({
        NAMES_KEY: names,
        "道具": "job_trouble", "対象": f"{ref}（{u['comment']}）", "対象の種類": kind,
        "スケジュール": [_short(x, 120) for x in sched],
        "ジョブと呼ぶもの": _cap(job_list, 10),
        "このジョブが書く表・ファイル（論理名つき）": _cap([_label(n) for n in writes], 12),
        "先行（これが終わってから動く）": [ord_line(x) for x in preds],
        "後続（これの後に動く）": [ord_line(x) for x in succs],
        "止まったとき作られなくなる表（論理名つき）": _cap(lost_tables, 12),
        "止まったとき動かなくなるジョブネット": [f"{n}（{k}）" for n, k in down if _unit(n) and _unit(n)["kind"] == "n"],
        "止まったとき動かなくなるジョブの数": len(down_jobs),
        "異常通知": notify,
        "流し直すときの注意（設計書）": _cap(reruns, 4),
        "関係する指摘": briefs + ([f"…ほか {len(rel_ids) - 5} 件: {', '.join(rel_ids[5:20])}"] if len(rel_ids) > 5 else []),
    })


# ---------------------------------------------------------------- 不備の照会

SEV = {"高": 0, "中": 1, "低": 2, "": 3}

_ID_PAT = re.compile(r"\b(?:CDWH[SR]\d+|(?:STG|DWH|MRT|RPT|CTL|MST|PKG|PRC|SEQ|DIR)_[A-Z0-9_]+|PUBLIC|"
                     r"[A-Za-z0-9_<>]+\.(?:sh|sql|env|ctl|prm|ajs|csv|dat|log))\b")


def _finding_names(iid, r_is, r_f):
    """指摘の対象の名前（表・ファイル・プログラム・定義の ID）。関わる項目・対象の名前・対象ファイル・根拠から拾う。

    表.列 は表にまとめる。内容の文からは定義の ID（CDWHS01 など）と PUBLIC だけを拾う。
    """
    raw = []
    if r_f is not None:
        raw.append(r_f["target_name"])
        raw += _ID_PAT.findall(r_f["target_name"] or "")
        raw += _ID_PAT.findall(r_f["files"] or "")
        raw += [x for x in _ID_PAT.findall(r_f["content"] or "")]
    if r_is is not None:
        raw += re.findall(r"`([^`]+)`", r_is["items"] or "")
        raw += _ID_PAT.findall(r_is["evidence"] or "")
        raw += [x for x in _ID_PAT.findall(r_is["content"] or "") if re.match(r"CDWH[SR]\d|PUBLIC", x)]
    out = []
    for x in raw:
        x = (x or "").strip().strip("`")
        if not x:
            continue
        if "." in x and not re.search(r"\.(?:sh|sql|env|ctl|prm|ajs|csv|dat|log)$", x):
            ds, _col = _split_col(x)
            if _ds_info(ds):
                x = ds
        x = x.split("/")[-1] if "/" in x and not x.startswith("/CDWH") else x
        out.append(x)
    return _uniq(out)


_KANJI_NUM = {"一": "1", "二": "2", "三": "3", "四": "4", "五": "5", "六": "6", "七": "7", "八": "8", "九": "9",
              "十": "10"}
_STOP = (r"(不具合|バグ|業務の意図|不明|セキュリティ|情報|運用|重大|深刻|重い|指摘|不備|一覧|教えて|ください|"
         r"関する|関して|について|扱い|まわり|周り|ありますか|あります|"
         r"[はがをにのでともや、。？?！!「」『』（）()]|ある|ない|どんな|すべて|全部|重さ|高|中|低|の可能性|問題)")


def _variants(word):
    """語の表記ゆれ（一般的なものだけ）: 漢数字 ↔ 算用数字、数字の後の空白の有無、全角英数 → 半角、
    か月・ヶ月・カ月、英字の大文字小文字（LIKE は英字の大小を区別しない）。"""
    w = word.strip()
    w = w.translate(str.maketrans("０１２３４５６７８９ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ",
                                  "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
    out = {w}
    digits = "".join(_KANJI_NUM.get(ch, ch) for ch in w)
    out.add(digits)
    for x in list(out):
        out.add(re.sub(r"(\d)\s+", lambda m: m.group(1), x))  # 2 重 → 2重
        out.add(re.sub(r"(\d)(?=[^\d\sA-Za-z])", lambda m: m.group(1) + " ", x))  # 2重 → 2 重
    for x in list(out):
        for a in ("か月", "ヶ月", "カ月", "ケ月"):
            if a in x:
                for b in ("か月", "ヶ月", "カ月", "ケ月", "月"):
                    out.add(x.replace(a, b))
    # 算用数字 → 漢数字（1 桁だけ）
    rev = {v: k for k, v in _KANJI_NUM.items() if len(v) == 1}
    for x in list(out):
        out.add(re.sub(r"(?<!\d)(\d)(?!\d)", lambda m: rev.get(m.group(1), m.group(1)), x))
    return sorted(v for v in out if len(v) >= 2)


def _query_words(text):
    """質問文から探す語を拾う: 括弧の中の英字の語（例 暗号キー（PASSWORD） の PASSWORD）と、言い回しを除いた残り。"""
    words = re.findall(r"[（(]\s*([A-Za-z][A-Za-z0-9_\-]+)\s*[)）]", text)
    rest = re.sub(_STOP, " ", text)
    words += [w for w in rest.split() if len(w) >= 2]
    return _uniq(words)


def _word_hits(word):
    """語（表記ゆれを含む）が、指摘のどれかの欄に出てくる指摘の番号。"""
    ids = []
    for v in _variants(word):
        like = "%" + v + "%"
        ids += [r["id"] for r in q(
            "SELECT id FROM issues WHERE content LIKE ? OR items LIKE ? OR evidence LIKE ? OR kind LIKE ? "
            "OR origin LIKE ? OR ask LIKE ? OR id LIKE ?", (like,) * 7)]
        ids += [r["id"] for r in q(
            "SELECT id FROM findings WHERE content LIKE ? OR aspect LIKE ? OR target_name LIKE ? "
            "OR files LIKE ? OR lines LIKE ? OR face LIKE ? OR prior LIKE ? OR id LIKE ?", (like,) * 8)]
    return _uniq(ids)


def findings(query, keywords=None):
    """指摘（issues.csv の B/U/D と seccheck の SEC/OPS）を、番号・対象の名前・種類・重さ・語で探す。

    keywords（言い換えの語のリスト）を渡すと、語ごとに探して合わせ、多くの語に当たった指摘を上にする。
    """
    text = (query or "").strip()
    keywords = [k for k in (keywords or []) if isinstance(k, str) and k.strip()]
    conds = []
    ids = [m.upper() for m in re.findall(r"\b(?:SEC-\d+|OPS-\d+|[BUD]\d+)\b", text, flags=re.I)]
    kinds = []
    if re.search(r"不具合|バグ", text):
        kinds.append("不具合の可能性")
    if re.search(r"業務の意図", text):
        kinds.append("業務の意図")
    if re.search(r"(?<!不)明確でない|不明", text):
        kinds.append("不明")
    faces = []
    if re.search(r"セキュリティ|情報漏|権限|パスワード|認証", text):
        faces.append("情報セキュリティ")
    if re.search(r"運用", text):
        faces.append("運用の定義")
    sevs = re.findall(r"重さ[がは]?([高中低])|([高中低])リスク|重大|深刻", text)
    sev = set()
    for a, b in sevs:
        sev.add(a or b or "高")
    if re.search(r"重大|深刻|重い", text):
        sev.add("高")
    # 対象の名前
    names = []
    if not ids:
        for f in scan_names(text):
            if KIND_GROUP.get(f["kind"]) in ("dataset", "column", "program", "unit"):
                names.append(f["ref"])
                if KIND_GROUP.get(f["kind"]) == "unit":
                    names.append(f["ref"].split("/")[-1])
        if not names:
            # 名前として強く当たるとき（完全一致・前方一致）だけ名前とみなす。部分一致（例「マスク」が
            # 論理名「分析用顧客（マスク済み）」に当たる）は名前にせず、語として探す
            ref, kind, err = _pick(text, {"dataset", "column", "program", "unit"})
            top = [c for c in resolve(text)["candidates"]
                   if KIND_GROUP.get(c["kind"]) in ("dataset", "column", "program", "unit")]
            if not err and len(_clean(text)) >= 3 and top and top[0]["score"] >= 70:
                names.append(ref)
                if KIND_GROUP.get(kind) == "unit":
                    names.append(ref.split("/")[-1])
    hit = []
    how = []
    word_count = {}
    if ids:
        hit = ids
        how.append("番号")
    elif names:
        hit = _issues_for(names)
        for n in names:
            # 指摘の本文に名前が出てくるもの（関わる項目に無くても）
            hit += [r["id"] for r in q("SELECT id FROM issues WHERE content LIKE ?", ("%" + n + "%",))]
            hit += [r["id"] for r in q("SELECT id FROM findings WHERE content LIKE ? OR target_name LIKE ? "
                                       "OR files LIKE ?", ("%" + n + "%",) * 3)]
        how.append("対象の名前: " + ", ".join(_uniq(names)))
    if not ids:
        # 語で探す（種類・重さ・言い回しの語を除いた残り）。名前が見つかっても、語でも探して合わせる
        # （例「マスク」は MRT_CUSTOMER_MSK の論理名にも当たるが、観点「マスクの効き方」の SEC-04 も要る）
        words = _query_words(text)
        for k in keywords:
            for w in _query_words(k):
                if w not in words:
                    words.append(w)
        if words:
            # 全部の欄で探す（内容・観点・対象の名前・対象ファイル・行・種類・関わる項目・根拠・出どころ）。
            # 語ごとに当たった数を数え、多くの語に当たった指摘を上にする
            for w in words:
                for iid in _word_hits(w):
                    word_count[iid] = word_count.get(iid, 0) + 1
                    hit.append(iid)
            how.append("語: " + ", ".join(words))
        elif not names:
            hit = [r["id"] for r in q("SELECT id FROM issues")] + [r["id"] for r in q("SELECT id FROM findings")]
            how.append("全件")
    # 種類の語（不具合・セキュリティなど）は、名前や語が無く全件から選ぶときだけ絞り込みに使う。
    # 名前・語があるときは並べ替えにだけ使う（例「パスワード」は不具合 D4 にもセキュリティ SEC-01 にも出る）
    filter_by_kind = "全件" in how
    hit = _uniq(hit)
    items = []
    for iid in hit:
        b = _issue_brief(iid)
        if "種類" not in b:
            continue
        r_is = q("SELECT * FROM issues WHERE id=?", (iid,))
        r_f = q("SELECT * FROM findings WHERE id=?", (iid,))
        if filter_by_kind and (kinds or faces):
            ok = (r_is and r_is[0]["kind"] in kinds) or (r_f and r_f[0]["face"] in faces)
            if not ok:
                continue
        if sev and not (r_f and r_f[0]["severity"] in sev):
            if not (r_is and r_is[0]["kind"] == "不具合の可能性" and "高" in sev and not r_f):
                continue
        if r_is:
            b["関わる項目"] = _short(r_is[0]["items"], 90)
        else:
            b["対象の名前"] = r_f[0]["target_name"]
            b["確からしさ"] = r_f[0]["certainty"]
        b["_names"] = _finding_names(iid, r_is[0] if r_is else None, r_f[0] if r_f else None)
        items.append(b)
    # 並び: 重さ（高 → 中 → 低）→ 不具合の可能性 → 不明 → 業務の意図
    items.sort(key=lambda b: (-word_count.get(b["番号"], 0),
                              SEV.get(b.get("重さ", ""), 3) if "重さ" in b else
                              (3 if b["種類"] == "不具合の可能性" else 4 if b["種類"] == "不明" else 5),
                              _issue_sort_key(b["番号"])))
    cnt = OrderedDict()
    for b in items:
        k = b["種類"].split("・")[0] + (f"（重さ {b['重さ']}）" if "重さ" in b else "")
        cnt[k] = cnt.get(k, 0) + 1
    head = [f"{b['番号']}（{b['種類'].split('・')[0]}{'・重さ ' + b['重さ'] if '重さ' in b else ''}）: "
            + ("、".join(b["_names"]) if b["_names"] else "対象の名前なし") for b in items]
    items = [f"{b['番号']}: {_short(b['内容'], 130)}（{_short(b.get('根拠', ''), 60)}）" for b in items]
    return {NAMES_KEY: {"当たった指摘（番号・種類・重さ: 対象の名前）": head},
            "道具": "findings", "検索語": text, "探し方": "・".join(how),
            "しぼり込み": {"種類": (kinds + faces) if filter_by_kind else [], "重さ": sorted(sev)},
            "件数": len(items), "内訳": dict(cnt), "指摘の内容": _cap(items, 12),
            "説明": "B=業務の意図、U=不明、D=不具合の可能性（解析が出した人の判断が要る所）。SEC=情報セキュリティ、OPS=運用の定義（点検の指摘）。"}


# ---------------------------------------------------------------- 引き継ぎ

def _doc_overview(name):
    """プログラムの役割。基本設計書の「機能の一覧」でそのプログラムの行を先に、まとまり全体の要約を後に返す。

    まとまり（例 MRT_DAILY は 4 本の組）の要約だけを渡すと、LLM が組全体の説明をそのプログラムの役割として書くので、
    まとまり全体のものだとはっきり書き分ける。
    """
    own, whole = [], []
    for r in q("SELECT package FROM doc_targets WHERE program=?", (name,)):
        pkg = r["package"]
        for f in q("SELECT * FROM doc_sections WHERE package=? AND file LIKE '%20-basic-design.md' "
                   "AND heading LIKE '%機能の一覧%'", (pkg,)):
            for i, ln in enumerate(f["text"].splitlines()):
                if ln.startswith("|") and (f"`{name}`" in ln or f"`{name}." in ln):
                    cells = [c.strip() for c in ln.strip().strip("|").split("|")]
                    if len(cells) >= 3:
                        own.append(f"{cells[0]} {cells[1]}: {cells[2]}（{f['file']}:{f['start_line'] + i}）")
        progs = [x["program"] for x in q("SELECT program FROM doc_targets WHERE package=? AND program<>?",
                                         (pkg, pkg))]
        for s in q("SELECT * FROM doc_sections WHERE package=? AND file LIKE '%10-overview.md' "
                   "AND heading LIKE '1.%' ORDER BY start_line LIMIT 1", (pkg,)):
            body = "\n".join(s["text"].splitlines()[1:])
            head = (f"まとまり {pkg} 全体（{len(progs)} 本の組。このプログラムだけの説明ではない）"
                    if len(progs) > 1 or pkg != name else f"{pkg} 全体")
            whole.append(f"{head}: {_short(body, 300)}（{s['file']}:{s['start_line']}）")
    return own, whole


def _doc_mentions(name, limit=2):
    rows = q("SELECT * FROM doc_sections WHERE instr(text, ?)>0 ORDER BY "
             "CASE WHEN file LIKE '%10-overview.md' THEN 0 WHEN file LIKE 'ai/CDWH/overall%' THEN 1 ELSE 2 END, id",
             (name,))
    out = []
    for s in rows[:limit]:
        idx = s["text"].find(name)
        seg = s["text"][max(0, idx - 80): idx + 220]
        out.append({"文書": f"{s['file']}:{s['start_line']}（{s['heading']}）", "抜粋": _short(seg, 280)})
    return out


def handover(target):
    """プログラム・表・ジョブネットの役割、入出力、呼び出し元、関係する指摘の件数をまとめる。"""
    ref, kind, err = _pick(target, {"program", "dataset", "unit", "column"})
    if err:
        return dict(err, 道具="handover")
    g = KIND_GROUP[kind]
    res = {"道具": "handover", "対象": _label(ref), "対象の種類": kind}
    if g == "column":
        ds, col = _split_col(ref)
        c = q("SELECT * FROM columns WHERE dataset=? AND column=?", (ds, col))
        if c:
            res["列の定義"] = {"論理名": c[0]["logical_name"], "型": c[0]["data_type"], "根拠": c[0]["evidence"]}
        ref, g = ds, "dataset"
        res["表"] = _label(ds)
    if g == "program":
        name = ref.split(".")[0] if kind == "サブプログラム" else ref
        p = q("SELECT * FROM processes WHERE name=?", (name,))
        res["論理名"] = p[0]["logical_name"] if p else ""
        res["根拠"] = p[0]["evidence"] if p else ""
        own, whole = _doc_overview(name)
        if own:
            res["このプログラムの役割（設計書の機能の一覧）"] = own
        if whole:
            res["参考: まとまり全体の要約"] = whole
        if not own and not whole:
            res["設計書の記述"] = _doc_mentions(name, 1)
        res["動かすジョブ"] = [f"{u}（{c}）" for u, c, _ in _jobs_of_programs([name])]
        callers = [r["caller"] for r in q("SELECT DISTINCT caller FROM calls WHERE (callee=? OR callee LIKE ?) "
                                          "AND caller NOT LIKE ?", (name, name + ".%", name + "%"))]
        res["呼び出し元"] = callers[:10]
        callees = [r["callee"] for r in q("SELECT DISTINCT callee FROM calls WHERE (caller=? OR caller LIKE ?) "
                                          "AND callee NOT LIKE ?", (name, name + ".%", name + "%"))]
        res["呼ぶ部品"] = _uniq(c.split(".")[0] if c.startswith("PKG_") else c for c in callees)[:10]
        ins = _uniq(r["source_dataset"] for r in q("SELECT DISTINCT source_dataset FROM edges WHERE program=? "
                                                   "AND source_dataset<>'' ORDER BY 1", (name,)))
        conds = _uniq(r["dataset"] for r in q("SELECT DISTINCT c.dataset FROM cond_refs c JOIN edges e "
                                              "ON e.id=c.edge WHERE e.program=? ORDER BY 1", (name,)))
        res["読む表・ファイル"] = [_label(x) for x in _uniq(ins + conds)]
        res["書く表・ファイル"] = [_label(x) for x in _outputs_of_programs([name])]
        ids = _issues_for([name])
    elif g == "dataset":
        d = _ds_info(ref)
        res.update({"論理名": d["logical_name"], "種類": d["kind"], "役割": d["role"], "メモ": _short(d["note"], 200),
                    "根拠": d["evidence"]})
        if d["send_id"]:
            res["送信"] = f"{d['send_id']} → {d['send_dest']}"
        if d["recv_id"]:
            res["受信"] = f"{d['recv_id']}（{d['recv_from']}）"
        res["列の数"] = q("SELECT COUNT(*) n FROM columns WHERE dataset=?", (ref,))[0]["n"]
        writers = _uniq(r["program"] for r in q("SELECT DISTINCT program FROM edges WHERE target_dataset=? "
                                                "AND superseded=0 ORDER BY 1", (ref,)))
        readers = _uniq([r["program"] for r in q("SELECT DISTINCT program FROM edges WHERE source_dataset=? "
                                                 "ORDER BY 1", (ref,))] +
                        [r["program"] for r in q("SELECT DISTINCT e.program FROM cond_refs c JOIN edges e "
                                                 "ON e.id=c.edge WHERE c.dataset=? ORDER BY 1", (ref,))])
        res["書くプログラム"] = [_label(x) for x in writers]
        res["読むプログラム"] = [_label(x) for x in readers if x not in writers][:12]
        res["関わるジョブ"] = _uniq(f"{u}（{c}）" for u, c, _ in _jobs_of_programs(writers))
        res["設計書の記述"] = _doc_mentions(ref, 2)
        ids = _issues_for([ref])
    else:  # unit
        u = _unit(ref)
        res["コメント"] = u["comment"]
        res["根拠"] = u["src"]
        sched = q("SELECT * FROM schedule WHERE unit=?", (ref,))
        res["スケジュール"] = [s["text"] for s in sched]
        kids = [c for c in _children(ref) if c["kind"] in ("j", "n")] if u["kind"] == "n" else [u]
        progs = []
        jl = []
        for c in kids:
            if c["kind"] != "j":
                jl.append(f"{c['short']}（{c['comment']}）")
                continue
            ps = _uniq(r["program"] for r in q("SELECT program FROM job_programs WHERE unit=?", (c["unit"],)))
            progs += ps
            jl.append(f"{c['short']}（{c['comment']}）: {', '.join(ps)}")
        res["中のジョブ"] = jl
        preds, succs = _order_of(ref)
        res["先行"] = [p["ユニット"] + "（" + p["種類"] + "）" for p in preds]
        res["後続"] = [s["ユニット"] + "（" + s["種類"] + "）" for s in succs]
        res["書く表・ファイル"] = [_label(x) for x in _outputs_of_programs(_uniq(progs))]
        res["設計書の記述"] = _doc_mentions(u["short"], 2)
        ids = _issues_for(_uniq(progs) + [ref, u["short"]] + [c["short"] for c in kids])
    ids = sorted(ids, key=_issue_sort_key)
    # 名前の一覧（略さない）: 入出力・関わるプログラム・ジョブ
    names = OrderedDict()
    for k in ("読む表・ファイル", "書く表・ファイル", "書くプログラム", "読むプログラム", "動かすジョブ", "関わるジョブ",
              "中のジョブ"):
        if res.get(k):
            names[k] = [re.sub(r"（.*$", "", x) if k != "中のジョブ" else x.split("（")[0] for x in res[k]]
    res = OrderedDict([(NAMES_KEY, names)] + list(res.items()))
    res["関係する指摘の件数"] = {"合計": len(ids), **_issue_counts(ids)}
    res["関係する指摘の番号"] = _cap(ids, 25)
    return _with_note(res)


# ---------------------------------------------------------------- まとめ（LLM に渡す大きさにする）

def _jlen(x):
    return len(json.dumps(x, ensure_ascii=False))


def _longest_list(obj, path=()):
    """いちばん大きい（JSON にしたときの長さ）リストの場所を返す。"""
    best = (0, None)
    if isinstance(obj, list):
        if len(obj) > 1:
            best = (_jlen(obj), path)
        for i, v in enumerate(obj):
            b = _longest_list(v, path + (i,))
            if b[0] > best[0]:
                best = b
    elif isinstance(obj, dict):
        for k, v in obj.items():
            b = _longest_list(v, path + (k,))
            if b[0] > best[0]:
                best = b
    return best


def _cap_names(names, budget):
    """名前の一覧が budget 文字を超えるときだけ、いちばん長い並びから後ろを削り、層ごとに件数を残す。"""
    names = json.loads(json.dumps(names, ensure_ascii=False))
    guard = 0
    while _jlen(names) > budget and guard < 500:
        guard += 1
        size, path = _longest_list(names)
        if path is None:
            break
        parent = names
        for p in path[:-1]:
            parent = parent[p]
        lst = parent[path[-1]]
        extra = 0
        if lst and isinstance(lst[-1], str) and lst[-1].startswith("…ほか ") and "名前が多いので切った" in lst[-1]:
            extra = int(re.findall(r"\d+", lst[-1])[0])
            lst = lst[:-1]
        if len(lst) <= 1:
            break
        keep = max(1, len(lst) - max(1, len(lst) // 4))
        parent[path[-1]] = lst[:keep] + [f"…ほか {len(lst) - keep + extra} 件（名前が多いので切った）"]
    return names


def compact(result, limit=2500):
    """結果を JSON の文字数で limit 以内に切る。

    先頭の「名前の一覧（略さない）」は切らない（名前だけで上限を超えるほど多いときだけ、並びごとに件数を残して切る）。
    削るのは説明・加工の文・根拠の側から。リストは後ろから削り、削った件数を残す。
    """
    obj = json.loads(json.dumps(result, ensure_ascii=False))
    if isinstance(obj, dict) and NAMES_KEY in obj:
        names = obj.pop(NAMES_KEY)
        names = _cap_names(names, max(600, limit - 500))
        rest = compact(obj, max(150, limit - _jlen(names) - len(NAMES_KEY) - 8))
        out = OrderedDict([(NAMES_KEY, names)])
        out.update(rest)
        # それでも超えるときは、名前の一覧と見出し（道具・対象・まとめ・件数）以外の項目を後ろから落とす
        keep = {NAMES_KEY, "道具", "対象", "対象の種類", "まとめ", "件数", "注記"}
        for k in [k for k in reversed(list(out)) if k not in keep]:
            if _jlen(dict(out)) <= limit:
                break
            out.pop(k)
            out.setdefault("省略した項目", [])
            out["省略した項目"] = [k] + out["省略した項目"]
        return dict(out)

    def trim_strings(o, n):
        if isinstance(o, dict):
            return {k: trim_strings(v, n) for k, v in o.items()}
        if isinstance(o, list):
            return [trim_strings(v, n) for v in o]
        if isinstance(o, str) and len(o) > n:
            return o[: n - 1] + "…"
        return o

    # 空の項目は落とす
    def drop_empty(o):
        if isinstance(o, dict):
            return {k: drop_empty(v) for k, v in o.items() if v not in ("", [], {}, None)}
        if isinstance(o, list):
            return [drop_empty(v) for v in o]
        return o

    obj = drop_empty(obj)
    # 文字列は 180 文字までにとどめ、それでも大きければリストの件数を減らす（根拠が文字列の後ろで切れないように）
    for n in (400, 250, 180):
        if _jlen(obj) <= limit:
            return obj
        obj = trim_strings(obj, n)
    guard = 0
    while _jlen(obj) > limit and guard < 400:
        guard += 1
        size, path = _longest_list(obj)
        if path is None:
            break
        parent = obj
        for p in path[:-1]:
            parent = parent[p]
        lst = parent[path[-1]]
        # 末尾の「ほか N 件」を数え直す
        extra = 0
        if lst and isinstance(lst[-1], str) and re.match(r"^…ほか \d+ 件", lst[-1]):
            extra = int(re.findall(r"\d+", lst[-1])[0])
            lst = lst[:-1]
        keep = max(1, len(lst) * 2 // 3) if len(lst) > 2 else 1
        if keep >= len(lst):
            keep = len(lst) - 1
        dropped = len(lst) - keep + extra
        parent[path[-1]] = lst[:keep] + [f"…ほか {dropped} 件（省略）"]
        if keep <= 1 and _longest_list(obj)[1] == path:
            break
    for n in (120, 70):
        if _jlen(obj) > limit:
            obj = trim_strings(obj, n)
    return obj


TOOLS = OrderedDict([
    ("impact", impact),
    ("origin", origin),
    ("job_trouble", job_trouble),
    ("findings", findings),
    ("handover", handover),
])


def run_tool(name, target):
    if name not in TOOLS:
        raise ValueError(f"知らない道具: {name}")
    _LAST["issues"] = []
    return TOOLS[name](target)


if __name__ == "__main__":
    import sys
    tool, tgt = sys.argv[1], " ".join(sys.argv[2:])
    r = resolve(tgt) if tool == "resolve" else run_tool(tool, tgt)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    if tool != "resolve":
        c = compact(r)
        print("--- compact", _jlen(c))
        print(json.dumps(c, ensure_ascii=False, indent=1))


# ---------------------------------------------------------------- 名前の一覧を答えにそのまま付ける

def names_markdown(result):
    """結果の「名前の一覧（略さない）」を Markdown の箇条書きにする（LLM を通さず、そのまま答えに付ける）。"""
    names = (result or {}).get(NAMES_KEY)
    if not names:
        return ""
    lines = []

    def emit(v, depth):
        ind = "  " * depth
        if isinstance(v, dict):
            for k, x in v.items():
                if isinstance(x, (dict, list)):
                    n = sum(len(y) for y in x.values()) if isinstance(x, dict) and all(
                        isinstance(y, list) for y in x.values()) else len(x)
                    lines.append(f"{ind}- {k}（{n} 件）")
                    emit(x, depth + 1)
                else:
                    lines.append(f"{ind}- {k}: {x}")
        elif isinstance(v, list):
            for x in v:
                lines.append(f"{ind}- {x}")
        else:
            lines.append(f"{ind}- {v}")

    for k, v in names.items():
        if not v:
            continue
        if isinstance(v, dict):
            total = sum(len(y) for y in v.values() if isinstance(y, list))
            lines.append(f"- **{k}**（{total} 件）")
            for layer, xs in v.items():
                lines.append(f"  - {layer}: " + "、".join(xs) if isinstance(xs, list) else f"  - {layer}: {xs}")
        else:
            lines.append(f"- **{k}**（{len(v)} 件）")
            emit(v, 1)
    return "\n".join(lines)


def light_for_llm(result, head=5):
    """LLM に渡す軽い結果: 名前の一覧は並びごとに件数と先頭 head 件だけにする（一覧は別に表示するため）。"""
    obj = json.loads(json.dumps(result, ensure_ascii=False))
    names = obj.pop(NAMES_KEY, None)
    if not names:
        return obj

    def shrink(v):
        if isinstance(v, dict):
            return {k: shrink(x) for k, x in v.items()}
        if isinstance(v, list):
            return {"件数": len(v), "先頭": v[:head]} if len(v) > head else v
        return v
    out = OrderedDict([("名前の一覧（件数と先頭だけ。全部は別に表示する）", shrink(names))])
    out.update(obj)
    return dict(out)



# ---------------------------------------------------------------- PR の判断

def _root_rank():
    """一番上のジョブネットの実行の順（ajsentry などの順序から。分からないものは名前の順で後ろ）。"""
    roots = [r["unit"] for r in q("SELECT unit FROM units WHERE parent='' OR parent IS NULL ORDER BY unit")]
    rootof = lambda u: "/" + u.strip("/").split("/")[0] if u else ""
    edges = {(rootof(r["pred"]), rootof(r["succ"])) for r in q("SELECT pred, succ FROM unit_order WHERE jobnet=''")}
    edges = {(a, b) for a, b in edges if a != b and a in roots and b in roots}
    indeg = {r: 0 for r in roots}
    for a, b in edges:
        indeg[b] += 1
    order, ready = [], sorted(r for r in roots if indeg[r] == 0)
    while ready:
        n = ready.pop(0)
        order.append(n)
        for a, b in sorted(edges):
            if a == n:
                indeg[b] -= 1
                if indeg[b] == 0:
                    ready.append(b)
        ready.sort()
    order += [r for r in roots if r not in order]
    return {r: i for i, r in enumerate(order)}


def pr_review(targets):
    """PR で変える対象（2〜4 個まで。; 区切りの文字列でもよい）から、影響・流し直すジョブ・既知の指摘・
    印のある所・確かめることを機械で組み立てる。通してよいかの判断はしない（決めるのは人）。"""
    if isinstance(targets, str):
        targets = [t for t in re.split(r"[;；、,，\n]", targets)]
    targets = _uniq(t.strip() for t in (targets or []) if t and t.strip())
    if not targets:
        return {"道具": "pr_review", "見つからない": True, "対象": "", "候補": [], "理由": "変える対象が書かれていない"}
    resolved, notfound, notfound_cols = [], [], []
    name_rows = []
    for t in targets:
        ref, kind, err = _pick(t, {"dataset", "column", "program"})
        if err:
            notfound.append(t)
            cands = err.get("候補") or []
            name_rows.append(f"{t} → " + ("1 つに決められない" if err.get("あいまい") else "見つからない")
                             + (f"（候補: {'、'.join(cands[:3])}）" if cands else ""))
        else:
            resolved.append((t, ref, kind))
            m = re.fullmatch(r"\s*([A-Za-z0-9_]+)\.([^\s.]+)\s*", t)  # 列名は日本語（論理名）でもよい
            if m and KIND_GROUP.get(kind) == "dataset" and ref.upper() == m.group(1).upper():
                # 表.列 の列が知識ベースに無い（新しく足す列など）: 表全体として扱う
                name_rows.append(f"{t} → {ref}（{kind}。列 {m.group(2)} は知識ベースに無いので表全体として調べた）")
                notfound_cols.append(t)
            else:
                name_rows.append(f"{t} → {ref}（{kind}）")
    reached = OrderedDict()
    marks, edge_issues = [], []
    for _t, ref, kind in resolved:
        r, _sk, iss, _st, mk = _impact_walk(ref, kind)
        marks += mk
        edge_issues += iss
        for ds, h in r.items():
            g = reached.setdefault(ds, {"届き方": h["届き方"], "書くプログラム": [], "印": ""})
            if h["届き方"] == "値":
                g["届き方"] = "値"
            g["書くプログラム"] = _uniq(g["書くプログラム"] + h["書くプログラム"])
            if h.get("印"):
                g["印"] = _mark_join(g["印"], "".join(h["印"]))
    marks = _uniq(marks)
    val = [d for d, h in reached.items() if h["届き方"] == "値"]
    cond = [d for d, h in reached.items() if h["届き方"] == "条件"]
    sends = []
    for d in reached:
        info = _ds_info(d)
        if info and info["send_id"]:
            heavy = "当局" in (info["send_dest"] or "")
            sends.append((d, info["send_id"], info["send_dest"], heavy))
    # 流し直すジョブ: 変えるプログラムを呼ぶジョブと、下流の表を書くジョブ
    changed_progs = [ref for _t, ref, kind in resolved if KIND_GROUP[kind] == "program"]
    writer_progs = _uniq(p for h in reached.values() for p in h["書くプログラム"])
    # 変える表・列そのものを書くプログラムも（表の形・値が変わるので）
    for _t, ref, kind in resolved:
        if KIND_GROUP[kind] in ("dataset", "column"):
            tbl = ref.split(".")[0] if KIND_GROUP[kind] == "column" else ref
            writer_progs += [r["program"] for r in q(
                "SELECT DISTINCT program FROM edges WHERE target_dataset=? AND superseded=0 AND program<>''", (tbl,))]
    rank = _root_rank()
    jobs = OrderedDict()
    for u, c, p in _jobs_of_programs(_uniq(changed_progs + writer_progs)):
        why = "変えるプログラムを呼ぶ" if p in changed_progs else "影響の先の表を書く"
        j = jobs.setdefault(u, {"説明": c, "プログラム": [], "理由": why})
        if p not in j["プログラム"]:
            j["プログラム"].append(p)
        if why.startswith("変える"):
            j["理由"] = why
    root = lambda u: "/" + u.strip("/").split("/")[0]
    job_order = sorted(jobs, key=lambda u: (rank.get(root(u), 99), u))
    job_rows = [f"{u}（{jobs[u]['説明']}）: {', '.join(jobs[u]['プログラム'])}［{jobs[u]['理由']}］" for u in job_order]
    # 変える対象に付いた既知の指摘
    own = []
    for _t, ref, kind in resolved:
        own += _issues_for([ref])
        own += [r["id"] for r in q("SELECT id FROM issues WHERE content LIKE ?", ("%" + ref + "%",))]
        own += [r["id"] for r in q("SELECT id FROM findings WHERE content LIKE ? OR target_name LIKE ? OR files LIKE ?",
                                   ("%" + ref + "%",) * 3)]
    own = sorted(_uniq(own), key=_issue_sort_key)
    own_rows = []
    for i in own:
        b = _issue_brief(i)
        own_rows.append(f"{i}（{b.get('種類', '')}{'・重さ ' + b['重さ'] if b.get('重さ') else ''}）: "
                        f"{_short(b.get('内容', ''), 70)}")
    # 確かめることの一覧（機械で組み立てる）
    checks = []
    for layer, xs in _by_layer(list(reached)).items():
        if layer == "ファイル":
            continue
        checks.append(f"下流の {layer} の表 {len(xs)} 個の値の現新比較（{'、'.join(xs[:4])}{' ほか' if len(xs) > 4 else ''}）")
    for d, sid, dest, heavy in sends:
        checks.append(f"送信ファイル {d}（{sid}）の中身の現新比較と、受け手 {dest} への連絡の要否"
                      + ("【当局向け】" if heavy else ""))
    if job_rows:
        checks.append(f"テスト環境でジョブ {len(job_rows)} 本を実行の順に流し直し、正常に終わるか")
    for i in own:
        checks.append(f"指摘 {i} の内容がこの変更で直るか・悪化しないか")
    for m in marks:
        checks.append(f"解析で確かでないつながり {m.split('【')[0]} が本当にあるかを人が確かめる")
    for t in notfound_cols:
        checks.append(f"「{t}」の列は知識ベースに無い。新しく足す列なら、読む側（下流のプログラム）に足す要否を確かめる")
    for t in notfound:
        checks.append(f"「{t}」は知識ベースで見つからない。名前の書き間違いか、新しく作るものかを確かめる")
    names = OrderedDict()
    names["変える対象（名寄せの結果）"] = name_rows
    names["値として届く先（全部の対象の合計。重複を除く。層ごと）"] = _by_layer(val)
    names["条件として効く先（全部の対象の合計。重複を除く。層ごと）"] = _by_layer(cond)
    names["中身が変わる・止まる送信ファイルと送り先"] = [
        f"{d} → {dest}（{sid}）" + ("【当局向け】" if heavy else "") for d, sid, dest, heavy in sends]
    names["テストで流し直すジョブ（実行の順。ジョブネットの順序と番号から）"] = job_rows
    names["変える対象に付いた既知の指摘（直すついでに確かめる所）"] = own_rows
    names["【推測】【不明】の印が付いたつながり（人が確かめる所）"] = marks
    names["確かめることの一覧"] = checks
    return _with_note({
        NAMES_KEY: names,
        "道具": "pr_review", "対象": "、".join(ref for _t, ref, _k in resolved) or "、".join(targets),
        "まとめ": {"変える対象": len(targets), "見つからない対象": len(notfound),
                "影響の及ぶ表・ファイル": len(reached), "うち値が流れる": len(val), "うち条件だけで関わる": len(cond),
                "列が知識ベースに無い対象": len(notfound_cols),
                "送信ファイル": len(sends), "うち当局向け": sum(1 for x in sends if x[3]),
                "流し直すジョブ": len(job_rows), "既知の指摘": len(own_rows),
                "影響の経路の指摘": len(_uniq(edge_issues)),
                "印の付いたつながり": len(marks), "確かめること": len(checks)},
        "影響の経路の指摘": _cap_issues(sorted(_uniq(edge_issues), key=_issue_sort_key), 20),
        "説明": "通してよいかの判断はしない（決めるのは人）。届き方「値」は値が流れる、「条件」は結合・絞り込みに使われる。",
    })


def _mark_join(a, b):
    return "".join(sorted(set(re.findall(r"【[^】]+】", a + b))))


TOOLS["pr_review"] = pr_review
