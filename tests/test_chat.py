"""知識ベース・検索の道具・LLM の守り・engine のテスト（本物の LLM は使わない）。

    python -X utf8 -m unittest discover -s tests -t .
"""
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.kb import build_kb  # noqa: E402

_TMP = tempfile.mkdtemp(prefix="kbtest_")
_KB = os.path.join(_TMP, "kb.sqlite")


def setUpModule():
    build_kb.build(_KB)
    os.environ["KB_PATH"] = _KB


def tearDownModule():
    from src.chat import tools
    for c in tools._conn.values():
        c.close()
    tools._conn.clear()
    shutil.rmtree(_TMP, ignore_errors=True)


class TestBuild(unittest.TestCase):
    def test_counts_and_repeatable(self):
        db = sqlite3.connect(_KB)
        n_edges = db.execute("SELECT COUNT(*) FROM edges WHERE origin='lineage'").fetchone()[0]
        self.assertEqual(n_edges, 1326)  # edges.csv の行数
        self.assertEqual(db.execute("SELECT COUNT(*) FROM datasets").fetchone()[0], 110)
        self.assertGreater(db.execute("SELECT COUNT(*) FROM edges WHERE origin LIKE 'ctl_columns%'").fetchone()[0], 100)
        db.close()
        # もう一度作ると同じ件数（同じ中身）になる
        other = os.path.join(_TMP, "kb2.sqlite")
        c1 = build_kb.build(other)
        c2 = build_kb.build(other)
        self.assertEqual(c1, c2)

    def test_no_forbidden_sources(self):
        # 正解（answer_key/・src/gen/）と sample/ を読んでいないこと（コードに道が無いこと）
        with open(os.path.join(ROOT, "src", "kb", "build_kb.py"), encoding="utf-8") as f:
            src = f.read()
        for bad in ("answer_key", "src/gen", "\"gen\"", "sample"):
            self.assertNotIn(bad, src.split('"""', 2)[2])


class TestTools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from src.chat import tools
        cls.t = tools

    def test_resolve(self):
        r = self.t.resolve("DWH_LOAN_CONTRACT")
        self.assertEqual(r["candidates"][0]["ref"], "DWH_LOAN_CONTRACT")
        r = self.t.resolve("貸出契約")  # 論理名
        self.assertEqual(r["candidates"][0]["ref"], "DWH_LOAN_CONTRACT")
        r = self.t.resolve("DWH_LOAN_CONTRACT.CONTRACT_AMT")
        self.assertEqual(r["candidates"][0]["kind"], "列")
        r = self.t.resolve("D06_010")  # ジョブの短い名前
        self.assertEqual(r["candidates"][0]["ref"], "/CDWH_DAILY/JN_D06_DWH_LOAN/D06_010")
        r = self.t.resolve("ln_balance_YYYYMMDD.dat")  # 制御ファイルにある受信ファイル名
        self.assertEqual(r["candidates"][0]["ref"], "ln_balance.dat")
        self.assertEqual(self.t.resolve("ZZZ_NO_SUCH_THING")["candidates"], [])

    def _json_ok(self, res):
        s = json.dumps(res, ensure_ascii=False)
        c = self.t.compact(res)
        self.assertLessEqual(len(json.dumps(c, ensure_ascii=False)), 2500)
        return s

    def test_impact(self):
        r = self.t.impact("DWH_LOAN_CONTRACT.CONTRACT_AMT")
        s = self._json_ok(r)
        self.assertGreater(r["まとめ"]["届く表・ファイル"], 0)
        self.assertIn("RPT_MGMT_MONTHLY", s)
        self.assertIn("CDWHS08", s)  # 送信ファイルと送り先まで届く
        self.assertIn("plsql/", s)  # 根拠

    def test_origin_reaches_received_file(self):
        r = self.t.origin("risk_loan_<対象月>.csv.DOUBTFUL_AMT")
        self._json_ok(r)
        files = [x["ファイル"] for x in r["受信ファイル（入口）"]]
        self.assertTrue(any(f.startswith("ln_balance.dat") for f in files), files)
        self.assertGreater(r["まとめ"]["制御ファイルで補ったつながり"], 0)
        self.assertTrue(r["経路（入口から対象まで。値の流れ）"].startswith("ln_balance.dat"))

    def test_origin_ctl_supplement(self):
        # 解析では【不明】の 受信ファイル → STG_ が、制御ファイルの定義で補われている
        r = self.t.origin("STG_LN_CONTRACT.CONTRACT_AMT")
        s = json.dumps(r, ensure_ascii=False)
        self.assertIn("ln_contract.dat", s)
        self.assertIn("【補い】", s)
        self.assertIn("ctl_columns.csv", s)

    def test_job_trouble(self):
        r = self.t.job_trouble("D06_010")
        s = self._json_ok(r)
        self.assertIn("PKG_DWH_LOAN_CONTRACT", s)
        self.assertIn("DWH_LOAN_CONTRACT", s)
        self.assertGreater(len(r[self.t.NAMES_KEY]["止まったとき送られなくなるファイルと送り先"]), 0)
        self.assertGreater(r["止まったとき動かなくなるジョブの数"], 0)
        # 待ち合わせ（eun）: 日次の終了を月次の開始が待つ
        r = self.t.job_trouble("JN_D11_END")
        s = json.dumps(r, ensure_ascii=False)
        self.assertIn("JN_M01_MONTH_START", s)
        self.assertIn("待ち合わせ", s)

    def test_findings(self):
        r = self.t.findings("パスワード")
        ids = json.dumps(r["指摘の内容"], ensure_ascii=False)
        self.assertIn("SEC-01", ids)
        self.assertIn("D4", ids)
        r = self.t.findings("PKG_DWH_LOAN_CONTRACT")
        self.assertIn("D6", json.dumps(r, ensure_ascii=False))
        r = self.t.findings("D6")
        self.assertEqual(r["件数"], 1)
        self._json_ok(self.t.findings("不具合"))

    def test_handover(self):
        r = self.t.handover("PRC_MRT_COLLECTION_LIST")
        s = self._json_ok(r)
        self.assertIn("MRT_COLLECTION_LIST", s)
        self.assertIn("D09_030", s)
        self.assertIn("20-basic-design.md", s)
        for tgt in ("DWH_LOAN_CONTRACT", "JN_D06_DWH_LOAN", "督促対象"):
            self.assertNotIn("見つからない", self.t.handover(tgt), tgt)

    def test_unknown_names_do_not_crash(self):
        for f in (self.t.impact, self.t.origin, self.t.job_trouble, self.t.handover):
            r = f("ZZZ_NO_SUCH_TABLE")
            self.assertTrue(r.get("見つからない"), f.__name__)
            json.dumps(r, ensure_ascii=False)
        r = self.t.findings("存在しない語ほげほげ")
        self.assertEqual(r["件数"], 0)

    def test_compact(self):
        big = {"a": [f"項目 {i} " + "x" * 50 for i in range(300)], "b": "y" * 5000}
        c = self.t.compact(big, 2500)
        self.assertLessEqual(len(json.dumps(c, ensure_ascii=False)), 2500)
        self.assertTrue(any("ほか" in x for x in c["a"]))


class TestNamesFirst(unittest.TestCase):
    """まとめた結果（2,500 文字）の先頭に、名前の一覧が欠けずに残ること。"""

    @classmethod
    def setUpClass(cls):
        from src.chat import tools
        cls.t = tools

    def _c(self, tool, target):
        full = self.t.run_tool(tool, target)
        c = self.t.compact(full, 2500)
        self.assertLessEqual(len(json.dumps(c, ensure_ascii=False)), 2500)
        self.assertEqual(list(c)[0], self.t.NAMES_KEY)  # 先頭に置く
        return full, c, json.dumps(c[self.t.NAMES_KEY], ensure_ascii=False)

    def test_impact_table_keeps_all_layers(self):
        full, c, names = self._c("impact", "DWH_LOAN_CONTRACT")
        nk = full[self.t.NAMES_KEY]
        reached = [n for k in ("値として届く先（層ごと）", "条件として効く先（結合・絞り込みに使われ、その先へ流れる。層ごと）")
                   for v in nk.get(k, {}).values() for n in v]
        rpt = [n for n in reached if n.startswith("RPT_")]
        self.assertGreaterEqual(len(rpt), 5)
        for n in reached:  # 届く先は全部残る
            self.assertIn(n, names)
        for sline in full[self.t.NAMES_KEY]["送信ファイルと送り先"]:
            self.assertIn(sline, names)
        self.assertNotIn("名前が多いので切った", names)

    def test_origin_keeps_condition_tables(self):
        full, c, names = self._c("origin", "risk_loan_<対象月>.csv.DOUBTFUL_AMT")
        nk = c[self.t.NAMES_KEY]
        cond = [n for v in nk["条件として関わる表（結合・絞り込み・区分の判定。その上流も入口まで。層ごと）"].values() for n in v]
        self.assertIn("MST_OBLIGOR_CLASS", cond)
        self.assertIn("CTL_PROC_DATE", cond)
        self.assertIn("STG_LN_BALANCE", json.dumps(nk["値の流れの元（層ごと）"], ensure_ascii=False))
        self.assertIn("CDWHR05", names)

    def test_origin_external_table_listed(self):
        # 外部表 STG_SIN_RATING_EXT を通る出どころでも、元の表として名前が残る
        db = sqlite3.connect(_KB)
        tgt = db.execute("SELECT DISTINCT target_dataset FROM edges WHERE source_dataset='STG_SIN_RATING_EXT' "
                         "ORDER BY 1").fetchone()[0]
        db.close()
        _full, _c, names = self._c("origin", tgt)
        self.assertIn("STG_SIN_RATING_EXT", names)

    def test_job_trouble_writes_via_common_part(self):
        full, c, names = self._c("job_trouble", "D06_020")
        self.assertIn("DWH_LOAN_BALANCE_WK", names)
        self.assertIn("DWH_LOAN_BALANCE_DAILY", names)  # PKG_PARTITION_UTIL を通した書き
        self.assertIn("PKG_PARTITION_UTIL", names)
        for sline in full[self.t.NAMES_KEY]["止まったとき送られなくなるファイルと送り先"]:
            self.assertIn(sline, names)

    def test_findings_target_names_first(self):
        _full, c, names = self._c("findings", "PUBLIC")
        self.assertIn("SEC-03", names)
        self.assertIn("DWH_CUSTOMER_CONTACT", names)
        _full, c, names = self._c("findings", "暗号")
        self.assertIn("CDWHS02", names)
        _full, c, names = self._c("findings", "暗号キー")
        self.assertIn("SEC-13", names)
        # 多く当たっても、番号は全件か、切ったなら「ほか N 件（名前が多いので切った）」で件数が分かる
        _full, c, names = self._c("findings", "不具合")
        heads = c[self.t.NAMES_KEY]["当たった指摘（番号・種類・重さ: 対象の名前）"]
        if "名前が多いので切った" in names:
            cut = int(re.findall(r"ほか (\d+) 件", heads[-1])[0])
            self.assertEqual(len(heads) - 1 + cut, c["件数"])
        else:
            self.assertEqual(len(heads), c["件数"])

    def test_names_capped_with_count_when_too_many(self):
        big = {self.t.NAMES_KEY: {"届く表": {"DWH": [f"DWH_T{i:03d}" for i in range(400)]}}, "説明": "x" * 3000}
        c = self.t.compact(big, 2500)
        s = json.dumps(c, ensure_ascii=False)
        self.assertLessEqual(len(s), 2500)
        self.assertIn("名前が多いので切った", s)
        self.assertIn("DWH_T000", s)


class TestTraversal(unittest.TestCase):
    """たどり方: 条件として関わる表の上流、外部表、条件として効く先の下流、全部の欄での語の検索。"""

    @classmethod
    def setUpClass(cls):
        from src.chat import tools
        cls.t = tools

    def _names(self, tool, target):
        r = self.t.run_tool(tool, target)
        c = self.t.compact(r, 2500)
        self.assertLessEqual(len(json.dumps(c, ensure_ascii=False)), 2500)
        self.assertEqual(json.dumps(r[self.t.NAMES_KEY], ensure_ascii=False),
                         json.dumps(c[self.t.NAMES_KEY], ensure_ascii=False))  # 名前の一覧は切られていない
        return json.dumps(c[self.t.NAMES_KEY], ensure_ascii=False)

    def test_origin_condition_tables_traced_upstream(self):
        # 途中の段で結合の条件として関わる表（与信グループ）の、さらに上流の STG_ まで並ぶ
        n = self._names("origin", "RPT_LARGE_EXPOSURE_M.EXPOSURE_AMT")
        self.assertIn("DWH_CREDIT_GROUP", n)
        self.assertIn("STG_CIF_GROUP", n)
        self.assertIn("STG_CIF_CUSTOMER", self._names("origin", "RPT_INDUSTRY_LOAN_M.LOAN_BAL"))
        self.assertIn("STG_LN_REPAY_RESULT", self._names("origin", "RPT_DELINQ_DAILY_LIST.DELINQ_DAYS"))

    def test_origin_ctl_tables_listed_not_traced(self):
        r = self.t.origin("RPT_LARGE_EXPOSURE_M.EXPOSURE_AMT")
        n = json.dumps(r[self.t.NAMES_KEY], ensure_ascii=False)
        self.assertIn("CTL_PROC_DATE", n)
        self.assertNotIn("CTL_JOB_RUN", n)  # 実行管理の表の先（前のジョブの記録）へは広がらない

    def test_origin_external_table_and_file(self):
        n = self._names("origin", "RPT_RISK_LOAN_M.DOUBTFUL_AMT")
        self.assertIn("STG_SIN_RATING_EXT", n)
        self.assertIn("sin_rating.csv", n)
        self.assertIn("CDWHR12", n)
        # 外部表 → ファイル、写し → 受信ファイル は datasets の説明で補った行（印は補い）
        r = self.t.origin("STG_SIN_RATING.CUST_NO")
        s = json.dumps(r, ensure_ascii=False)
        self.assertIn("/cdwh/recv/sin_rating.csv", s)
        self.assertIn("【補い】", s)

    def test_impact_condition_targets_then_downstream(self):
        r = self.t.impact("DWH_DELINQUENCY_DAILY")
        nk = r[self.t.NAMES_KEY]
        cond = json.dumps(nk["条件として効く先（結合・絞り込みに使われ、その先へ流れる。層ごと）"], ensure_ascii=False)
        val = json.dumps(nk["値として届く先（層ごと）"], ensure_ascii=False)
        self.assertIn("RPT_INDUSTRY_LOAN_M", cond + val)
        self.assertIn("RPT_LARGE_EXPOSURE_M", cond + val)
        self.assertIn("RPT_DELINQ_DAILY_LIST", val)  # 値として届く先は値の側に残る
        self._names("impact", "DWH_DELINQUENCY_DAILY")

    def test_findings_word_hits_all_fields(self):
        n = self._names("findings", "マスク")
        self.assertIn("SEC-04", n)  # 観点「マスクの効き方」に当たる
        self.assertIn("V_CUSTOMER_MASKED", n)  # 対象の名前が名前の一覧に入る

    def test_all_targets_fit_limit(self):
        # 表・ジョブ・帳票の列の全部で、まとめた結果が 2,500 文字に収まる
        db = sqlite3.connect(_KB)
        tg = [("origin", f"{a}.{b}") for a, b in db.execute("SELECT dataset, column FROM columns "
                                                             "WHERE dataset LIKE 'RPT_%'")]
        tg += [("impact", a) for (a,) in db.execute("SELECT name FROM datasets WHERE kind='table'")]
        tg += [("job_trouble", a) for (a,) in db.execute("SELECT unit FROM units WHERE kind IN ('j','n')")]
        db.close()
        for tool, x in tg:
            c = self.t.compact(self.t.run_tool(tool, x), 2500)
            self.assertLessEqual(len(json.dumps(c, ensure_ascii=False)), 2500, (tool, x))

    def test_findings_order(self):
        r = self.t.findings("PKG_DWH_LOAN_CONTRACT")
        heads = r[self.t.NAMES_KEY]["当たった指摘（番号・種類・重さ: 対象の名前）"]
        ranks = []
        for h in heads:
            m = re.search(r"重さ ([高中低])", h)
            ranks.append({"高": 0, "中": 1, "低": 2}[m.group(1)] if m else
                         3 if "不具合の可能性" in h else 4 if "（不明" in h else 5)
        self.assertEqual(ranks, sorted(ranks))


class FakeAnswerCheck(unittest.TestCase):
    def test_answer_prompt_says_do_not_copy_names(self):
        from src.chat import engine
        self.assertIn("書き写さない", engine.ANSWER_PROMPT)

    def test_engine_passes_names_to_answer(self):
        from src.chat import engine

        class Fake:
            def __init__(self):
                self.user = ""

            def chat(self, messages, schema=None, purpose="", num_predict=None):
                if purpose == "route":
                    return json.dumps({"tool": "impact", "target": "DWH_LOAN_CONTRACT"}), {}
                self.user = messages[1]["content"]
                return "ok", {}
        f = Fake()
        engine.Engine(llm=f, log_path=os.path.join(_TMP, "a.jsonl")).ask("DWH_LOAN_CONTRACT を変えたら？")
        self.assertIn("名前の一覧", f.user)


class TestAnswerSplit(unittest.TestCase):
    """答え = LLM の要約 ＋ 道具の名前の一覧（LLM を通さない）。findings は keywords で探す。"""

    class Fake:
        def __init__(self, route):
            self.route = route
            self.user = ""

        def chat(self, messages, schema=None, purpose="", num_predict=None):
            if purpose == "route":
                return json.dumps(self.route, ensure_ascii=False), {"prompt_tokens": 1, "output_tokens": 1}
            self.user = messages[1]["content"]
            return "要約です（偽）", {"prompt_tokens": 1, "output_tokens": 1}

    def _ask(self, route, question):
        from src.chat import engine
        f = self.Fake(route)
        r = engine.Engine(llm=f, log_path=os.path.join(_TMP, "s.jsonl")).ask(question)
        return f, r

    def test_all_tools_answer_has_llm_part_and_list(self):
        from src.chat import engine
        cases = [({"tool": "impact", "target": "DWH_LOAN_CONTRACT", "keywords": []}, "DWH_LOAN_CONTRACT を変えたら？"),
                 ({"tool": "origin", "target": "RPT_PROVISION_M.PROVISION_AMT", "keywords": []}, "どこから来る？"),
                 ({"tool": "job_trouble", "target": "D06_020", "keywords": []}, "D06_020 が止まった"),
                 ({"tool": "findings", "target": "マスク", "keywords": ["マスク"]}, "マスクの指摘は？"),
                 ({"tool": "handover", "target": "PRC_MRT_COLLECTION_LIST", "keywords": []}, "引き継ぎ")]
        for route, qn in cases:
            f, r = self._ask(route, qn)
            self.assertEqual(r["answer_llm"], "要約です（偽）", route)
            self.assertTrue(r["answer"].startswith("要約です（偽）"))
            self.assertIn(engine.LIST_HEADING, r["answer"])
            self.assertIn(r["answer_list"], r["answer"])
            self.assertIn("result", r)
            self.assertIn("answer", r["llm"])
            self.assertIn("timings", r)

    def test_origin_list_has_all_names_but_llm_input_is_light(self):
        from src.chat import tools
        f, r = self._ask({"tool": "origin", "target": "RPT_PROVISION_M.PROVISION_AMT", "keywords": []}, "元は？")
        full = tools.origin("RPT_PROVISION_M.PROVISION_AMT")[tools.NAMES_KEY]
        for v in full.values():
            for n in (sum(v.values(), []) if isinstance(v, dict) else v):
                self.assertIn(n, r["answer_list"])  # 一覧は全部
        self.assertIn("STG_SIN_RATING_EXT", r["answer_list"])
        self.assertIn("件数", f.user)  # LLM には件数と先頭だけ

    def test_findings_uses_keywords(self):
        f, r = self._ask({"tool": "findings", "target": "二重登録", "keywords": ["二重登録", "2 重", "流し直す"]},
                         "流し直すと重複して入る処理は？")
        self.assertEqual(r["keywords"], ["二重登録", "2 重", "流し直す"])
        self.assertGreater(r["result"]["件数"], 0)

    def test_route_keywords_parsed(self):
        from src.chat import engine
        p, _ = engine._parse_route('{"tool":"findings","target":"x","keywords":["a","b","c","d","e"]}')
        self.assertEqual(p["keywords"], ["a", "b", "c", "d"])
        p, _ = engine._parse_route('{"tool":"impact","target":"x"}')
        self.assertEqual(p["keywords"], [])


class TestPRReview(unittest.TestCase):
    """PR の判断: 複数の対象、; 区切り、見つからない対象、一覧と件数の一致、names_markdown・compact が通る。"""

    def test_multi_targets_by_string(self):
        from src.chat import tools
        r = tools.run_tool("pr_review", "PRC_DWH_LOAN_BALANCE;DWH_LOAN_BALANCE_DAILY.OVERDUE_AMT;NO_SUCH_THING_X")
        n = r[tools.NAMES_KEY]
        rows = n["変える対象（名寄せの結果）"]
        self.assertEqual(len(rows), 3)
        self.assertIn("見つからない", rows[2])
        self.assertIn("表全体として調べた", rows[1])
        m = r["まとめ"]
        self.assertEqual(m["見つからない対象"], 1)
        val = sum(len(v) for v in n["値として届く先（全部の対象の合計。重複を除く。層ごと）"].values())
        cond = sum(len(v) for v in n["条件として効く先（全部の対象の合計。重複を除く。層ごと）"].values())
        self.assertEqual((m["うち値が流れる"], m["うち条件だけで関わる"]), (val, cond))
        self.assertEqual(m["影響の及ぶ表・ファイル"], val + cond)
        sends = n["中身が変わる・止まる送信ファイルと送り先"]
        self.assertEqual(m["送信ファイル"], len(sends))
        self.assertEqual(m["うち当局向け"], sum("当局向け" in x for x in sends))
        self.assertGreater(m["うち当局向け"], 0)
        jobs = n["テストで流し直すジョブ（実行の順。ジョブネットの順序と番号から）"]
        self.assertEqual(m["流し直すジョブ"], len(jobs))
        self.assertIn("D06_020", jobs[0])  # 変えるプログラムを呼ぶジョブが先（日次 → 月次の順）
        self.assertLess(min(i for i, j in enumerate(jobs) if "CDWH_MONTH_RPT" in j),
                        len(jobs))
        self.assertEqual(m["既知の指摘"], len(n["変える対象に付いた既知の指摘（直すついでに確かめる所）"]))
        marks = n["【推測】【不明】の印が付いたつながり（人が確かめる所）"]
        self.assertEqual(len(marks), len(set(marks)))
        self.assertEqual(m["確かめること"], len(n["確かめることの一覧"]))
        self.assertTrue(any("現新比較" in x for x in n["確かめることの一覧"]))
        self.assertTrue(any("NO_SUCH_THING_X" in x for x in n["確かめることの一覧"]))
        md = tools.names_markdown(r)
        self.assertIn("RPT_RISK_LOAN_M", md)
        self.assertLessEqual(len(json.dumps(tools.compact(r), ensure_ascii=False)), 2500)
        tools.light_for_llm(r)

    def test_list_and_single_same_as_impact(self):
        from src.chat import tools
        a = tools.pr_review(["DWH_DELINQUENCY_DAILY.DELINQ_DAYS"])
        b = tools.impact("DWH_DELINQUENCY_DAILY.DELINQ_DAYS")
        self.assertEqual(a["まとめ"]["影響の及ぶ表・ファイル"], b["まとめ"]["届く表・ファイル"])
        self.assertEqual(a["まとめ"]["送信ファイル"], b["まとめ"]["送信ファイル"])

    def test_pr_review_unknown_column_japanese(self):
        # 列名が日本語（論理名）でも「列が知識ベースに無い対象」に数える
        from src.chat import tools
        for t in ("DWH_COLLATERAL.NEW_COL_X", "DWH_COLLATERAL.担保評価額"):
            a = tools.pr_review([t])
            self.assertEqual(a["まとめ"]["列が知識ベースに無い対象"], 1, t)

    def test_engine_routes_pr(self):
        from src.chat import engine
        p, _ = engine._parse_route('{"tool":"pr_review","target":"A","keywords":[],"targets":["A","B.C"]}')
        self.assertEqual(p["targets"], ["A", "B.C"])
        self.assertEqual(engine.fallback_route("この PR をマージしてよいか"), "pr_review")
        self.assertIn("結論は出さない", engine.ANSWER_PROMPT)

        class Fake:
            def chat(self, messages, schema=None, purpose="", num_predict=None):
                if purpose == "route":  # LLM が impact を選び targets を落としても、PR の語で pr_review に、名前は質問から拾う
                    return '{"tool":"impact","target":"PRC_DWH_LOAN_BALANCE","keywords":[],"targets":[]}', {}
                return "要約", {}
        r = engine.Engine(llm=Fake(), log_path=os.path.join(_TMP, "pr.jsonl")).ask(
            "PRC_DWH_LOAN_BALANCE と MRT_COLLECTION_LIST を変える PR です。確かめることは？")
        self.assertEqual(r["tool"], "pr_review")
        self.assertIn("MRT_COLLECTION_LIST", r["target"])
        self.assertIn("PRC_DWH_LOAN_BALANCE", r["target"])
        self.assertIn("確かめることの一覧", r["answer_list"])


class TestVariants(unittest.TestCase):
    def test_variants_and_paren_words(self):
        from src.chat import tools
        self.assertIn("2重", tools._variants("二重"))
        self.assertIn("2 重", tools._variants("二重"))
        self.assertIn("3ヶ月", tools._variants("三か月"))
        self.assertIn("PASSWORD", tools._query_words("暗号キー（PASSWORD）が無い転送"))

    def test_findings_multi_keywords_rank(self):
        from src.chat import tools
        r = tools.findings("暗号キー", keywords=["暗号キー", "PASSWORD"])
        heads = r[tools.NAMES_KEY]["当たった指摘（番号・種類・重さ: 対象の名前）"]
        self.assertGreater(len(heads), 0)
        # 1 語だけのときより多く（言い換えの分も）当たる
        self.assertGreaterEqual(r["件数"], tools.findings("暗号キー")["件数"])


class TestLLMGuard(unittest.TestCase):
    def test_refuses_non_local(self):
        from src.chat import llm
        for url in ("http://192.0.2.10:11434", "http://example.com", "https://api.example.com/v1",
                    "http://127.0.0.1.example.com:11434", "file:///etc/passwd"):
            with self.assertRaises(llm.NotLocalError, msg=url):
                llm.OllamaLLM(url=url, log_path=os.path.join(_TMP, "x.jsonl"))

    def test_refuses_if_url_changed_later(self):
        from src.chat import llm
        m = llm.OllamaLLM(url="http://127.0.0.1:1", log_path=os.path.join(_TMP, "x.jsonl"))
        m.url = "http://10.0.0.5:11434"
        with self.assertRaises(llm.NotLocalError):
            m.chat([{"role": "user", "content": "hi"}])

    def test_local_allowed(self):
        from src.chat import llm
        for url in ("http://127.0.0.1:11435", "http://localhost:11434"):
            llm.OllamaLLM(url=url, log_path=os.path.join(_TMP, "x.jsonl"))


class FakeLLM:
    """偽の LLM。振り分けの返りを決めておき、答えは検索結果の道具名を返す。"""

    def __init__(self, route_reply):
        self.route_reply = route_reply
        self.calls = []

    def chat(self, messages, schema=None, purpose="", num_predict=None):
        self.calls.append((purpose, messages))
        if purpose == "route":
            return self.route_reply, {"prompt_tokens": 10, "output_tokens": 5}
        return "答えです（偽）", {"prompt_tokens": 100, "output_tokens": 20}


class TestEngine(unittest.TestCase):
    def setUp(self):
        from src.chat import engine
        self.engine = engine
        self.log = os.path.join(_TMP, "asks.jsonl")

    def test_full_round(self):
        fake = FakeLLM(json.dumps({"tool": "impact", "target": "DWH_LOAN_CONTRACT.CONTRACT_AMT"}))
        e = self.engine.Engine(llm=fake, log_path=self.log)
        r = e.ask("DWH_LOAN_CONTRACT の CONTRACT_AMT を変えたら？")
        self.assertEqual(r["tool"], "impact")
        self.assertEqual(r["target"], "DWH_LOAN_CONTRACT.CONTRACT_AMT")
        self.assertEqual(r["answer_llm"], "答えです（偽）")
        self.assertTrue(r["answer"].startswith("答えです（偽）"))
        self.assertIn("route_s", r["timings"])
        self.assertIn("answer_s", r["timings"])
        self.assertEqual([c[0] for c in fake.calls], ["route", "answer"])
        # 答えの段には検索結果が入っている
        self.assertIn("RPT_MGMT_MONTHLY", fake.calls[1][1][1]["content"])
        with open(self.log, encoding="utf-8") as f:
            last = json.loads(f.readlines()[-1])
        self.assertEqual(last["tool"], "impact")

    def test_broken_json_falls_back(self):
        fake = FakeLLM("ええと、impact かな {tool: impact")
        e = self.engine.Engine(llm=fake, log_path=self.log)
        r = e.ask("D06_010 が異常終了しました。どうすればいい？")
        self.assertIn("route_fallback", r)
        self.assertEqual(r["tool"], "job_trouble")
        self.assertEqual(r["target"], "/CDWH_DAILY/JN_D06_DWH_LOAN/D06_010")  # 質問文から拾う

    def test_unknown_tool_falls_back(self):
        fake = FakeLLM(json.dumps({"tool": "search", "target": "x"}))
        e = self.engine.Engine(llm=fake, log_path=self.log)
        r = e.ask("リスク管理債権ファイルはどこから来ていますか")
        self.assertIn("route_fallback", r)
        self.assertEqual(r["tool"], "origin")
        self.assertEqual(r["target"], "risk_loan_<対象月>.csv")

    def test_bad_target_is_recovered_from_question(self):
        fake = FakeLLM(json.dumps({"tool": "handover", "target": "督促リストのプログラム的なもの"}))
        e = self.engine.Engine(llm=fake, log_path=self.log)
        r = e.ask("PRC_MRT_COLLECTION_LIST の役割は？")
        self.assertEqual(r["target"], "PRC_MRT_COLLECTION_LIST")

    def test_tool_switched_when_kind_mismatch(self):
        # LLM が impact を選んでも、対象がジョブネットなら障害対応の道具に替える
        fake = FakeLLM(json.dumps({"tool": "impact", "target": "JN_D11_END"}))
        e = self.engine.Engine(llm=fake, log_path=self.log)
        r = e.ask("JN_D11_END が止まったら月次はどうなりますか？")
        self.assertEqual(r["tool"], "job_trouble")
        self.assertIn("tool_switched", r)
        self.assertEqual(r["target"], "/CDWH_DAILY/JN_D11_END")

    def test_unknown_target_asks_back(self):
        fake = FakeLLM(json.dumps({"tool": "impact", "target": "ZZZ_NO_SUCH"}))
        e = self.engine.Engine(llm=fake, log_path=self.log)
        r = e.ask("ZZZ_NO_SUCH を変えたら？")
        self.assertIsNone(r["target"])
        self.assertIn("見つけられません", r["answer"])
        self.assertEqual([c[0] for c in fake.calls], ["route"])  # 答えの LLM は呼ばない

    def test_llm_down_still_answers_with_result(self):
        class Down:
            def chat(self, *a, **k):
                raise ConnectionError("down")
        e = self.engine.Engine(llm=Down(), log_path=self.log)
        r = e.ask("PRC_MRT_COLLECTION_LIST を引き継ぎます。役割は？")
        self.assertEqual(r["tool"], "handover")
        self.assertIsNotNone(r["result"])


class TestServerPage(unittest.TestCase):
    def test_page_has_no_external_urls(self):
        from src.chat import server
        page = server.render_page()
        self.assertNotIn("http://", page.replace("http://127.0.0.1", ""))
        self.assertNotIn("https://", page)
        self.assertEqual(len(server.EXAMPLES), 6)


class TestSkillsV4(unittest.TestCase):
    """4 回目の版: 「…」で切れた文を LLM に渡さない／道具が足す事実（不備の照会・出どころ・引き継ぎ・障害対応）"""

    @classmethod
    def setUpClass(cls):
        from src.chat import skills, tools
        cls.skills, cls.tools = skills, tools
        cls.all = skills.load_all()

    def test_sentence_cuts_at_period_outside_parens(self):
        s = self.skills._sentence("あいうえおかきくけこさしすせそたちつてと（なに。ぬねの）はひふ。" + "へ" * 200, 60)
        self.assertTrue(s.endswith("はひふ。"), s)
        self.assertNotIn("…", self.skills._sentence("あいう…えお", 50))

    def test_no_ellipsis(self):
        f = self.skills._no_ellipsis
        self.assertEqual(f("…ほか 49 件（省略）"), "ほか 49 件（下の一覧にある）")
        out = f({"a": ["一つ目の文です。二つ目の文は途中で切れ…（x.sql:1…"], "b": "切れていない"})
        self.assertEqual(out["a"][0], "一つ目の文です。")
        self.assertEqual(out["b"], "切れていない")

    def _enriched(self, tool, res, question):
        import json
        e = self.skills.enrich(self.tools, self.all[tool], res, self.tools.light_for_llm(res), question=question, limit=3000)
        return e, json.dumps(e, ensure_ascii=False)

    def test_findings_hits(self):
        res = self.tools.findings("不具合", ["延滞", "判定", "漏れ"])
        e, j = self._enriched("findings", res, "延滞の判定がずれる不具合はありますか")
        f = e[self.skills.FACTS_KEY]
        rows = [v for k, v in f.items() if k.startswith("当たった指摘の上位")][0]
        self.assertLessEqual(len(rows), 6)
        self.assertRegex(rows[0], r"当たった語 \d/3")
        self.assertNotIn("…", j)
        self.assertNotIn("指摘の内容", e)

    def test_origin_entries(self):
        res = self.tools.run_tool("origin", "RPT_COLLECTION_NOTICE.COLLECTION_STAGE")
        e, j = self._enriched("origin", res, "段階は何を元に決めていますか")
        self.assertIn("受信ファイルは無い", j)
        res = self.tools.run_tool("origin", "RPT_RISK_LOAN_M.DOUBTFUL_AMT")
        e, j = self._enriched("origin", res, "どこから来ていますか")
        self.assertTrue(any(k.startswith("値の流れの入口（受信ファイル") for k in e[self.skills.FACTS_KEY]))
        self.assertNotIn("…", j)

    def test_handover_when_and_trouble_rerun(self):
        res = self.tools.run_tool("handover", "PRC_PURGE_HISTORY")
        e, j = self._enriched("handover", res, "いつ動きますか")
        self.assertIn("1 月ごと", j)
        res = self.tools.run_tool("job_trouble", "D08_010")
        e, j = self._enriched("job_trouble", res, "止まりました")
        self.assertIn("流し直しの注意（設計書。切らずに）", e[self.skills.FACTS_KEY])
        self.assertNotIn("…", j)
        self.assertNotIn("流し直すときの注意（設計書）", e)


if __name__ == "__main__":
    unittest.main()


class TestSkills(unittest.TestCase):
    """スキル: 読み込み・足す事実・機械の点検・書き直し（LLM は偽物）。"""

    @classmethod
    def setUpClass(cls):
        from src.chat import engine as _e, skills, tools as _t
        global engine, tools
        engine, tools = _e, _t
        cls.skills = skills
        cls.all = skills.load_all()

    def test_six_skills_one_per_tool(self):
        self.assertEqual(set(self.all), set(tools.TOOLS))
        for s in self.all.values():
            self.assertTrue(s.labels and s.labels[0] == "結論")
            for lab in s.labels:  # 見出しは本文の答えの型に書いてある
                self.assertIn(lab + ":", s.body)
            self.assertLess(len(s.body), 1500)

    def test_parse_rejects_missing_head(self):
        with self.assertRaises(ValueError):
            self.skills.parse("本文だけ")
        with self.assertRaises(ValueError):
            self.skills.parse("---\nname: x\ndescription: y\n---\n本文")
        with self.assertRaises(ValueError):
            self.skills.parse("---\nname: x\ndescription: y\ntool: impact\nextra: nazo\n---\n本文")

    def test_enrich_counts_issues_and_sends(self):
        r = tools.run_tool("impact", "STG_SIN_RATING")
        light = self.skills.enrich(tools, self.all["impact"], r, tools.light_for_llm(r),
                                   question="どの帳票の表（RPT_）に影響しますか", limit=3000)
        facts = light[self.skills.FACTS_KEY]
        self.assertLessEqual(len(json.dumps(light, ensure_ascii=False)), 3300)
        self.assertEqual(facts["聞かれた帳票の表（RPT。全部）"],
                         {"値として届く": ["RPT_SELF_ASSESS_M", "RPT_PROVISION_M"], "条件として効く": ["RPT_RISK_LOAN_M", "RPT_MGMT_MONTHLY"]})
        self.assertEqual(facts["印の付いた届く先"]["件数"], sum(1 for x in r["届く先（段・届き方・根拠）"] if "【" in x))
        self.assertIn("MRT_CUSTOMER_MSK【推測】", facts["印の付いた届く先"]["名前と印（先頭 4 件）"][0])
        cnt = facts["関係する指摘の内訳"]
        self.assertEqual(cnt["合計"], sum(v for k, v in cnt.items() if k != "合計"))
        self.assertEqual(cnt["合計"], len(tools.last_issue_ids()))
        self.assertNotIn("関係する指摘", light)  # 番号の並びは内訳に置き換える
        sends = facts["送信ファイルと送り先"]
        self.assertEqual(sends["送信ファイル"], r["まとめ"]["送信ファイル"])
        self.assertEqual(sends["うち当局向け"], 2)
        self.assertEqual(len(sends["当局向けのファイルと送り先（全部）"]), 2)
        self.assertIn("CDWHS03", sends["当局向けのファイルと送り先（全部）"][0])

    def test_origin_path_not_cut(self):
        r = tools.run_tool("origin", "RPT_RISK_LOAN_M.DOUBTFUL_AMT")
        light = self.skills.enrich(tools, self.all["origin"], r, tools.light_for_llm(r), limit=3000)
        path = light[self.skills.FACTS_KEY]["経路（切らずに全部。値の流れ）"]
        self.assertTrue(str(path).endswith("RPT_RISK_LOAN_M") or "RPT_RISK_LOAN_M" in str(path))
        self.assertNotIn("…", str(path))

    def test_baseline_result_unchanged_by_skill_support(self):
        r = tools.run_tool("impact", "STG_SIN_RATING")
        self.assertFalse(any(k.startswith("_") or "スキル" in k for k in r))

    def test_check_answer(self):
        sk = self.all["impact"]
        r = tools.run_tool("impact", "STG_SIN_RATING")
        light = self.skills.enrich(tools, sk, r, tools.light_for_llm(r), limit=3000)
        good = ("結論: RPT_SELF_ASSESS_M と RPT_PROVISION_M に値として届きます。\n影響の広さ: 届く表・ファイルは 12 件（値が流れる 8 件、条件だけで関わる 4 件）です。\n"
                "送り先: 送信ファイルは 4 件で、うち当局向けは 2 件（CDWHS03、CDWHS04）です。\n確かでない所: MRT_CUSTOMER_MSK に【推測】の印があります。\n"
                "指摘: 関係する指摘は合計 67 件です。\n次に確かめること: 当局向けの受け手への連絡を確かめます。")
        self.assertEqual(self.skills.check_answer(good, "質問", light, sk), [])
        bad = good.replace("12 件", "30 件").replace("RPT_PROVISION_M", "RPT_NAZO_M").replace("次に確かめること:", "最後に:")
        probs = "\n".join(self.skills.check_answer(bad, "質問", light, sk))
        self.assertIn("30", probs)
        self.assertIn("RPT_NAZO_M", probs)
        self.assertIn("次に確かめること", probs)

    def test_check_pr_verdict(self):
        sk = self.all["pr_review"]
        probs = self.skills.check_answer("結論: マージしてよいです。", "質問", {}, sk)
        self.assertTrue(any("結論を書いている" in p for p in probs))

    def test_engine_with_skill_retries_once(self):
        outer = self

        class Fake:
            def __init__(self):
                self.calls = []

            def chat(self, messages, schema=None, purpose="", num_predict=None):
                self.calls.append((purpose, messages))
                if purpose == "route":
                    return json.dumps({"tool": "impact", "target": "STG_SIN_RATING", "keywords": [], "targets": []}), {}
                if purpose == "answer":
                    return "影響は 99 件です。", {}
                return ("結論: 影響します。\n影響の広さ: 届く表・ファイルは 12 件です。\n送り先: 送信ファイルは 4 件です。\n"
                        "確かでない所: 検索結果にはありません\n指摘: 合計 67 件です。\n次に確かめること: 一覧を見ます。"), {}

        with tempfile.TemporaryDirectory() as d:
            f = Fake()
            rec = engine.Engine(llm=f, log_path=os.path.join(d, "a.jsonl"), skills=self.all).ask(
                "STG_SIN_RATING の定義を変えたら影響は？")
        self.assertEqual([c[0] for c in f.calls], ["route", "answer", "answer_retry"])
        self.assertIn("スキル: impact-check", f.calls[1][1][0]["content"])
        self.assertIn("スキルが足した事実", f.calls[1][1][1]["content"])
        self.assertTrue(rec["check_ok"])
        self.assertTrue(rec["check"][0])
        self.assertTrue(rec["answer_llm"].startswith("結論:"))
        self.assertEqual(rec["answer_first"], "影響は 99 件です。")
        self.assertIn("名前の一覧", rec["answer"])  # 一覧はスキルありでも道具がそのまま付ける

    def test_engine_without_skill_is_as_before(self):
        class Fake:
            def chat(self, messages, schema=None, purpose="", num_predict=None):
                if purpose == "route":
                    return json.dumps({"tool": "impact", "target": "STG_SIN_RATING", "keywords": [], "targets": []}), {}
                self.system, self.user = messages[0]["content"], messages[1]["content"]
                return "要約です。", {}

        with tempfile.TemporaryDirectory() as d:
            f = Fake()
            rec = engine.Engine(llm=f, log_path=os.path.join(d, "a.jsonl")).ask("STG_SIN_RATING の定義を変えたら影響は？")
        self.assertEqual(f.system, engine.ANSWER_PROMPT)
        self.assertNotIn("スキル", f.user)
        self.assertNotIn("check", rec)
