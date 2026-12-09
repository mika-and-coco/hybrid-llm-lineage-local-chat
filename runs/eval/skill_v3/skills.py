"""スキル: 利用方法ごとの「答え方の手順書」。skills/<名前>/SKILL.md に置く（Claude Code のスキルと同じ形）。

  ---
  name: impact            … スキルの名前
  description: 影響調査。… … 振り分けのときに LLM が読む 1 行（本文は読ませない）
  tool: impact            … 使う検索の道具
  extra: issues, sends    … 検索の後に足す手順（issues＝指摘を種類ごとに数える、sends＝送信ファイルと当局向けを数える）
  labels: 結論|影響の広さ  … 答えに必ず出す見出し（機械の点検で確かめる）
  ---
  本文（答えの手順・答えの型・決まり・見本）… 選ばれたスキルの分だけ、答えを書くときの指示に足す

書くのはクラウドの AI、使うのはローカルの LLM。本文は 1 つずつしか渡さない（コンテキストを使い切らないため）。
"""
import os
import re
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SKILL_DIR = os.path.join(ROOT, "skills")


class Skill:
    def __init__(self, name, description, tool, body, path, labels=(), extra=()):
        self.name, self.description, self.tool, self.body, self.path = name, description, tool, body, path
        self.labels = list(labels)  # 答えに必ず出す見出し（機械の点検に使う）
        self.extra = list(extra)    # 検索の後に足す手順（EXTRAS の名前）


def parse(text, path=""):
    m = re.match(r"﻿?---\r?\n(.*?)\r?\n---\r?\n(.*)\Z", text, flags=re.S)
    if not m:
        raise ValueError(f"スキルの先頭に --- で囲んだ見出しが無い: {path}")
    head = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            head[k.strip()] = v.strip()
    for k in ("name", "description", "tool"):
        if not head.get(k):
            raise ValueError(f"スキルの見出しに {k} が無い: {path}")
    split = lambda v: [x.strip() for x in re.split(r"[|,]", v or "") if x.strip()]
    extra = split(head.get("extra"))
    for e in extra:
        if e not in ("issues", "sends", "marks", "path", "asked"):
            raise ValueError(f"知らない extra: {e}（{path}）")
    return Skill(head["name"], head["description"], head["tool"], m.group(2).strip(), path,
                 labels=split(head.get("labels")), extra=extra)


def load_all(skill_dir=None):
    """道具の名前 → Skill。フォルダ名の順に読む。"""
    d = skill_dir or SKILL_DIR
    out = OrderedDict()
    if not os.path.isdir(d):
        return out
    for name in sorted(os.listdir(d)):
        p = os.path.join(d, name, "SKILL.md")
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                s = parse(f.read(), p)
            if s.tool in out:
                raise ValueError(f"同じ道具のスキルが 2 つある: {s.tool}")
            out[s.tool] = s
    return out


# ---------------------------------------------------------------- スキルが足す事実（道具の 2 つ目の手順。LLM は使わない）

ISSUE_KINDS = [("D", "不具合の可能性（D）"), ("SEC", "情報セキュリティ（SEC）"), ("OPS", "運用の定義（OPS）"),
               ("U", "不明（U）"), ("B", "業務の意図（B）")]


def _prefix(iid):
    m = re.match(r"[A-Z]+", iid or "")
    return m.group(0) if m else "?"


def _brief(tools, iid, n=80):
    """指摘の中身を、切れ目のよい所で n 字までにする（「…」で終わる文を LLM に渡すと、そのまま写すため）。"""
    r = tools.q("SELECT content FROM issues WHERE id=?", (iid,)) or tools.q("SELECT content FROM findings WHERE id=?", (iid,))
    text = re.sub(r"\s+", " ", (r[0]["content"] if r else "").replace("`", "")).strip()
    if len(text) <= n:
        return text
    head = text[:n]
    cut = head.rfind("。")
    if cut < 30:
        cut = head.rfind("、")
    return (head[:cut] if cut >= 40 else head).rstrip("、。（") + "（続きは指摘の本文）"


def issue_facts(tools, result, question=""):
    """関係する指摘の番号（切る前の全部）を種類ごとに数え、先に見る 3 件の中身を引く。"""
    ids = tools.last_issue_ids()
    if not ids:  # 引き継ぎは番号の並びを結果に持っている
        ids = [i for i in (result or {}).get("関係する指摘の番号", []) if re.fullmatch(r"[A-Z]+-?\d+", i)]
    if not ids:
        return {}
    cnt = OrderedDict([("合計", len(ids))])
    for p, label in ISSUE_KINDS:
        n = sum(1 for i in ids if _prefix(i) == p)
        if n:
            cnt[label] = n
    first = []
    for i in ids:
        if _prefix(i) not in ("D", "SEC", "OPS"):
            continue
        b = tools._issue_brief(i)
        if _prefix(i) == "D" or b.get("重さ") == "高":
            first.append(f"{i}（{b.get('種類', '')}" + (f"・重さ {b['重さ']}" if b.get("重さ") else "") + f"）: {_brief(tools, i)}")
        if len(first) == 3:
            break
    if (result or {}).get("道具") == "pr_review":
        # PR の判断では、控えてあるのは通り道の表に付いた指摘。変える対象に付いた「既知の指摘」とは別に数える
        return {"影響の経路の指摘の内訳（通り道の表に付いたもの。既知の指摘とは別）": dict(cnt)}
    out = OrderedDict([("関係する指摘の内訳", dict(cnt))])
    if len(ids) <= 6:
        out["関係する指摘の番号（全部）"] = ids
    if first:
        out["先に見る指摘（不具合の可能性・重さ 高 の先頭 3 件）"] = first
        out["先に見る指摘のほかの件数"] = len(ids) - len(first)
    return out


def _names_list(tools, result, *words):
    """名前の一覧（切る前）から、見出しに words のどれかを含む並びを返す。"""
    names = (result or {}).get(tools.NAMES_KEY) or {}
    for k, v in names.items():
        if any(w in k for w in words):
            return v
    return None


def send_facts(tools, result, question=""):
    """送信ファイルの数と、当局向けの数・名前を数える（名前の一覧の全部から）。"""
    v = _names_list(tools, result, "送信ファイル", "送られなくなるファイル")
    if not isinstance(v, list):
        return {}
    heavy = [x for x in v if "当局" in x]
    return {"送信ファイルと送り先": {"送信ファイル": len(v), "うち当局向け": len(heavy),
                            "当局向けのファイルと送り先（全部）": [x.replace("【当局向け】", "") for x in heavy] or "なし",
                            "それ以外の送り先（先頭 2 件）": [x for x in v if "当局" not in x][:2] or "なし"}}


def mark_facts(tools, result, question=""):
    """【推測】【不明】【補い】の印が付いた行を、切る前の結果から拾う（切り詰めで見えなくなるため）。"""
    rows = []
    for k, v in (result or {}).items():
        if k != tools.NAMES_KEY and isinstance(v, list):
            rows += [x for x in v if isinstance(x, str) and re.search(r"【(推測|不明|補い)】", x)]
    if (result or {}).get("道具") != "impact":
        return {}
    heads = []
    for x in rows:
        m = re.match(r"段\d+・(値|条件): (\S+?)（.*?(【[^】]+】(?:【[^】]+】)*)", x)
        heads.append(f"{m.group(2)}{m.group(3)}（{m.group(1)}）" if m else tools._short(x, 60))
    return {"印の付いた届く先": {"件数": len(heads), "名前と印（先頭 4 件）": heads[:4]} if heads else "なし（印の付いた届く先は無い）"}


def path_facts(tools, result, question=""):
    """出どころの経路を、切る前のまま渡す（長い経路が途中で切れるため）。"""
    v = (result or {}).get("経路（入口から対象まで。値の流れ）")
    if not v:
        return {}
    if isinstance(v, list):
        return {"経路（切らずに全部。値の流れ）": v[:3]}
    return {"経路（切らずに全部。値の流れ）": v}


def asked_facts(tools, result, question=""):
    """質問が名前を尋ねているもの（帳票の表・ジョブ）を、名前の一覧の全部から拾う。件数だけの答えにしないため。"""
    out = OrderedDict()
    names = (result or {}).get(tools.NAMES_KEY) or {}
    if re.search(r"RPT_|帳票|報告|レポート", question):
        rpt = OrderedDict()
        for k, v in names.items():
            if isinstance(v, dict) and v.get("RPT"):
                kind = "値として届く" if "値として" in k else ("条件として効く" if "条件として" in k else None)
                if "止まったとき" in k:
                    kind = "作られなくなる"
                if kind:
                    rpt[kind] = v["RPT"]
        if rpt:
            out["聞かれた帳票の表（RPT。全部）"] = dict(rpt)
    if re.search(r"ジョブ|流し直", question):
        for k, v in names.items():
            if "流し直すジョブ" in k and isinstance(v, list) and v:
                short = [re.sub(r"^.*/", "", x.split(":")[0]) for x in v]
                out["聞かれた流し直すジョブ（実行の順）"] = {"本数": len(v), "先頭 6 本": short[:6]}
        v = (result or {}).get("止まったとき動かなくなるジョブネット")
        if isinstance(v, list) and v:
            out["聞かれた後続（止まったとき動かなくなるジョブネット）"] = {
                "ジョブネットの数": len([x for x in v if not x.startswith("…")]), "先頭 4 個": [x.split("（")[0] for x in v[:4]]}
    return out


EXTRAS = {"issues": issue_facts, "sends": send_facts, "marks": mark_facts, "path": path_facts, "asked": asked_facts}
DROP_WHEN_ISSUES = ("関係する指摘", "影響の経路の指摘", "関係する指摘の番号", "関係する指摘の件数")
FACTS_KEY = "スキルが足した事実（道具が数えたもの。数字と名前はここを正とする）"


def facts(tools, skill, result, question=""):
    """スキルの extra に書いた手順を順に流し、足す事実をまとめて返す。"""
    out = OrderedDict()
    for name in skill.extra:
        out.update(EXTRAS[name](tools, result, question))
    return dict(out)


def enrich(tools, skill, result, light, question="", limit=None):
    """足す事実を LLM に渡す軽い結果の先頭に置く。指摘の番号の並びは内訳に置き換える。
    limit を渡すと、事実は切らずに、残りの結果だけを limit に収まるようにまとめる。"""
    f = facts(tools, skill, result, question)
    rest = OrderedDict((k, v) for k, v in light.items()
                       if not (any("指摘の内訳" in x for x in f) and k in DROP_WHEN_ISSUES))
    if limit:
        rest = tools.compact(dict(rest), max(1500, limit - len(_json(f))))
    if not f:
        return dict(rest)
    out = OrderedDict([(FACTS_KEY, f)])
    out.update(rest)
    return dict(out)


# ---------------------------------------------------------------- 答えの点検（機械）。合わなければ 1 回だけ書き直させる

_IDENT = re.compile(r"[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]*[A-Za-z0-9]|SEC-\d+|OPS-\d+|CDWH[SR]\d+|(?<![A-Za-z0-9_])[DUB]\d{1,2}(?![A-Za-z0-9_])")
_COUNT = re.compile(r"(?<![A-Za-z0-9_.])(\d+)\s*(?:件|個|本|つ(?!い)|表|ジョブ|ファイル|箇所|種類)")
_VERDICT = re.compile(r"マージして(?:よい|良い|問題|構いません|大丈夫)|マージ可能|通してよい|通して良い|承認(?:できます|します|してよい)|マージすべきではありません")


def _allowed_numbers(obj, text):
    """答えに書いてよい件数: 渡した文の中の数字と、渡した並びの長さ（とその合計）。"""
    text = re.sub(r":\d+(?:-\d+)?", "", text)  # 根拠の行番号（file.sql:30-45）は件数ではない
    nums = set(re.findall(r"(?<![A-Za-z0-9_])\d+(?![A-Za-z0-9_])", text))

    def walk(v):
        if isinstance(v, list):
            nums.add(str(len(v)))
            for x in v:
                walk(x)
        elif isinstance(v, dict):
            tot = 0
            for x in v.values():
                walk(x)
                if isinstance(x, list):
                    tot += len(x)
                elif isinstance(x, dict) and isinstance(x.get("件数"), int):
                    tot += x["件数"]
            if tot:
                nums.add(str(tot))
    walk(obj)
    return nums


def check_answer(answer, question, light, skill):
    """答えの文章を機械で点検し、合わない点の並びを返す（空なら合格）。"""
    src = question + "\n" + _json(light)
    probs = []
    for lab in skill.labels:
        if not re.search(r"(?m)^\s*(?:[-・*]\s*|\d+[.．]\s*)?(?:\*\*)?" + re.escape(lab), answer):
            probs.append(f"見出し「{lab}」の行が無い")
    bad = [t for t in dict.fromkeys(_IDENT.findall(answer)) if t not in src]
    if bad:
        probs.append("検索結果に無い名前・番号: " + "、".join(bad[:6]))
    allowed = _allowed_numbers(light, src)
    badn = [n for n in dict.fromkeys(_COUNT.findall(answer)) if n not in allowed]
    if badn:
        probs.append("検索結果に無い件数: " + "、".join(badn[:6]) + "（件数は「まとめ」「スキルが足した事実」の数字をそのまま使う）")
    if skill.tool == "pr_review" and _VERDICT.search(answer):
        probs.append("通してよい・だめの結論を書いている（決めるのは人）")
    if "〈" in answer or "〉" in answer:
        probs.append("型の〈〉をそのまま書いている（〈〉は書かず、中身だけを書く）")
    if "…" in answer:
        probs.append("「…」で切れた文を写している（切れた所まで写さず、分かる範囲を一言で書く）")
    long = [x.strip()[:12] for x in answer.splitlines()
            if len(x.strip()) > (400 if x.strip().startswith(("経路", "結論")) else 300)]
    if long:
        probs.append("1 行が長すぎる（名前は 6 個まで、指摘の中身は 1 件 40 字まで）: " + "、".join(long[:4]))
    if len([x for x in answer.splitlines() if x.strip()]) > 14:
        probs.append("長すぎる（14 行まで）")
    return probs


def _json(obj):
    import json
    return json.dumps(obj, ensure_ascii=False, indent=0)
