# -*- coding: utf-8 -*-
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tables_def import T, AUDIT  # noqa: E402
from programs_def import P  # noqa: E402
from ops_def import JN, ROOTS, XF, DEF, CL  # noqa: E402

ROOT = sys.argv[1]
S = os.path.join(ROOT, "sample")
A = os.path.join(ROOT, "answer_key")


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def wcsv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        cw = csv.writer(f, lineterminator="\n")
        cw.writerow(header)
        cw.writerows(rows)


def parse_cols(txt):
    out = []
    for line in txt.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        name, typ, nn, cmt = line.split(" ", 3)
        out.append((name, typ, nn == "NN", cmt))
    return out


# ------------------------------------------------------------------ DDL
LAYER_FILE = {"MST": ("01_mst.sql", "コード・マスタ（MST_）"),
              "CTL": ("02_ctl.sql", "処理日付・実行管理（CTL_）"),
              "STG": ("03_stg.sql", "取込（STG_）"),
              "DWH": ("04_dwh.sql", "統合した明細・履歴（DWH_）"),
              "MRT": ("05_mrt.sql", "集計（MRT_）"),
              "RPT": ("06_rpt.sql", "帳票・当局向け報告（RPT_）")}


def header(fname, title, user="CDWH"):
    return ("-- " + "=" * 68 + "\n"
            f"-- {fname}  {title}\n"
            f"-- 実行ユーザー: {user}\n"
            "-- " + "=" * 68 + "\n"
            "SET DEFINE OFF\n"
            + ("ALTER SESSION SET NLS_LENGTH_SEMANTICS = CHAR;\n" if user == "CDWH" else "")
            + "\n")


def table_ddl(t):
    cols = parse_cols(t["cols"])
    if t["audit"]:
        cols += parse_cols(AUDIT)
    t["_cols"] = cols
    width = max(len(c[0]) for c in cols) + 2
    tw = max(len(c[1]) for c in cols) + 2
    lines = []
    for c in cols:
        lines.append("  " + c[0].ljust(width) + (c[1].ljust(tw) + ("NOT NULL" if c[2] else "")).rstrip())
    cons = []
    part = t["part"]
    if t["pk"]:
        pk = f"  CONSTRAINT PK_{t['name']} PRIMARY KEY ({', '.join(t['pk'])})"
        if part:
            pk += " USING INDEX LOCAL"
        cons.append(pk)
    for i, (col, rt, rc) in enumerate(t["fk"], start=1):
        cons.append(f"  CONSTRAINT FK_{t['name']}_{i:02d} FOREIGN KEY ({col}) REFERENCES {rt} ({rc})")
    body = ",\n".join(lines + cons)
    out = f"CREATE TABLE {t['name']} (\n{body}\n)"
    if t["ext"]:
        e = t["ext"]
        out += ("\nORGANIZATION EXTERNAL (\n"
                "  TYPE ORACLE_LOADER\n"
                f"  DEFAULT DIRECTORY {e['directory']}\n"
                "  ACCESS PARAMETERS (\n"
                "    RECORDS DELIMITED BY NEWLINE\n"
                "    CHARACTERSET JA16SJIS\n"
                "    BADFILE DIR_CDWH_LOG:'sin_rating.bad'\n"
                "    LOGFILE DIR_CDWH_LOG:'sin_rating.log'\n"
                "    SKIP 1\n"
                "    FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '\"'\n"
                "    MISSING FIELD VALUES ARE NULL\n"
                "  )\n"
                f"  LOCATION ('{e['location']}')\n"
                ")\nREJECT LIMIT 0")
    elif part:
        unit, col = part
        iv = "NUMTODSINTERVAL(1, 'DAY')" if unit == "D" else "NUMTOYMINTERVAL(1, 'MONTH')"
        out += (f"\nPARTITION BY RANGE ({col}) INTERVAL ({iv})\n"
                "(PARTITION P_INIT VALUES LESS THAN (DATE '2020-01-01'))")
    out += ";\n"
    for i, ic in enumerate(t["idx"], start=1):
        out += f"CREATE INDEX IX_{t['name']}_{i:02d} ON {t['name']} ({', '.join(ic)})" + (" LOCAL" if part else "") + ";\n"
    def q(x):
        return x.replace("'", "''")
    if t["ext"]:
        # 外部表には COMMENT を付けられない（ORA-30657）ので、説明は注釈の行で残す
        out = (f"-- {t['name']}: {t['jp']}。{t['desc']}\n"
               + "".join(f"--   {c[0]}: {c[3]}\n" for c in cols) + out)
        return out + "\n"
    out += f"COMMENT ON TABLE {t['name']} IS '{q(t['jp'])}。{q(t['desc'])}';\n"
    for c in cols:
        out += f"COMMENT ON COLUMN {t['name']}.{c[0]} IS '{q(c[3])}';\n"
    return out + "\n"


by_layer = {}
for t in T:
    by_layer.setdefault(t["layer"], []).append(t)
for layer, (fname, title) in LAYER_FILE.items():
    txt = header(fname, title)
    for t in by_layer[layer]:
        txt += table_ddl(t)
    if layer == "CTL":
        txt += ("CREATE SEQUENCE SEQ_CTL_RUN_ID START WITH 1 INCREMENT BY 1 CACHE 100 NOCYCLE;\n"
                "CREATE SEQUENCE SEQ_CTL_LOG_ID START WITH 1 INCREMENT BY 1 CACHE 100 NOCYCLE;\n")
    w(os.path.join(S, "ddl", fname), txt)

w(os.path.join(S, "ddl", "00_directory.sql"), header("00_directory.sql", "ディレクトリ・オブジェクト", "基盤管理者") + """\
-- 受信ファイル（外部表の参照先を含む）
CREATE OR REPLACE DIRECTORY DIR_CDWH_RECV AS '/cdwh/recv';
-- 送信ファイル（ファイル転送で送る前の置き場）
CREATE OR REPLACE DIRECTORY DIR_CDWH_SEND AS '/cdwh/send';
-- ログ
CREATE OR REPLACE DIRECTORY DIR_CDWH_LOG AS '/cdwh/log';
-- 営業推進部との共有フォルダ（ファイルサーバーをマウント）
CREATE OR REPLACE DIRECTORY DIR_CDWH_SHARE AS '/mnt/share/eigyo/cdwh';
GRANT READ ON DIRECTORY DIR_CDWH_RECV TO CDWH;
GRANT READ, WRITE ON DIRECTORY DIR_CDWH_SEND TO CDWH;
GRANT READ, WRITE ON DIRECTORY DIR_CDWH_LOG TO CDWH;
GRANT READ, WRITE ON DIRECTORY DIR_CDWH_SHARE TO CDWH;
""")

w(os.path.join(S, "ddl", "07_view.sql"), header("07_view.sql", "照会用ビュー") + """\
-- 照会用の顧客ビュー（営業店・本部の照会画面から使う）
CREATE OR REPLACE VIEW V_CUSTOMER_MASKED AS
SELECT c.CUST_NO,
       c.CUST_KBN,
       SUBSTR(c.CUST_NAME_KANA, 1, 1) || '＊＊＊' AS CUST_NAME_MASKED,
       c.BIRTH_DATE,
       c.GENDER_CD,
       c.INDUSTRY_CD,
       c.MAIN_BRANCH_CD,
       ct.ZIP_CD,
       ct.PREFECTURE_CD,
       ct.TEL_NO,
       ct.MOBILE_NO
  FROM DWH_CUSTOMER c
  LEFT JOIN DWH_CUSTOMER_CONTACT ct
    ON ct.CUST_NO = c.CUST_NO
   AND ct.ADDR_SEQ = 1
 WHERE c.CURRENT_FLG = '1';
COMMENT ON TABLE V_CUSTOMER_MASKED IS '照会用顧客（氏名をマスク）';
--
-- 実行中の貸出と当日残高
CREATE OR REPLACE VIEW V_LOAN_CURRENT AS
SELECT l.LOAN_NO,
       l.CUST_NO,
       l.BRANCH_CD,
       br.BRANCH_NAME,
       l.PRODUCT_CD,
       pr.PRODUCT_NAME,
       l.CONTRACT_DATE,
       l.MATURITY_DATE,
       l.CONTRACT_AMT,
       l.RATE,
       b.BASE_DATE,
       b.PRINCIPAL_BAL,
       b.ACCRUED_INT,
       b.NEXT_DUE_DATE
  FROM DWH_LOAN_CONTRACT l
  JOIN MST_BRANCH br
    ON br.BRANCH_CD = l.BRANCH_CD
  JOIN MST_PRODUCT pr
    ON pr.PRODUCT_CD = l.PRODUCT_CD
  JOIN CTL_PROC_DATE d
    ON d.SYSTEM_ID = 'CDWH'
  LEFT JOIN DWH_LOAN_BALANCE_DAILY b
    ON b.LOAN_NO = l.LOAN_NO
   AND b.BASE_DATE = d.PROC_DATE
 WHERE l.STATUS_CD = '10';
COMMENT ON TABLE V_LOAN_CURRENT IS '実行中の貸出と当日残高';
--
-- 当日の延滞状況（区分名つき）
CREATE OR REPLACE VIEW V_DELINQ_CURRENT AS
SELECT dl.BASE_DATE,
       dl.LOAN_NO,
       dl.CUST_NO,
       dl.BRANCH_CD,
       br.BRANCH_NAME,
       dl.PRODUCT_CD,
       dl.OLDEST_DUE_DATE,
       dl.DELINQ_DAYS,
       dl.DELINQ_CLASS,
       dc.CLASS_NAME AS DELINQ_CLASS_NAME,
       dl.UNPAID_PRINCIPAL,
       dl.UNPAID_INTEREST,
       dl.DELINQ_3M_FLG
  FROM DWH_DELINQUENCY_DAILY dl
  JOIN CTL_PROC_DATE d
    ON d.SYSTEM_ID = 'CDWH'
   AND dl.BASE_DATE = d.PROC_DATE
  JOIN MST_DELINQ_CLASS dc
    ON dc.DELINQ_CLASS = dl.DELINQ_CLASS
  JOIN MST_BRANCH br
    ON br.BRANCH_CD = dl.BRANCH_CD;
COMMENT ON TABLE V_DELINQ_CURRENT IS '当日の延滞状況';
""")

g = header("08_grant.sql", "権限付与（システム権限を含む）", "基盤管理者")
g += "-- 照会ロール（営業店・本部の照会画面）\n"
for v in ["V_CUSTOMER_MASKED", "V_LOAN_CURRENT", "V_DELINQ_CURRENT"]:
    g += f"GRANT SELECT ON CDWH.{v} TO ROLE_CDWH_REF;\n"
g += "-- 共通参照\n"
for v in ["MST_BRANCH", "MST_PRODUCT", "MST_CODE", "MST_CALENDAR", "DWH_CUSTOMER_CONTACT"]:
    g += f"GRANT SELECT ON CDWH.{v} TO PUBLIC;\n"
g += "-- 分析ロール\n"
for v in ["MRT_DELINQ_SUMMARY_D", "MRT_DELINQ_SUMMARY_M", "MRT_LOAN_PORTFOLIO_M", "MRT_OBLIGOR_MIGRATION_M",
          "MRT_INDUSTRY_EXPOSURE_M", "MRT_LARGE_EXPOSURE_M", "MRT_BRANCH_KPI_M", "MRT_CUSTOMER_MSK"]:
    g += f"GRANT SELECT ON CDWH.{v} TO ROLE_CDWH_ANALYST;\n"
g += "GRANT SELECT ON CDWH.MST_INDUSTRY TO ROLE_CDWH_ANALYST;\n"
g += "GRANT SELECT ON CDWH.MST_OBLIGOR_CLASS TO ROLE_CDWH_ANALYST;\n"
g += "GRANT SELECT ANY TABLE TO ROLE_CDWH_ANALYST;\n"
g += "-- 帳票ロール（本部の帳票画面）\n"
for t in by_layer["RPT"]:
    g += f"GRANT SELECT ON CDWH.{t['name']} TO ROLE_CDWH_REPORT;\n"
g += "-- 運用ロール（運用担当・運用委託先）\n"
for v in ["CTL_JOB_RUN", "CTL_ERROR_LOG", "CTL_FILE_RECV", "CTL_FILE_SEND"]:
    g += f"GRANT SELECT ON CDWH.{v} TO ROLE_CDWH_OPS;\n"
g += "GRANT SELECT, UPDATE ON CDWH.CTL_PROC_DATE TO ROLE_CDWH_OPS;\n"
g += "GRANT SELECT, INSERT, UPDATE ON CDWH.CTL_PARAM TO ROLE_CDWH_OPS;\n"
w(os.path.join(S, "ddl", "08_grant.sql"), g)

w(os.path.join(S, "ddl", "install.sql"), """\
-- CDWH で接続して流す（00_directory.sql と 08_grant.sql は基盤管理者が別に流す）
SET DEFINE OFF
SET ECHO ON
ALTER SESSION SET NLS_LENGTH_SEMANTICS = CHAR;
WHENEVER SQLERROR EXIT SQL.SQLCODE
@@01_mst.sql
@@02_ctl.sql
@@03_stg.sql
@@04_dwh.sql
@@05_mrt.sql
@@06_rpt.sql
@@07_view.sql
""")

# ------------------------------------------------------------------ ジョブネット（JP1/AJS3 のユニット定義）
CYC = {"DAILY:BIZ": "日次（運用日。土日・休業日は実行しない）",
       "MONTHLY:BY_COMMAND": "月次（月末営業日。月末判定のジョブが ajsentry で即時実行登録）",
       "MONTHLY:AFTER": "月次（同じルートジョブネットの先行の終了後）",
       "MONTHLY:BIZ3": "月次（毎月第3運用日）",
       "MONTHLY:BIZ5": "月次（毎月第5運用日）"}
pid2file = {p["id"]: p["file"] for p in P}
GROUP = "CDWH"
OWNER = "cdwhadm"          # ユニットの所有者（JP1 ユーザー）
AGENT = "cdwh-bat01"       # 実行エージェント
RUNUSER = "cdwhbat"        # ジョブを実行する OS ユーザー
ROOT_OF = {j["id"]: j["root"] for j in JN}
JN_BY = {j["id"]: j for j in JN}
ROOT_BY = {r["name"]: r for r in ROOTS}


def sc_prm(prog, arg):
    """スクリプトファイル名とパラメーター"""
    if prog.startswith("SH_"):
        return "/cdwh/bin/" + os.path.basename(pid2file[prog]), arg
    return "/cdwh/bin/run_plsql.sh", prog + (" " + arg if arg else "")


def etm_of(prog):
    return 200 if prog == "SH_RECV_WAIT" else 120


def levels(items, after_of):
    """関連線の段（左から何列目か）と、同じ段での行"""
    lv = {}
    for k in items:
        def f(x):
            if x not in lv:
                pre = [y for y in after_of(x) if y in items]
                lv[x] = 0 if not pre else 1 + max(f(y) for y in pre)
            return lv[x]
        f(k)
    pos, rows = {}, {}
    for k in items:
        x = lv[k]
        pos[k] = (x, rows.get(x, 0))
        rows[x] = rows.get(x, 0) + 1
    return pos


def hv(x, y):
    return f"+{80 + 160 * x} +{48 + 96 * y}"


def unit_head(name, ind):
    return f"{ind}unit={name},,{OWNER},;\n{ind}{{\n"


def job_unit(jid, name, prog, arg, ind):
    sc, prm = sc_prm(prog, arg)
    t = unit_head(jid, ind)
    i2 = ind + "\t"
    t += f"{i2}ty=j;\n{i2}cm=\"{name}\";\n{i2}sc=\"{sc}\";\n"
    if prm:
        t += f"{i2}prm=\"{prm}\";\n"
    t += f"{i2}env=\"JOB_ID={jid}\";\n{i2}etm={etm_of(prog)};\n{i2}un=\"{RUNUSER}\";\n"
    t += f"{i2}jd=cod;\n{i2}wth=0;\n{i2}tho=4;\n{ind}}}\n"
    return t


def recovery_unit(jnid, ind):
    t = unit_head("R_" + jnid, ind)
    i2 = ind + "\t"
    t += (f"{i2}ty=rj;\n{i2}cm=\"異常通知\";\n{i2}sc=\"/cdwh/bin/{os.path.basename(pid2file['SH_NOTIFY'])}\";\n"
          f"{i2}prm=\"{jnid}\";\n{i2}un=\"{RUNUSER}\";\n{ind}}}\n")
    return t


def nested_unit(j, root, first_in_root, ind):
    jobs = j["jobs"]
    ids = [x[0] for x in jobs]
    aft = {x[0]: x[4] for x in jobs}
    pos = levels(ids, lambda k: aft[k])
    i2 = ind + "\t"
    t = unit_head(j["id"], ind)
    t += f"{i2}ty=n;\n{i2}cm=\"{j['name']}\";\n"
    for jid in ids:
        t += f"{i2}el={jid},j,{hv(*pos[jid])};\n"
    # ルートの先頭でなく、起動が時刻のものは自分のスケジュールを持つ（上位のルール 1 にリンク）
    if j["start"] not in ("-",) and not first_in_root:
        nz = root["nested"]
        d = dict(nz)
        t += f"{i2}sd={d['sd']};\n{i2}st=1,{j['start']};\n{i2}ln=1,1;\n{i2}cy={d['cy']};\n"
        if "sh" in d:
            t += f"{i2}sh={d['sh']};\n"
        t += f"{i2}de=n;\n"
    for jid in ids:
        for pre in aft[jid]:
            t += f"{i2}ar=(f={pre},t={jid});\n"
    for pre in j["after"]:
        if ROOT_OF[pre] != j["root"]:
            t += f"{i2}eun=/{GROUP}/{ROOT_OF[pre]}/{pre};\n"
    for (jid, name, prog, arg, after) in jobs:
        t += job_unit(jid, name, prog, arg, i2)
    t += f"{ind}}}\n"
    return t


def root_text(root):
    members = [j for j in JN if j["root"] == root["name"]]
    mids = [j["id"] for j in members]
    pos = levels(mids, lambda k: JN_BY[k]["after"])
    t = ("/* JP1/AJS3 ユニット定義（ajsprint で出力した控え） */\n"
         f"/* ルートジョブネット /{GROUP}/{root['name']}  {root['cm']} */\n")
    t += unit_head(root["name"], "")
    i1 = "\t"
    t += f"{i1}ty=n;\n{i1}cm=\"{root['cm']}\";\n"
    for k in mids:
        t += f"{i1}el={k},n,{hv(*pos[k])};\n"
    for k in mids:
        x, y = pos[k]
        t += f"{i1}el=R_{k},rj,{hv(x, y + 4)};\n"
    for (k, v) in root["sched"]:
        t += f"{i1}{k}={v};\n"
    t += f"{i1}rg={root['rg']};\n{i1}ex=\"{AGENT}\";\n"
    for k in mids:
        for pre in JN_BY[k]["after"]:
            if ROOT_OF[pre] == root["name"]:
                t += f"{i1}ar=(f={pre},t={k});\n"
    for k in mids:
        t += f"{i1}ar=(f={k},t=R_{k});\n"
    for n, j in enumerate(members):
        t += nested_unit(j, root, n == 0, i1)
    for k in mids:
        t += recovery_unit(k, i1)
    t += "}\n"
    return t


jobs_dir = os.path.join(S, "jobs")
os.makedirs(jobs_dir, exist_ok=True)
for f in os.listdir(jobs_dir):
    os.remove(os.path.join(jobs_dir, f))
w(os.path.join(jobs_dir, "00_cdwh_group.ajs"),
  "/* JP1/AJS3 ユニット定義（ajsprint で出力した控え） */\n"
  f"/* ジョブグループ /{GROUP}  ルートジョブネットはこの下に定義する */\n"
  + unit_head(GROUP, "")
  + "\tty=g;\n\tcm=\"情報系DWH 融資・延滞管理と当局向け報告\";\n\tcl=sa;\n\tcl=su;\n\tstt=06:00;\n}\n")
for r in ROOTS:
    w(os.path.join(jobs_dir, r["file"]), root_text(r))

# ------------------------------------------------------------------ ファイル転送（HULFT の管理情報のパラメーターファイル）
HULHDR = ("# HULFT8 for UNIX/Linux 管理情報（{0}）\n"
          "# 管理情報バッチ登録コマンドで登録する: utliupdt -f /cdwh/hulft/{1} -r\n")
KEYNOTE = "# 暗号キー（PASSWORD）は鍵管理担当が保管し、登録の手順で @KEY_<ファイルID>@ を実際のキーに置き換える\n"
rcv = [x for x in XF if x["dir"] == "受信"]
snd = [x for x in XF if x["dir"] == "送信"]
JOBID = {x["id"]: "J" + x["id"] for x in rcv}

t = HULHDR.format("集信管理情報", "hulft_rcv.prm") + KEYNOTE
for x in rcv:
    t += (f"\nRCVFILE={x['id']}\nFILENAME=/cdwh/recv/{x['rdir']}/{x['fname']}\nOWNER={RUNUSER}\nGROUP=cdwh\nPERM=640\n"
          f"TRANSMODE={x['mode']}\nABNORMAL=DELETE\nRCVTYPE=S\nGENCTL=NO\nJOBID={JOBID[x['id']]}\nGRPID={x['grp']}\n")
    if x["enc"] == "あり":
        t += f"PASSWORD=@KEY_{x['id']}@\n"
    t += f"JOBWAIT=T\nCOMMENT={x['peer']} {x['fname'].rsplit('.', 1)[0]}（{x['cycle']}）\nEND\n"
w(os.path.join(S, "transfer", "hulft_rcv.prm"), t)

t = HULHDR.format("配信管理情報", "hulft_snd.prm") + KEYNOTE
t += ("# 送るファイルは日付つきのため、send_file.sh が utlsend の -file で実際のファイル名を渡す\n"
      "# （システム動作環境設定の動的パラメータ指定 dynparam=1）\n")
for x in snd:
    t += (f"\nSNDFILE={x['id']}\nFILENAME=/cdwh/send/{x['fname']}\nCOMP=3\nTRANSTYPE=TEXT\nKJCHNGE=N\nCLEAR=K\n"
          f"GRPID={x['grp']}\n")
    if x["enc"] == "あり":
        t += f"PASSWORD=@KEY_{x['id']}@\n"
    t += f"COMMENT={x['peer']} {x['fname'].rsplit('.', 1)[0]}（{x['cycle']}）\nEND\n"
w(os.path.join(S, "transfer", "hulft_snd.prm"), t)

t = HULHDR.format("ジョブ起動情報", "hulft_job.prm")
t += "# 集信の正常終了後に受信完了フラグ（.end）を作る。recv_wait.sh がフラグの数を数えて受信完了を判断する\n"
for x in rcv:
    base = x["fname"].rsplit(".", 1)[0]
    t += (f"\nJOB={JOBID[x['id']]}\nCOMMENT={x['id']} 集信後 受信完了フラグ\nJOB DEF\n"
          f" /bin/touch /cdwh/recv/{x['rdir']}/{base}.end\nDEFEND\nEND\n")
w(os.path.join(S, "transfer", "hulft_job.prm"), t)

hosts = list(dict.fromkeys((x["host"], x["peer"], x["dir"]) for x in XF))
t = HULHDR.format("詳細ホスト情報・転送グループ情報", "hulft_host.prm")
t += "# 詳細ホスト情報\n"
for (h, peer, d) in hosts:
    t += (f"\nHOST={h}\nHOSTTYPE=UNIX\nKCODETYPE={'SHIFT-JIS' if d == '受信' else 'UTF-8'}\nJISYEAR=83\nCONNECTTYPE=LAN\n"
          f"RCVPORT=30000\nREQPORT=31000\nCOMMENT={peer}（{'配信元' if d == '受信' else '配信先'}）\nEND\n")
t += "\n# 転送グループ情報\n"
for g in dict.fromkeys((x["grp"], x["host"], x["peer"]) for x in XF):
    t += f"\nGRP={g[0]}\nCOMMENT={g[2]} {g[1]}\nSERVER DEF\n {g[1]}\nDEFEND\nEND\n"
w(os.path.join(S, "transfer", "hulft_host.prm"), t)
for f in os.listdir(os.path.join(S, "transfer")):
    if not f.endswith(".prm"):
        os.remove(os.path.join(S, "transfer", f))

# ------------------------------------------------------------------ answer_key CSV
wcsv(os.path.join(A, "tables.csv"), ["table_name", "layer", "日本語名", "行数の目安", "個人情報の有無", "説明"],
     [[t["name"], t["layer"], t["jp"], t["rows"], t["pii"], t["desc"]] for t in T])
wcsv(os.path.join(A, "programs.csv"), ["program_id", "種類", "ファイル名", "日本語名", "周期", "説明"],
     [[p["id"], p["kind"], p["file"], p["jp"], p["cycle"], p["desc"]] for p in P])
lt = []
for p in P:
    for r in p["R"]:
        lt.append([p["id"], r, "R"])
    for r in p["W"]:
        lt.append([p["id"], r, "W"])
wcsv(os.path.join(A, "lineage_table.csv"), ["program_id", "table_name", "direction"], lt)
wcsv(os.path.join(A, "lineage_column.csv"), ["target_table", "target_column", "経由するプログラムの順", "元の表.列", "計算の要約"],
     [list(c) for c in CL])
jr = []
for j in JN:
    for (jid, name, prog, arg, after) in j["jobs"]:
        pre = ";".join(after) if after else (";".join(j["after"]) if j["after"] else "")
        jr.append([j["id"], jid, prog, pre, CYC[j["cycle"]],
                   (j["start"] if not after else "先行終了後"),
                   f"/{GROUP}/{j['root']}/{j['id']}/{jid}",
                   ("" if after else ";".join(j["cal_after"]))])
wcsv(os.path.join(A, "jobs.csv"), ["jobnet", "job", "呼ぶシェルまたは program_id", "先行ジョブ", "周期", "起動時刻",
                                   "ユニット完全名", "暦の上で先に終わる前提（定義には無い）"], jr)
wcsv(os.path.join(A, "transfers.csv"), ["transfer_id", "向き", "相手", "ファイル名", "入る表または出すプログラム", "個人情報の有無", "暗号化の有無",
                                        "相手ホスト", "実際のファイル名", "登録モード（集信）", "転送グループID"],
     [[x["id"], x["dir"], x["peer"], x["fname"], x["target"], x["pii"], x["enc"], x["host"], x["actual"], x["mode"], x["grp"]]
      for x in XF])
wcsv(os.path.join(A, "defects.csv"), ["defect_id", "種類", "重さ", "ファイル", "場所", "何が起きるか", "正しくはどうあるべきか"],
     [list(d) for d in DEF])

# ------------------------------------------------------------------ program_specs.md
callers = {}
for j in JN:
    for (jid, name, prog, arg, after) in j["jobs"]:
        callers.setdefault(prog, []).append(f"{j['id']}/{jid}" + (f"（引数 {arg}）" if arg else ""))
extra_callers = {"PKG_CTL_COMMON": "全 PL/SQL プログラムから呼ばれる",
                 "PKG_PARTITION_UTIL": "PRC_DWH_LOAN_BALANCE ほか、PRC_PURGE_HISTORY から呼ばれる",
                 "PRC_SET_PROC_DATE": "SH_DAY_START から run_plsql.sh 経由で呼ばれる",
                 "PRC_STG_SIN_RATING_LOAD": "SH_LOAD_SIN から run_plsql.sh 経由で呼ばれる",
                 "SH_NOTIFY": "全ネストジョブネットのリカバリージョブ（R_<ジョブネットID>）から呼ばれる"}
defect_of = {}
for d in DEF:
    defect_of.setdefault(d[3], []).append(d[0])

md = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "specs_head.md"), encoding="utf-8").read()
groups = [("共通部品", lambda p: p["id"] in ("PKG_CTL_COMMON", "PKG_PARTITION_UTIL", "PRC_SET_PROC_DATE", "PKG_FILE_RECV_CHECK", "PRC_STG_SIN_RATING_LOAD")),
          ("DWH 統合", lambda p: p["id"].startswith(("PKG_DWH", "PRC_DWH"))),
          ("延滞・債務者区分・月末", lambda p: p["id"] in ("PKG_DELINQ_CALC", "PRC_DELINQ_HISTORY", "PKG_OBLIGOR_RATING", "PRC_LOAN_MONTH_END", "PRC_COLLATERAL_ALLOC")),
          ("集計（MRT）", lambda p: "_MRT_" in p["id"]),
          ("帳票・当局向け報告（RPT）・書き出し・削除", lambda p: "_RPT_" in p["id"] or p["id"] in ("PKG_FILE_EXPORT", "PRC_PURGE_HISTORY")),
          ("シェル", lambda p: p["kind"] == "shell")]
done = set()
for gname, fn in groups:
    md += f"\n## {gname}\n"
    for p in P:
        if p["id"] in done or not fn(p):
            continue
        done.add(p["id"])
        md += f"\n### {p['id']}  {p['jp']}\n\n"
        md += "| 項目 | 内容 |\n|---|---|\n"
        md += f"| 種類 | {p['kind']} |\n| ファイル | `{p['file']}` |\n| 周期 | {p['cycle']} |\n"
        cl = callers.get(p["id"])
        md += f"| 呼び出し | {'、'.join(cl) if cl else extra_callers.get(p['id'], '-')} |\n"
        ds = defect_of.get(p["file"], [])
        md += f"| 仕込む問題 | {'、'.join(ds) if ds else 'なし'} |\n\n"
        md += f"{p['desc']}\n\n"
        md += f"**入力（読む表）**: {'、'.join('`'+r+'`' for r in p['R']) if p['R'] else 'なし'}  \n"
        md += f"**出力（書く表）**: {'、'.join('`'+r+'`' for r in p['W']) if p['W'] else 'なし'}\n\n"
        md += p["body"] + "\n"
assert done == {p["id"] for p in P}, set(p["id"] for p in P) - done
w(os.path.join(A, "program_specs.md"), md)

# ------------------------------------------------------------------ README
w(os.path.join(S, "README.md"), open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "readme.md"), encoding="utf-8").read())
print("tables", len(T), "programs", len(P), "plsql", sum(p["kind"] != "shell" for p in P),
      "shell", sum(p["kind"] == "shell" for p in P), "jobnets", len(JN),
      "jobs", sum(len(j["jobs"]) for j in JN), "transfers", len(XF), "defects", len(DEF), "col-lineage", len(CL))
