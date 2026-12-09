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
        if e not in ("issues", "sends"):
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


def issue_facts(tools, result):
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
    if first:
        out["先に見る指摘（不具合の可能性・重さ 高 の先頭 3 件）"] = first
    return out


def send_facts(tools, result):
    """送信ファイルの数と、当局向けの数・転送の ID を数える（名前の一覧の全部から）。"""
    names = (result or {}).get(tools.NAMES_KEY) or {}
    for k, v in names.items():
        if ("送信ファイル" in k or "送られなくなるファイル" in k) and isinstance(v, list):
            heavy = [x for x in v if "当局" in x]
            ids = re.findall(r"（(CDWHS\d+)）", "".join(heavy))
            return {"送信ファイルと送り先": {"送信ファイル": len(v), "うち当局向け": len(heavy),
                                    "当局向けの転送 ID": ids or "なし"}}
    return {}


EXTRAS = {"issues": issue_facts, "sends": send_facts}
DROP_WHEN_ISSUES = ("関係する指摘", "影響の経路の指摘", "関係する指摘の番号", "関係する指摘の件数")
FACTS_KEY = "スキルが足した事実（道具が数えたもの。数字はここを正とする）"


def enrich(tools, skill, result, light):
    """スキルの extra に書いた手順を流し、LLM に渡す軽い結果の先頭に足す。指摘の番号の並びは内訳に置き換える。"""
    facts = OrderedDict()
    for name in skill.extra:
        facts.update(EXTRAS[name](tools, result))
    if not facts:
        return light
    out = OrderedDict([(FACTS_KEY, dict(facts))])
    for k, v in light.items():
        if any("指摘の内訳" in f for f in facts) and k in DROP_WHEN_ISSUES:
            continue
        out[k] = v
    return dict(out)


# ---------------------------------------------------------------- 答えの点検（機械）。合わなければ 1 回だけ書き直させる

_IDENT = re.compile(r"[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]*[A-Za-z0-9]|SEC-\d+|OPS-\d+|CDWH[SR]\d+|(?<![A-Za-z0-9_])[DUB]\d{1,2}(?![A-Za-z0-9_])")
_COUNT = re.compile(r"(?<![A-Za-z0-9_.])(\d+)\s*(?:件|個|本|つ(?!い)|表|ジョブ|ファイル|箇所|種類)")
_VERDICT = re.compile(r"マージして(?:よい|良い|問題|構いません|大丈夫)|マージ可能|通してよい|通して良い|承認(?:できます|します|してよい)|マージすべきではありません")


def _allowed_numbers(obj, text):
    """答えに書いてよい件数: 渡した文の中の数字と、渡した並びの長さ（とその合計）。"""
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
    long = [x.strip()[:12] for x in answer.splitlines() if len(x.strip()) > 200]
    if long:
        probs.append("1 行が長すぎる（120 字まで。名前は 4 個まで、指摘の中身は 40 字まで）: " + "、".join(long[:4]))
    if len([x for x in answer.splitlines() if x.strip()]) > 14:
        probs.append("長すぎる（14 行まで）")
    return probs


def _json(obj):
    import json
    return json.dumps(obj, ensure_ascii=False, indent=0)
