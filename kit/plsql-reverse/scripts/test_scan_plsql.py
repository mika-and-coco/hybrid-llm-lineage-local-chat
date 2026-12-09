"""scan_plsql.py の自動テスト。作りものの PL/SQL で、拾えるものと拾わないものを確かめる。

    python3 -m unittest test_scan_plsql
"""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import scan_plsql as sp  # noqa: E402

SPEC = """CREATE OR REPLACE PACKAGE URI_PKG AS
  PROCEDURE MAIN(p_bi IN VARCHAR2);
  FUNCTION ZEI(p_kin IN NUMBER) RETURN NUMBER;
END URI_PKG;
/
"""

BODY = """CREATE OR REPLACE PACKAGE BODY URI_PKG AS
  -- INSERT INTO DAMMY_COMMENT はコメントなので拾わない
  gc_msg CONSTANT VARCHAR2(40) := 'DELETE FROM DAMMY_STRING';
  CURSOR c_mise IS SELECT mise_cd FROM MISE_MST WHERE yuko = '1';

  PROCEDURE LOG(p_msg IN VARCHAR2);

  FUNCTION ZEI(p_kin IN NUMBER) RETURN NUMBER IS
  BEGIN
    RETURN CASE WHEN p_kin > 0 THEN ROUND(p_kin * 0.1) ELSE 0 END;
  END ZEI;

  PROCEDURE LOG(p_msg IN VARCHAR2) IS
    PRAGMA AUTONOMOUS_TRANSACTION;
  BEGIN
    INSERT INTO URI_LOG (log_no, msg) VALUES (URI_LOG_SEQ.NEXTVAL, p_msg);
    COMMIT;
  END LOG;

  PROCEDURE SHUKEI(p_bi IN VARCHAR2) IS
    TYPE t_tab IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
    v_tab t_tab;
    v_nen NUMBER;
    PROCEDURE NAIBU IS
    BEGIN
      DELETE FROM URI_WK;
    END NAIBU;
  BEGIN
    NAIBU;
    v_tab.DELETE;
    v_tab(1) := 0;
    rec.arr(1) := 0;
    SELECT EXTRACT(YEAR FROM SYSDATE) INTO v_nen FROM DUAL;
    FOR r IN (WITH kijun AS (SELECT mise_cd FROM MISE_MST)
              SELECT u.mise_cd, SUM(u.kin) kin
                FROM URI_MEISAI u, kijun k
                JOIN SHOHIN_MST s ON s.shohin_cd = u.shohin_cd
               WHERE u.mise_cd = k.mise_cd
                 AND u.kin > (SELECT AVG(kin) FROM URI_HEIKIN)
               GROUP BY u.mise_cd) LOOP
      INSERT INTO URI_WK (mise_cd, kin, zei) VALUES (r.mise_cd, r.kin, ZEI(r.kin));
    END LOOP;
    SELECT kin INTO v_nen FROM URI_ZAN WHERE mise_cd = '1' FOR UPDATE;
    UPDATE URI_ZAN z SET z.kin = v_nen WHERE z.mise_cd = '1';
    MERGE INTO URI_GEPPO g USING URI_WK w ON (g.mise_cd = w.mise_cd)
      WHEN MATCHED THEN UPDATE SET g.kin = w.kin
      WHEN NOT MATCHED THEN INSERT (mise_cd, kin) VALUES (w.mise_cd, w.kin);
    INSERT INTO HONSHA.URI_RENKEI@HONSHA_LNK (mise_cd) SELECT mise_cd FROM URI_WK;
  EXCEPTION
    WHEN OTHERS THEN
      NULL;
  END SHUKEI;

  PROCEDURE MAIN(p_bi IN VARCHAR2) IS
    v_sql VARCHAR2(200);
  BEGIN
    LOG('start');
    SHUKEI(p_bi);
    KYO_PKG.TSUCHI(p_bi);
    DBMS_OUTPUT.PUT_LINE('x');
    v_sql := 'TRUNCATE TABLE URI_TMP';
    EXECUTE IMMEDIATE v_sql;
    EXECUTE IMMEDIATE 'DELETE FROM ' || p_bi;
    COMMIT;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      RAISE_APPLICATION_ERROR(-20010, 'NG');
  END MAIN;
BEGIN
  SELECT COUNT(*) INTO gc_dummy FROM URI_SETTEI;
END URI_PKG;
/
"""

OTHER = """SET SERVEROUTPUT ON
PROMPT it's a start
CONNECT scott/himitsu@ORCL
CREATE TABLE URI_ZAN (mise_cd VARCHAR2(4), kin NUMBER);
COMMENT ON TABLE URI_ZAN IS '売上残高';
COMMENT ON COLUMN URI_ZAN.kin IS '金額';
CREATE OR REPLACE SYNONYM URI_HEIKIN FOR KEIRI.HEIKIN_TBL@KEIRI_LNK;
CREATE OR REPLACE VIEW URI_V AS SELECT z.mise_cd FROM URI_ZAN z;
CREATE OR REPLACE TRIGGER URI_ZAN_AU
  AFTER UPDATE OR DELETE ON URI_ZAN FOR EACH ROW
BEGIN
  INSERT INTO URI_RIREKI (mise_cd) VALUES (:OLD.mise_cd);
END;
/
CREATE OR REPLACE PROCEDURE URI_KIDO IS
BEGIN
  URI_PKG.MAIN('20261128');
END;
/
EXEC URI_PKG.MAIN('20261128')
BEGIN
  URI_KIDO;
END;
/
"""


def scan(files):
    tmp = Path(tempfile.mkdtemp())
    for name, text in files.items():
        p = tmp / "src" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    got = sp.run(tmp / "src", tmp / "out")
    out = {}
    for p in (tmp / "out").glob("*.csv"):
        with p.open(encoding="utf-8-sig", newline="") as f:
            out[p.stem] = list(csv.DictReader(f))
    out["text"] = "".join(p.read_text(encoding="utf-8-sig") for p in (tmp / "out").glob("*.csv"))
    return out, got


class ScanTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out, cls.got = scan({"plsql/URI_PKG.pks": SPEC, "plsql/URI_PKG.pkb": BODY, "ddl/other.sql": OTHER})

    def access(self, unit):
        return sorted((a["op"], a["object"], a["how"]) for a in self.out["table_access"] if a["unit"] == unit)

    def test_subprograms(self):
        subs = {s["unit"]: s for s in self.out["subprograms"]}
        self.assertEqual(sorted(subs), ["URI_KIDO", "URI_PKG.LOG", "URI_PKG.MAIN", "URI_PKG.SHUKEI", "URI_PKG.ZEI"])
        self.assertEqual(subs["URI_PKG.MAIN"]["scope"], "public")
        self.assertEqual(subs["URI_PKG.LOG"]["scope"], "private")       # 前方宣言は数えない
        self.assertEqual(subs["URI_PKG.ZEI"]["kind"], "function")
        self.assertIn("p_bi IN VARCHAR2", subs["URI_PKG.SHUKEI"]["params"])
        # 中で宣言したサブプログラム（NAIBU）と CASE 式で、終わりを取り違えない
        self.assertEqual((subs["URI_PKG.SHUKEI"]["line_start"], subs["URI_PKG.SHUKEI"]["line_end"]), ("20", "52"))

    def test_table_access(self):
        self.assertEqual(self.access("URI_PKG.SHUKEI"), sorted([
            ("DELETE", "URI_WK", "static"), ("SELECT", "MISE_MST", "static"), ("SELECT", "URI_MEISAI", "static"),
            ("SELECT", "SHOHIN_MST", "static"), ("SELECT", "URI_HEIKIN", "static"), ("INSERT", "URI_WK", "static"),
            ("SELECT", "URI_ZAN", "static"), ("UPDATE", "URI_ZAN", "static"), ("MERGE", "URI_GEPPO", "static"),
            ("SELECT", "URI_WK", "static"), ("INSERT", "URI_RENKEI", "static")]))
        self.assertEqual(self.access("URI_PKG.LOG"), [("INSERT", "URI_LOG", "static"), ("NEXTVAL", "URI_LOG_SEQ", "static")])
        self.assertEqual(self.access("URI_PKG.#decl"), [("SELECT", "MISE_MST", "static")])
        self.assertEqual(self.access("URI_PKG.#init"), [("SELECT", "URI_SETTEI", "static")])
        self.assertEqual(self.access("URI_PKG.MAIN"), [("TRUNCATE", "URI_TMP", "string")])   # 文字列の中
        self.assertEqual(self.access("URI_ZAN_AU"), [("INSERT", "URI_RIREKI", "static")])
        self.assertEqual(self.access("URI_V"), [("SELECT", "URI_ZAN", "static")])
        names = {a["object"] for a in self.out["table_access"]}
        self.assertFalse(names & {"DAMMY_COMMENT", "DAMMY_STRING", "DUAL", "KIJUN", "SYSDATE", "V_TAB"})
        link = next(a for a in self.out["table_access"] if a["object"] == "URI_RENKEI")
        self.assertEqual((link["schema"], link["dblink"]), ("HONSHA", "HONSHA_LNK"))
        defined = {a["object"]: a["defined"] for a in self.out["table_access"]}
        self.assertEqual(defined["URI_ZAN"], "table")
        self.assertEqual(defined["URI_HEIKIN"], "synonym→KEIRI.HEIKIN_TBL@KEIRI_LNK")
        self.assertEqual(defined["URI_MEISAI"], "")

    def test_calls(self):
        calls = sorted((c["caller"], c["callee"], c["callee_kind"]) for c in self.out["calls"])
        self.assertEqual(calls, sorted([
            ("URI_PKG.SHUKEI", "URI_PKG.ZEI", "input"),
            ("URI_PKG.MAIN", "URI_PKG.LOG", "input"), ("URI_PKG.MAIN", "URI_PKG.SHUKEI", "input"),
            ("URI_PKG.MAIN", "KYO_PKG.TSUCHI", "missing"), ("URI_PKG.MAIN", "DBMS_OUTPUT.PUT_LINE", "builtin"),
            ("URI_KIDO", "URI_PKG.MAIN", "input"),
            ("ddl/other.sql", "URI_PKG.MAIN", "input"), ("ddl/other.sql", "URI_KIDO", "input")]))

    def test_findings(self):
        got = {(f["unit"], f["kind"]) for f in self.out["findings"]}
        for want in [("URI_PKG.LOG", "自律トランザクション"), ("URI_PKG.LOG", "COMMIT"),
                     ("URI_PKG.SHUKEI", "WHEN OTHERS THEN NULL"), ("URI_PKG.SHUKEI", "DB リンク"),
                     ("URI_PKG.MAIN", "動的 SQL"), ("URI_PKG.MAIN", "テーブル名を組み立てている"),
                     ("URI_PKG.MAIN", "WHEN OTHERS"), ("URI_PKG.MAIN", "ROLLBACK"),
                     ("URI_PKG.MAIN", "RAISE_APPLICATION_ERROR"), ("ddl/other.sql", "認証情報")]:
            self.assertIn(want, got)
        self.assertNotIn(("URI_PKG.SHUKEI", "WHEN OTHERS"), got)
        code = next(f["detail"] for f in self.out["findings"] if f["kind"] == "RAISE_APPLICATION_ERROR")
        self.assertEqual(code, "-20010")

    def test_objects(self):
        objs = {(o["kind"], o["name"]): o for o in self.out["objects"]}
        for want in [("package", "URI_PKG"), ("package body", "URI_PKG"), ("table", "URI_ZAN"), ("synonym", "URI_HEIKIN"),
                     ("view", "URI_V"), ("trigger", "URI_ZAN_AU"), ("procedure", "URI_KIDO"), ("script", "ddl/other.sql")]:
            self.assertIn(want, objs)
        trg = objs[("trigger", "URI_ZAN_AU")]
        self.assertEqual(trg["target"], "URI_ZAN")
        self.assertEqual(objs[("table", "URI_ZAN")]["comment"], "売上残高")
        self.assertEqual(trg["note"], "AFTER UPDATE OR DELETE（行ごと）")

    def test_no_secret(self):
        self.assertNotIn("himitsu", self.out["text"])

    def test_broken_and_empty(self):
        out, got = scan({"a.pkb": "CREATE PACKAGE BODY P AS\n PROCEDURE X IS\n BEGIN\n  DELETE FROM T1;\n",
                         "b.sql": "", "c.txt": "DELETE FROM NOT_READ;"})
        self.assertEqual(got["files"], 2)                                 # .txt は読まない
        self.assertEqual([(a["unit"], a["object"]) for a in out["table_access"]], [("P.X", "T1")])

    def test_sjis(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "s.sql").write_bytes("-- 売上\nCREATE PROCEDURE 売上 IS\nBEGIN\n DELETE FROM 売上明細;\nEND;\n/\n".encode("cp932"))
        sp.run(tmp, tmp / "out")
        text = (tmp / "out" / "table_access.csv").read_text(encoding="utf-8-sig")
        self.assertIn("売上,売上明細,,DELETE", text)


if __name__ == "__main__":
    unittest.main()
