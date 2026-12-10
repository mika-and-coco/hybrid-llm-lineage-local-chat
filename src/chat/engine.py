"""問い合わせの流れ: ①質問 → 道具と対象（LLM）②道具を流す ③検索結果 → 答え（LLM）。

LLM には「質問を検索条件に直す」「検索結果を文章にまとめる」だけを任せ、つながりをたどるのは tools が行う。
LLM は差し替えられる（chat(messages, schema=None, purpose="") -> (文字列, 計測の dict) を持つものなら何でもよい）。
1 問ごとに runs/chat/asks.jsonl に 1 行書く。
"""
import datetime
import json
import os
import re
import time

from . import skills as skillmod
from . import tools

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ASK_LOG = os.path.join(ROOT, "runs", "chat", "asks.jsonl")

TOOL_GROUPS = {
    "impact": {"dataset", "column", "program"},
    "origin": {"dataset", "column"},
    "job_trouble": {"unit", "program"},
    "handover": {"program", "dataset", "unit", "column"},
}

ROUTE_SCHEMA = {
    "type": "object",
    "properties": {
        "tool": {"type": "string", "enum": list(tools.TOOLS)},
        "target": {"type": "string"},
        "keywords": {"type": "array", "items": {"type": "string"}, "maxItems": 4},
        "targets": {"type": "array", "items": {"type": "string"}, "maxItems": 6},
    },
    "required": ["tool", "target", "keywords", "targets"],
}

# 例の名前は、確かめに使う質問と重ならないものにしてある
ROUTE_PROMPT = """あなたは銀行の情報系 DWH の問い合わせ窓口の振り分け係です。
質問を読み、使う道具を 1 つ選び、調べる対象の名前を 1 つ取り出して JSON で返します。答えそのものは書きません。

道具:
- impact: 影響調査。表・列・プログラムを変えたら、下流のどの表・ファイル・ジョブ・送信先に響くか。
- origin: 出どころ。帳票・ファイル・列の値が、どの受信ファイル・表・列から、どんな加工で来たか。
- job_trouble: 障害対応。ジョブ・ジョブネットが止まった・異常終了した・流し直したいとき。
- findings: 不備の照会。指摘・不具合・情報セキュリティ・運用の不備を探す。
- handover: 引き継ぎ。プログラム・表・ジョブネットの役割・入出力・呼び出し元をまとめる。
- pr_review: PR の判断。PR（プルリクエスト）のレビュー・マージの前に、変えるもの（いくつか）の影響と確かめることをまとめる。

target の決まり:
- 質問に出てくる名前をそのまま写す（物理名 例 DWH_CUSTOMER、表.列 例 DWH_CUSTOMER.CUST_NAME、論理名 例 顧客、ジョブ名 例 D05_010 や JN_D07_DWH_ACC、ファイル名）。
- 名前を作り変えたり、翻訳したり、推測で補ったりしない。
- findings で名前が無いときは、探す語（例: 権限、パスワード、不具合）を入れる。

keywords の決まり:
- findings のときだけ、探す語を 2〜4 個入れる。質問の言葉と、その言い換え・別の書き方（漢字とカタカナ、日本語と英語の設定名など）。短い名詞にする。
- findings 以外のときは空の配列 [] にする。

targets の決まり:
- pr_review のときだけ、PR で変える名前（プログラム・表・表.列）を質問に出てくる順に全部、表記のまま入れる。target には先頭の 1 つを入れる。
- 「A と B の C を変える」のように列が後ろに付くときは、B.C のように表.列にする。
- pr_review 以外のときは空の配列 [] にする。

例:
質問: DWH_DEPOSIT_BALANCE の BALANCE 列の型を変えたい。どこまで影響する？
{"tool": "impact", "target": "DWH_DEPOSIT_BALANCE.BALANCE", "keywords": [], "targets": []}
質問: 業種別貸出金ファイルの金額はどこから来ていますか
{"tool": "origin", "target": "業種別貸出金ファイル", "keywords": [], "targets": []}
質問: 夜間に JN_D07_DWH_ACC が異常終了しました。影響と流し直しの注意は？
{"tool": "job_trouble", "target": "JN_D07_DWH_ACC", "keywords": [], "targets": []}
質問: 権限まわりの指摘を教えて
{"tool": "findings", "target": "権限", "keywords": ["権限", "GRANT", "ロール"], "targets": []}
質問: ログに個人情報が書き出されていないか心配です
{"tool": "findings", "target": "ログ", "keywords": ["ログ", "個人情報", "氏名", "出力"], "targets": []}
質問: PKG_DELINQ_CALC を引き継ぐことになった。何をしているの？
{"tool": "handover", "target": "PKG_DELINQ_CALC", "keywords": [], "targets": []}
質問: PRC_MRT_COLLECTION_LIST と MRT_COLLECTION_LIST の DUE_AMT を直すプルリクエストです。レビューで何を見ればいいですか
{"tool": "pr_review", "target": "PRC_MRT_COLLECTION_LIST", "keywords": [], "targets": ["PRC_MRT_COLLECTION_LIST", "MRT_COLLECTION_LIST.DUE_AMT"]}
"""

LIST_HEADING = "### 名前の一覧（検索結果からそのまま表示。LLM は通していません）"

ANSWER_PROMPT = """あなたは銀行の情報系 DWH の問い合わせに答える係です。
渡す「検索結果」は、解析済みの設計書・リネージ・指摘を道具で検索したものです。次の決まりを必ず守ってください。

1. 検索結果に書いてあることだけで答える。検索結果に無いことは書かない。分からないことは「検索結果からは分かりません」と書く。
2. 何が分かったかを 3〜6 行で要約する。件数は検索結果の「まとめ」「件数」の数字をそのまま使う。
3. 名前の一覧（表・ファイル・送り先・指摘の対象）は、答えの下に別に表示されるので書き写さない。要約に要る名前だけ、検索結果の表記のまま挙げる。
4. 注意すべき指摘（D＝不具合の可能性・SEC・OPS）があれば番号を挙げて一言で触れる。
5. 【推測】【不明】【補い】の印が付いている所があれば、そのことに触れる（【補い】は制御ファイル・説明の定義で機械で補ったつながり）。
6. 日本語のです・ます調。箇条書きにしてもよいが 6 行まで。
7. 道具が pr_review のときは、通してよい・だめの結論は出さない（決めるのは人）。影響の広さ（表・ファイル・ジョブの数）、当局向けなど重い送り先の有無、関係する指摘、印のある所（人が確かめる所）、見つからない対象を 3〜6 行で書く。
"""

# スキルを使うときの共通の決まり（短くする。答え方の中身は、選ばれたスキルの本文に書いてある）
SKILL_COMMON = """あなたは銀行の情報系 DWH の問い合わせに答える係です。
渡す「検索結果」は、解析済みの設計書・リネージ・指摘を道具で検索したものです。下の「スキル」の手順と答えの型のとおりに答えてください。

共通の決まり:
- 検索結果に書いてあることだけで答える。無いことは書かない。型の行に当てはまるものが検索結果に無いときは「検索結果にはありません」と書く。
- 件数は自分で数えない。検索結果の「スキルが足した事実」「まとめ」「件数」の数字をそのまま写す。
- 名前・番号は検索結果の表記のまま写す。名前の一覧は答えの下に別に表示されるので、全部は書き写さない。
- 日本語のです・ます調。型の見出しをそのまま行の頭に書き、1 行は 1〜2 文・120 字までにする。前置きと締めの文は書かない。
- 型の〈〉は「ここに入れる」の印。答えには〈〉を書かず、中身だけを書く。
- 名前を挙げるのは 1 行に 6 個まで。それより多いときは先頭の 6 個と「ほか」。「ほか N 件」の N は検索結果に書いてある数字だけを使い、自分で引き算しない（数字が無ければ「ほか」だけ）。「（全部）」と書いてある並びは全部写し、「ほか」を付けない。
- 質問が「どの表」「どのジョブ」「どのファイル」と名前を尋ねているときは、結論にその名前を挙げる。件数だけで答えない。「スキルが足した事実」に「聞かれた…」があれば、その名前を写す。
- 「検索結果にはありません」と書くのは、「スキルが足した事実」と検索結果の両方に無いときだけ。「ほか N 件（下の一覧にある）」で見えないものは、無いとは書かず「下の一覧を見てください」と書く。
- 指摘の中身は 1 件 40 字までの一言に縮める。書いてある範囲だけを書き、「（この先は…にある）」の先を自分で補わない。その印は答えに写さない。
- どの行も、文を言い切って終える（「…」や、途中で終わる文を書かない）。設計書の文を写すときは「。」で終わる所まで写す。
"""

RETRY_PROMPT = """上の答えを機械で点検したところ、次の点が検索結果と合いませんでした。
{problems}
検索結果をもう一度読み、合わない点を直して、答えの全部を型のとおりに書き直してください。"""

PR_PAT = r"(?<![A-Za-z0-9_])PR(?![A-Za-z0-9_])|ＰＲ|プルリク|プル・リク|pull request|レビュー|マージ"

# LLM の振り分けが使えないときの、語による簡単な振り分け
FALLBACK_RULES = [
    ("pr_review", PR_PAT),
    ("job_trouble", r"止ま|異常|障害|失敗|落ち|エラー|流し直|再実行|リラン|アベンド"),
    ("origin", r"どこから|出どころ|出所|由来|元は|元データ|作られ|算出|計算され|来て"),
    ("findings", r"指摘|不備|不具合|バグ|セキュリティ|脆弱|問題点|SEC-|OPS-"),
    ("impact", r"影響|変えたら|変更したら|変える|変更|修正したら|波及|下流"),
    ("handover", r"引き継|役割|概要|何をして|何をする|説明して|教えて"),
]


def fallback_route(question):
    for tool, pat in FALLBACK_RULES:
        if re.search(pat, question):
            return tool
    return "handover"


def _parse_route(text):
    """LLM の返りから {"tool", "target"} を取り出す。使えなければ None と理由。"""
    try:
        m = re.search(r"\{.*\}", text or "", flags=re.S)
        obj = json.loads(m.group(0) if m else text)
    except (ValueError, AttributeError, TypeError):
        return None, "JSON として読めない"
    if not isinstance(obj, dict):
        return None, "JSON がオブジェクトでない"
    tool = obj.get("tool")
    target = obj.get("target")
    if tool not in tools.TOOLS:
        return None, f"知らない道具: {tool!r}"
    if not isinstance(target, str):
        return None, "target が文字列でない"
    kws = obj.get("keywords") or []
    if not isinstance(kws, list):
        kws = []
    kws = [k.strip() for k in kws if isinstance(k, str) and k.strip()][:4]
    tg = obj.get("targets") or []
    if not isinstance(tg, list):
        tg = []
    tg = [k.strip() for k in tg if isinstance(k, str) and k.strip()][:6]
    return {"tool": tool, "target": target.strip(), "keywords": kws, "targets": tg}, ""


def _pr_targets(llm_targets, llm_target, question):
    """pr_review の対象: LLM の targets（無ければ target）に、質問から拾った名前を足す。; 区切りの文字列で返す。"""
    ts = list(llm_targets or []) or ([llm_target] if llm_target else [])
    ql = question.upper()
    ts = [t for t in ts if t]
    # 質問に名前の形で出てくる物理名（表・列・プログラム）で、LLM が落としたものを足す
    for f in tools.scan_names(question):
        if tools.KIND_GROUP.get(f["kind"]) in ("dataset", "column", "program") and f["ref"].upper() in ql:
            if not any(f["ref"].upper() == t.upper() or t.upper().startswith(f["ref"].upper() + ".")
                       or f["ref"].upper().startswith(t.upper() + ".") for t in ts):
                ts.append(f["ref"])
    # 「表 の 列」と書かれているのに表だけが入ったときは、表.列 にする（その列が知識ベースにあるときだけ）
    out = []
    for t in ts:
        m = re.search(re.escape(t) + r"\s*の\s*([A-Za-z][A-Za-z0-9_]*)", question)
        if m and "." not in t:
            c = tools.resolve(f"{t}.{m.group(1)}")["candidates"]
            if c and c[0]["score"] >= 90 and tools.KIND_GROUP.get(c[0]["kind"]) == "column":
                t = c[0]["ref"]
        out.append(t)
    return ";".join(tools._uniq(out))


def _resolve_target(tool, llm_target, question):
    """対象を実在の名前に引き当てる。返り値 (道具に渡す文字列, 引き当ての記録, 聞き返し or None)。"""
    if tool == "findings":
        t = llm_target or question
        return t, {"how": "findings は語のまま渡す", "target": t}, None
    groups = TOOL_GROUPS[tool]
    tries = []
    found = [f for f in tools.scan_names(question) if tools.KIND_GROUP.get(f["kind"]) in groups]
    if llm_target:
        # LLM の target が名前そのもの（完全一致・前方一致）なら使う。崩れた言い回し（例「督促リストのプログラム的なもの」）
        # の中の名前を拾うより、質問文に出てくる名前を先にする
        cands = [c for c in tools.resolve(llm_target)["candidates"] if tools.KIND_GROUP.get(c["kind"]) in groups]
        strong = bool(cands) and cands[0]["score"] >= 70
        if strong or not found:
            ref, kind, err = tools._pick(llm_target, groups)
            tries.append({"from": "LLM の target", "text": llm_target, "ref": ref, "err": err})
            if ref:
                return ref, {"how": "LLM の target を引き当てた", "ref": ref, "kind": kind, "tries": tries}, None
        else:
            tries.append({"from": "LLM の target", "text": llm_target, "skipped": "名前として弱いので質問文を先に見る"})
    # 質問文から名前を拾う（LLM が名前を崩したとき・空のとき）
    refs = []
    for f in found:
        if f["ref"] not in refs:
            refs.append(f["ref"])
    tries.append({"from": "質問文から拾う", "found": refs[:8]})
    if refs:
        # 表と列の両方が拾えたら列を優先する（表.列 の方が具体的）
        cols = [f for f in found if tools.KIND_GROUP.get(f["kind"]) == "column"]
        pick = cols[0] if cols else found[0]
        return pick["ref"], {"how": "質問文から拾った", "ref": pick["ref"], "kind": pick["kind"],
                             "tries": tries}, None
    cands = []
    for t in tries:
        if t.get("err"):
            cands += t["err"].get("候補", [])
    return None, {"how": "見つからない", "tries": tries}, cands[:8]


def _switch_tool(tool, llm_target, question):
    """対象がほかの種類（ジョブなど）で強く引き当たるとき、その種類を受け付ける道具を返す。"""
    names = []
    if llm_target:
        names += [c for c in tools.resolve(llm_target)["candidates"] if c["score"] >= 90]
    names += [dict(f, score=100) for f in tools.scan_names(question)]
    for c in names:
        g = tools.KIND_GROUP.get(c["kind"])
        if g == "unit":
            return "job_trouble" if tool in ("impact", "origin") else "handover"
        if g == "program" and tool == "origin":
            return "handover"
    return None


class Engine:
    def __init__(self, llm=None, log_path=None, limit=2500, num_predict=400, skills=None):
        # skills: 道具の名前 → Skill（skills.load_all() の返り）。渡すと、答えを書くときに選ばれた道具のスキルを使う
        self.skills = skills or {}
        self.skill_limit = 3000  # スキルありのとき LLM に渡す検索結果の上限（足した事実を含む）
        if llm is None:
            from .llm import OllamaLLM
            llm = OllamaLLM()
        self.llm = llm
        self.log_path = log_path or ASK_LOG
        self.limit = limit
        self.num_predict = num_predict  # 答えの長さの上限（トークン）。生成は毎秒 8〜14 トークンなので時間の上限にもなる

    def ask(self, question):
        t_all = time.time()
        rec = {"time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
               "question": question, "timings": {}, "llm": {}}
        # ① 振り分け
        t0 = time.time()
        route, reason, raw = None, "", ""
        try:
            raw, st = self.llm.chat([{"role": "system", "content": ROUTE_PROMPT},
                                     {"role": "user", "content": f"質問: {question}"}],
                                    schema=ROUTE_SCHEMA, purpose="route")
            rec["llm"]["route"] = st
            route, reason = _parse_route(raw)
        except Exception as e:  # LLM が落ちても語の振り分けで続ける
            reason = f"LLM の呼び出しに失敗: {type(e).__name__}: {e}"
        rec["route_raw"] = raw
        if route is None:
            route = {"tool": fallback_route(question), "target": "", "keywords": [], "targets": []}
            rec["route_fallback"] = reason
        rec["timings"]["route_s"] = round(time.time() - t0, 3)
        tool = route["tool"]
        if tool != "pr_review" and re.search(PR_PAT, question, flags=re.I):
            rec["tool_switched"] = f"{tool} → pr_review（質問に PR・レビュー・マージの語がある）"
            tool = "pr_review"
        rec["tool"] = tool
        rec["llm_target"] = route["target"]
        # 対象の引き当て
        if tool == "pr_review":
            rec["targets"] = route.get("targets") or []
            target = _pr_targets(route.get("targets"), route["target"], question)
            how, clarify = {"how": "pr_review は対象を ; でつないで渡す", "target": target}, None
            if not target:
                target = None
        else:
            target, how, clarify = _resolve_target(tool, route["target"], question)
        if target is None and tool not in ("findings", "pr_review"):
            # 道具と対象の種類が合わないとき（例: impact にジョブネット名）は、対象の種類に合う道具に替える
            alt = _switch_tool(tool, route["target"], question)
            if alt:
                rec["tool_switched"] = f"{tool} → {alt}（対象の種類に合わせた）"
                tool = alt
                rec["tool"] = tool
                target, how, clarify = _resolve_target(tool, route["target"], question)
        rec["resolve"] = how
        if target is None:
            rec["target"] = None
            rec["answer"] = ("調べる対象の名前を知識ベースで見つけられませんでした。"
                             + (f"次のどれかで聞き直してください: {'、'.join(clarify)}" if clarify
                                else "表・列・ジョブ・プログラムの名前を入れて聞き直してください。"))
            rec["clarify"] = clarify
            rec["result"] = None
            rec["timings"]["total_s"] = round(time.time() - t_all, 3)
            self._log(rec)
            return rec
        rec["target"] = target
        # ② 道具
        t0 = time.time()
        if tool == "findings":
            kws = route.get("keywords") or []
            rec["keywords"] = kws
            result = tools.findings(target, keywords=kws)
            if result.get("件数", 0) == 0 and target != question:
                result = tools.findings(question, keywords=kws)  # 語で 0 件なら質問文のままもう一度
                rec["target"] = question
        else:
            result = tools.run_tool(tool, target)
        compacted = tools.compact(result, self.limit)
        rec["timings"]["tool_s"] = round(time.time() - t0, 3)
        rec["result"] = compacted
        rec["result_chars"] = len(json.dumps(compacted, ensure_ascii=False))
        if result.get("見つからない"):
            rec["answer"] = ("対象を 1 つに決められませんでした。"
                             + (f"次のどれですか: {'、'.join(result.get('候補', []))}" if result.get("候補") else ""))
            rec["timings"]["total_s"] = round(time.time() - t_all, 3)
            self._log(rec)
            return rec
        # ③ 答え: gemma4 は短い要約だけを書く。名前の一覧は LLM を通さず、道具の結果をそのまま付ける
        t0 = time.time()
        skill = self.skills.get(tool)
        light = tools.light_for_llm(result)
        if skill:
            # スキルの 2 つ目の手順（指摘の内訳・当局向け・印・経路・聞かれた名前）を道具で足す。
            # 足した事実は切らず、残りの結果だけをまとめる（合わせて skill_limit 文字まで）
            light = skillmod.enrich(tools, skill, result, light, question=question, limit=self.skill_limit)
            rec["skill"] = skill.name
        else:
            light = tools.compact(light, self.limit)
        rec["llm_input_chars"] = len(json.dumps(light, ensure_ascii=False))
        user = (f"質問: {question}\n\n使った道具: {tool}（対象 {target}）\n\n検索結果:\n"
                + json.dumps(light, ensure_ascii=False, indent=0))
        system = (SKILL_COMMON + "\n# スキル: " + skill.name + "\n\n" + skill.body) if skill else ANSWER_PROMPT
        rec["answer_system"], rec["answer_user"] = system, user  # 同じ指示文をほかのモデルに渡して比べるため
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        try:
            # スキルの答えは見出し 4〜6 行ぶんあるので、長さの上限を広げる（途中で切れないように）
            n_pred = max(self.num_predict, 600) if skill else self.num_predict
            # 日本語 1 文字あたりのトークンが多いモデル用（既定は 1 倍。環境変数 ANSWER_PREDICT_SCALE）
            n_pred = int(n_pred * float(os.environ.get("ANSWER_PREDICT_SCALE", "1")))
            ans, st = self.llm.chat(msgs, purpose="answer", num_predict=n_pred)
            rec["llm"]["answer"] = st
            rec["answer_llm"] = ans.strip()
            if skill:
                # 機械の点検。合わなければ 1 回だけ書き直させ、それでも合わなければ印を付けて出す
                probs = skillmod.check_answer(rec["answer_llm"], question, light, skill)
                rec["check"] = [probs]
                if probs:
                    rec["answer_first"] = rec["answer_llm"]
                    msgs += [{"role": "assistant", "content": rec["answer_llm"]},
                             {"role": "user", "content": RETRY_PROMPT.format(problems="\n".join("- " + x for x in probs))}]
                    ans2, st2 = self.llm.chat(msgs, purpose="answer_retry", num_predict=n_pred)
                    rec["llm"]["answer_retry"] = st2
                    probs2 = skillmod.check_answer(ans2.strip(), question, light, skill)
                    rec["check"].append(probs2)
                    if len(probs2) <= len(probs):  # 書き直しで悪くなったら、初めの答えを残す
                        rec["answer_llm"], probs = ans2.strip(), probs2
                rec["check_ok"] = not probs
                rec["check_left"] = probs  # 残った合わない点（画面に出す）
        except Exception as e:
            rec["answer_llm"] = f"（要約の文章を作れませんでした: {type(e).__name__}。下の一覧と検索結果を見てください）"
            rec["answer_error"] = str(e)
        # 名前の一覧は、2,500 文字にまとめる前の結果から作る（一覧は切らない）
        rec["answer_list"] = tools.names_markdown(result)
        rec["answer"] = rec["answer_llm"] + (
            f"\n\n{LIST_HEADING}\n{rec['answer_list']}" if rec["answer_list"] else "")
        rec["timings"]["answer_s"] = round(time.time() - t0, 3)
        rec["timings"]["total_s"] = round(time.time() - t_all, 3)
        self._log(rec)
        return rec

    def _log(self, rec):
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


_default = None


def ask(question):
    """既定の Engine（Ollama）で 1 問聞く。"""
    global _default
    if _default is None:
        _default = Engine()
    return _default.ask(question)
