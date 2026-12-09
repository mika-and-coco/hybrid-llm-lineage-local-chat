# -*- coding: utf-8 -*-
import csv
import glob
import os
import re
import sys

ROOT = sys.argv[1]
S = os.path.join(ROOT, "sample")
A = os.path.join(ROOT, "answer_key")
errs = []


def err(m):
    errs.append(m)


def rcsv(name):
    p = os.path.join(A, name)
    b = open(p, "rb").read()
    if b.startswith(b"\xef\xbb\xbf"):
        err(f"BOM: {name}")
    return list(csv.DictReader(open(p, encoding="utf-8", newline="")))


tables = rcsv("tables.csv")
progs = rcsv("programs.csv")
lt = rcsv("lineage_table.csv")
lc = rcsv("lineage_column.csv")
jobs = rcsv("jobs.csv")
xfs = rcsv("transfers.csv")
defs = rcsv("defects.csv")
tset = {t["table_name"] for t in tables}
pset = {p["program_id"] for p in progs}
pfile = {p["file"] if "file" in p else p["ファイル名"] for p in progs}

# ---- DDL を読む
ddl = {}
for f in sorted(glob.glob(os.path.join(S, "ddl", "*.sql"))):
    ddl[os.path.basename(f)] = open(f, encoding="utf-8").read()
alltxt = "\n".join(ddl.values())
ddl_tables = {}
for m in re.finditer(r"CREATE TABLE (\w+) \((.*?)\n\)", alltxt, re.S):
    cols = set()
    for line in m.group(2).splitlines():
        line = line.strip()
        if line and not line.startswith("CONSTRAINT"):
            cols.add(line.split()[0])
    ddl_tables[m.group(1)] = cols
views = set(re.findall(r"CREATE OR REPLACE VIEW (\w+)", alltxt))
dirs = set(re.findall(r"CREATE OR REPLACE DIRECTORY (\w+)", alltxt))
seqs = set(re.findall(r"CREATE SEQUENCE (\w+)", alltxt))
objs = set(ddl_tables) | views

if set(ddl_tables) != tset:
    err(f"tables.csv と DDL の表が違う: {set(ddl_tables) ^ tset}")
for rt in re.findall(r"REFERENCES (\w+)", alltxt):
    if rt not in ddl_tables:
        err(f"FK の参照先なし {rt}")
for t in re.findall(r"CREATE INDEX \w+ ON (\w+)", alltxt):
    if t not in ddl_tables:
        err(f"索引の表なし {t}")
for t in re.findall(r"COMMENT ON (?:TABLE|COLUMN) (\w+)", alltxt):
    if t not in objs:
        err(f"COMMENT の対象なし {t}")
for t, c in re.findall(r"COMMENT ON COLUMN (\w+)\.(\w+)", alltxt):
    if t in ddl_tables and c not in ddl_tables[t]:
        err(f"COMMENT の列なし {t}.{c}")
for t in re.findall(r"GRANT [\w ,]+ ON CDWH\.(\w+)", alltxt):
    if t not in objs:
        err(f"GRANT の対象なし {t}")
for d in re.findall(r"(DIR_\w+)", alltxt):
    if d not in dirs:
        err(f"ディレクトリ未定義 {d}")
# ビューが見る表と列
vtxt = ddl["07_view.sql"]
for m in re.finditer(r"CREATE OR REPLACE VIEW (\w+) AS(.*?);", vtxt, re.S):
    body = m.group(2)
    alias = {}
    for t, a in re.findall(r"(?:FROM|JOIN) (\w+) (\w+)", body):
        if t not in objs:
            err(f"ビュー {m.group(1)} の表なし {t}")
        alias[a] = t
    for a, c in re.findall(r"\b(\w+)\.(\w+)\b", body):
        if a in alias and c not in ddl_tables.get(alias[a], set()):
            err(f"ビュー {m.group(1)} の列なし {alias[a]}.{c}")
# SQL*Plus の形
for f, txt in ddl.items():
    for i, line in enumerate(txt.splitlines(), 1):
        if re.search(r";\s*--", line):
            err(f"{f}:{i} セミコロンの後ろに注釈")
    for stmt in re.split(r";\s*\n", txt):
        s = stmt.strip("\n")
        lines = s.splitlines()
        # 文の途中の空行（注釈と SET の後の空行は除く）
        start = next((k for k, l in enumerate(lines) if re.match(r"\s*(CREATE|COMMENT|GRANT|ALTER)", l)), None)
        if start is not None and any(not l.strip() for l in lines[start:]):
            err(f"{f}: 文の途中に空行: {lines[start][:50]}")
    if "&" in txt:
        err(f"{f}: & がある")

# ---- lineage_table
for r in lt:
    if r["program_id"] not in pset:
        err(f"lineage_table のプログラムなし {r['program_id']}")
    if r["table_name"] not in tset:
        err(f"lineage_table の表なし {r['table_name']}")
    if r["direction"] not in ("R", "W"):
        err(f"direction {r}")
# ---- lineage_column
for r in lc:
    if r["target_table"] not in tset or r["target_column"] not in ddl_tables.get(r["target_table"], set()):
        err(f"lineage_column の先なし {r['target_table']}.{r['target_column']}")
    for p in r["経由するプログラムの順"].split(">"):
        if p not in pset:
            err(f"lineage_column のプログラムなし {p}")
    for tc in r["元の表.列"].split(";"):
        t, c = tc.split(".")
        if c not in ddl_tables.get(t, set()):
            err(f"lineage_column の元なし {tc}")
# ---- jobs（JP1/AJS3 のユニット定義を読む）
# マニュアルで形式を確かめたパラメーターだけを許す（出典は src/gen/jp1_refs.md）
JP1_OK = {
    "g": {"ty", "cm", "cl", "stt"},
    "n": {"ty", "cm", "el", "sd", "st", "ln", "cy", "sh", "rg", "de", "ex", "ar", "eun"},
    "j": {"ty", "cm", "sc", "prm", "env", "etm", "un", "jd", "wth", "tho"},
    "rj": {"ty", "cm", "sc", "prm", "un"},
}


def b30(x):
    return len(x.encode("utf-8")) <= 30


def parse_ajs(fname, txt):
    """ユニット定義を木にする。unit = dict(name, params[(k,v)], children[], path)"""
    roots, stack, pending = [], [], None
    for i, raw in enumerate(txt.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if "/*" in line or "*/" in line:
            if not (line.startswith("/*") and line.endswith("*/")) or line.count("/*") != 1:
                err(f"{fname}:{i} 注釈がパラメーターと同じ行、または入れ子")
            continue
        m = re.fullmatch(r"unit=([^,;]+),([0-7]{4})?,([^,;]*),([^,;]*);", line)
        if m:
            if pending:
                err(f"{fname}:{i} unit の後に {{ が無い")
            u = dict(name=m.group(1), params=[], children=[], line=i)
            if not b30(u["name"]):
                err(f"{fname}:{i} ユニット名が 30 バイトを超える {u['name']}")
            if stack:
                stack[-1]["children"].append(u)
            else:
                roots.append(u)
            pending = u
            continue
        if line == "{":
            if not pending:
                err(f"{fname}:{i} 対応する unit の無い {{")
                continue
            stack.append(pending)
            pending = None
            continue
        if line == "}":
            if not stack:
                err(f"{fname}:{i} 対応の無い }}")
            else:
                stack.pop()
            continue
        m = re.fullmatch(r"([a-z]+)=(.*);", line)
        if not m or not stack:
            err(f"{fname}:{i} 読めない行: {line[:60]}")
            continue
        cur = stack[-1]
        if cur["children"]:
            err(f"{fname}:{i} 下位ユニットの後に定義パラメーター {line[:40]}")
        cur["params"].append((m.group(1), m.group(2)))
    if stack or pending:
        err(f"{fname}: 波かっこが閉じていない")
    return roots


def pv(u, k):
    return [v for (kk, v) in u["params"] if kk == k]


def walk(u, path, out):
    u["path"] = path + "/" + u["name"]
    out[u["path"]] = u
    for c in u["children"]:
        walk(c, u["path"], out)


ajs = {os.path.basename(f): open(f, encoding="utf-8").read() for f in sorted(glob.glob(os.path.join(S, "jobs", "*")))}
units = {}
group = None
for f, txt in ajs.items():
    if not f.endswith(".ajs"):
        err(f"jobs に JP1 のユニット定義以外のファイル {f}")
        continue
    if "\r" in txt or txt.startswith("\ufeff"):
        err(f"{f}: CR または BOM")
    for r in parse_ajs(f, txt):
        r["file"] = f
        ty = (pv(r, "ty") or [""])[0]
        if ty == "g":
            group = r
            walk(r, "", units)
        else:
            walk(r, "/CDWH", units)
for path, u in units.items():
    if not u["params"] or u["params"][0][0] != "ty":
        err(f"{path}: 先頭が ty でない")
        continue
    ty = u["params"][0][1]
    if ty not in JP1_OK:
        err(f"{path}: 使わない種別 ty={ty}")
        continue
    for (k, v) in u["params"]:
        if k not in JP1_OK[ty]:
            err(f"{path}: 出典を確かめていないパラメーター {k}（ty={ty}）")
    for c in pv(u, "cm"):
        if len(c.strip('"').encode("utf-8")) > 80:
            err(f"{path}: cm が 80 バイトを超える")
    # el と下位ユニット
    els = {}
    for e in pv(u, "el"):
        m = re.fullmatch(r"([^,]+),([a-z]+),\+(\d+) \+(\d+)", e)
        if not m:
            err(f"{path}: el の形 {e}")
            continue
        els[m.group(1)] = m.group(2)
        h, v = int(m.group(3)), int(m.group(4))
        if (h - 80) % 160 or (v - 48) % 96 or not (0 <= (h - 80) // 160 < 10 and 0 <= (v - 48) // 96 < 8):
            err(f"{path}: el の位置が式に合わないか 10×8 の外 {e}")
    kids = {c["name"]: c["params"][0][1] for c in u["children"]}
    if ty != "g" and els != kids:
        err(f"{path}: el と下位ユニットが一致しない {set(els.items()) ^ set(kids.items())}")
    for a_ in pv(u, "ar"):
        m = re.fullmatch(r"\(f=([^,]+),t=([^,)]+)\)", a_)
        if not m or m.group(1) not in kids or m.group(2) not in kids:
            err(f"{path}: ar の f/t が同じ階層に無い {a_}")
    for e in pv(u, "eun"):
        if e not in units:
            err(f"{path}: eun の対象が無い {e}")
    if ty == "j":
        envs = pv(u, "env")
        if envs != [f'"JOB_ID={u["name"]}"']:
            err(f"{path}: env の JOB_ID がジョブ名と違う {envs}")
if group is None or group["path"] != "/CDWH":
    err("ジョブグループ /CDWH が無い")

# 定義から取り出したジョブとその先行
jp1_jobs = {}
for path, u in units.items():
    if u["params"][0][1] != "j":
        continue
    parent = units[path.rsplit("/", 1)[0]]
    root = units[parent["path"].rsplit("/", 1)[0]]
    sc = pv(u, "sc")[0].strip('"')
    prm = (pv(u, "prm") or ['""'])[0].strip('"')
    pre = [re.match(r"\(f=([^,]+),", x).group(1) for x in pv(parent, "ar") if x.endswith(f",t={u['name']})")]
    if not pre:
        pre = [re.match(r"\(f=([^,]+),", x).group(1) for x in pv(root, "ar") if x.endswith(f",t={parent['name']})")]
        pre += [e.rsplit("/", 1)[1] for e in pv(parent, "eun")]
    jp1_jobs[u["name"]] = dict(path=path, jobnet=parent["name"], sc=sc, prm=prm, pre=set(pre),
                               start=(pv(parent, "st") or pv(root, "st") or [""])[0])
# リカバリージョブ: ネストジョブネットごとに 1 つ、関連線つき
for path, u in units.items():
    if u["params"][0][1] == "n" and path.count("/") == 3:
        par = units[path.rsplit("/", 1)[0]]
        if f"(f={u['name']},t=R_{u['name']})" not in pv(par, "ar"):
            err(f"{path}: リカバリージョブの関連線が無い")
jn_ids = {v["jobnet"] for v in jp1_jobs.values()}
job_ids = set(jp1_jobs)
pf = {p["program_id"]: p["ファイル名"] for p in progs}
if len(jobs) != len(jp1_jobs):
    err(f"jobs.csv の行数 {len(jobs)} と定義のジョブ数 {len(jp1_jobs)} が違う")
for r in jobs:
    j = jp1_jobs.get(r["job"])
    if not j:
        err(f"jobs のジョブが定義に無い {r['job']}")
        continue
    if j["jobnet"] != r["jobnet"]:
        err(f"ジョブ {r['job']} のジョブネットが違う {j['jobnet']}")
    if j["path"] != r["ユニット完全名"]:
        err(f"ジョブ {r['job']} の完全名が違う {j['path']}")
    prog = r["呼ぶシェルまたは program_id"]
    if prog not in pset:
        err(f"jobs のプログラムなし {prog}")
    elif prog.startswith("SH_"):
        if j["sc"] != "/cdwh/bin/" + os.path.basename(pf[prog]):
            err(f"ジョブ {r['job']} の sc が {pf[prog]} でない: {j['sc']}")
    elif j["sc"] != "/cdwh/bin/run_plsql.sh" or j["prm"].split(" ")[0] != prog:
        err(f"ジョブ {r['job']} が {prog} を呼んでいない: {j['sc']} {j['prm']}")
    want = set(filter(None, r["先行ジョブ"].split(";")))
    if want != j["pre"]:
        err(f"ジョブ {r['job']} の先行が違う 定義 {sorted(j['pre'])} / jobs.csv {sorted(want)}")
    for pre in want:
        if pre not in job_ids and pre not in jn_ids:
            err(f"jobs の先行なし {pre}")
    for pre in filter(None, r["暦の上で先に終わる前提（定義には無い）"].split(";")):
        if pre not in jn_ids:
            err(f"jobs の暦の上の前提なし {pre}")
    if r["起動時刻"] not in ("先行終了後", "-") and not j["start"].endswith(r["起動時刻"]):
        err(f"ジョブ {r['job']} の起動時刻が定義と違う {j['start']} / {r['起動時刻']}")
for name, j in jp1_jobs.items():
    if not j["sc"].startswith("/cdwh/bin/") or not any(p["ファイル名"].endswith("/" + os.path.basename(j["sc"])) for p in progs):
        err(f"ジョブ {name} のシェルが programs.csv にない {j['sc']}")
# ---- transfers（HULFT の管理情報のパラメーターファイルを読む）
HUL_OK = {
    "RCVFILE": {"RCVFILE", "FILENAME", "OWNER", "GROUP", "PERM", "TRANSMODE", "ABNORMAL", "RCVTYPE", "GENCTL",
                "JOBID", "GRPID", "PASSWORD", "JOBWAIT", "COMMENT"},
    "SNDFILE": {"SNDFILE", "FILENAME", "COMP", "TRANSTYPE", "KJCHNGE", "CLEAR", "GRPID", "PASSWORD", "COMMENT"},
    "JOB": {"JOB", "COMMENT", "JOB DEF"},
    "HOST": {"HOST", "HOSTTYPE", "KCODETYPE", "JISYEAR", "CONNECTTYPE", "RCVPORT", "REQPORT", "COMMENT"},
    "GRP": {"GRP", "COMMENT", "SERVER DEF"},
}
hul = {k: {} for k in HUL_OK}
for f in sorted(glob.glob(os.path.join(S, "transfer", "*"))):
    fn = os.path.basename(f)
    if not fn.endswith(".prm"):
        err(f"transfer に HULFT のパラメーターファイル以外 {fn}")
        continue
    cur, lst = None, None
    for i, line in enumerate(open(f, encoding="utf-8").read().splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        if lst is not None:
            if line == "DEFEND":
                lst = None
            else:
                lst.append(line.strip())
            continue
        if line == "END":
            if cur is None:
                err(f"{fn}:{i} END の前に管理情報が無い")
            cur = None
            continue
        if line in ("JOB DEF", "SERVER DEF"):
            cur[line] = lst = []
            continue
        m = re.fullmatch(r"([A-Z0-9]+)=(\S.*)", line)
        if not m:
            err(f"{fn}:{i} 項目=設定値 の形でない（= の前後に空白不可）: {line[:50]}")
            continue
        k, v = m.groups()
        if cur is None:
            if k not in HUL_OK:
                err(f"{fn}:{i} 管理情報の先頭でない {k}")
                continue
            cur = {"_kind": k, "_file": fn}
            if v in hul[k]:
                err(f"{fn}:{i} ID の重複 {v}")
            hul[k][v] = cur
        elif k not in HUL_OK[cur["_kind"]]:
            err(f"{fn}:{i} 出典を確かめていない項目 {k}（{cur['_kind']}）")
        cur[k] = v
    if cur is not None:
        err(f"{fn}: END で閉じていない")
for kind, d in hul.items():
    for k, r in d.items():
        if len(r.get("COMMENT", "").encode("utf-8")) > 60:
            err(f"HULFT {kind}={k} のコメントが 60 バイトを超える")
        if kind in ("RCVFILE", "SNDFILE", "JOB", "GRP") and not re.fullmatch(r"[A-Z0-9]{1,50}", k):
            err(f"HULFT {kind}={k} の ID が英大文字数字 50 バイト以内でない")
for r in xfs:
    kind = "RCVFILE" if r["向き"] == "受信" else "SNDFILE"
    d = hul[kind].get(r["transfer_id"])
    if not d:
        err(f"transfer の定義なし {kind}={r['transfer_id']}")
        continue
    if os.path.basename(d["FILENAME"]) != r["ファイル名"]:
        err(f"{r['transfer_id']} のファイル名が違う {d['FILENAME']}")
    if d.get("GRPID") != r["転送グループID"]:
        err(f"{r['transfer_id']} の転送グループが違う {d.get('GRPID')}")
    g = hul["GRP"].get(d.get("GRPID"), {})
    if g.get("SERVER DEF") != [r["相手ホスト"]]:
        err(f"{r['transfer_id']} の転送グループのホストが違う {g.get('SERVER DEF')}")
    h = hul["HOST"].get(r["相手ホスト"])
    if not h:
        err(f"{r['transfer_id']} の相手ホストが詳細ホスト情報に無い")
    elif not h.get("COMMENT", "").startswith(r["相手"]):
        err(f"{r['transfer_id']} の相手が詳細ホスト情報のコメントと違う")
    if ("PASSWORD" in d) != (r["暗号化の有無"] == "あり"):
        err(f"{r['transfer_id']} の暗号化（PASSWORD の有無）が transfers.csv と違う")
    if kind == "RCVFILE":
        if d.get("TRANSMODE") != r["登録モード（集信）"]:
            err(f"{r['transfer_id']} の登録モードが違う {d.get('TRANSMODE')}")
        if d.get("JOBID") not in hul["JOB"]:
            err(f"{r['transfer_id']} の正常時ジョブID がジョブ起動情報に無い")
    tgt = r["入る表または出すプログラム"]
    if tgt not in tset and tgt not in pset:
        err(f"transfer の表・プログラムなし {tgt}")
if len(xfs) != len(hul["RCVFILE"]) + len(hul["SNDFILE"]):
    err("transfers.csv と HULFT の配信・集信管理情報の件数が違う")
# ジョブ・シェル・仕様から参照されるファイル ID が定義にある
spec_txt = open(os.path.join(A, "program_specs.md"), encoding="utf-8").read()
refs = set(re.findall(r"\bCDWH[RS]\d\d\b", spec_txt))
for f in glob.glob(os.path.join(S, "shell", "**", "*"), recursive=True) + glob.glob(os.path.join(S, "plsql", "*")):
    if os.path.isfile(f):
        refs |= set(re.findall(r"\bCDWH[RS]\d\d\b", open(f, encoding="utf-8", errors="replace").read()))
for ref in sorted(refs):
    if ref not in hul["RCVFILE"] and ref not in hul["SNDFILE"]:
        err(f"参照されるファイル ID が HULFT の定義に無い {ref}")
# ---- defects
for r in defs:
    f = r["ファイル"]
    if f.startswith("sample/plsql/") or f.startswith("sample/shell/"):
        if f not in {p["ファイル名"] for p in progs}:
            err(f"defects の予定ファイルが programs.csv にない {f}")
    elif not os.path.exists(os.path.join(ROOT, f)):
        err(f"defects のファイルなし {f}")
must = {"B05": ("sample/ddl/01_mst.sql", r"PROVISION_RATE\s+NUMBER\(5,2\)"),
        "B08": ("sample/ddl/04_dwh.sql", r"CREATE TABLE DWH_LOAN_CONTRACT \(\n  LOAN_NO\s+VARCHAR2\(14\)\s+NOT NULL,\n  CUST_NO\s+NUMBER\(10\)"),
        "S04": ("sample/ddl/08_grant.sql", r"GRANT SELECT ON CDWH\.DWH_CUSTOMER_CONTACT TO PUBLIC;"),
        "S07": ("sample/ddl/08_grant.sql", r"GRANT SELECT ANY TABLE TO ROLE_CDWH_ANALYST;"),
        "S08": ("sample/ddl/07_view.sql", r"V_CUSTOMER_MASKED AS(?:(?!;).)*c\.BIRTH_DATE(?:(?!;).)*ct\.TEL_NO")}
for k, (f, pat) in must.items():
    if not re.search(pat, open(os.path.join(ROOT, f), encoding="utf-8").read(), re.S):
        err(f"{k} が {f} に入っていない")
if hul["RCVFILE"].get("CDWHR07", {}).get("TRANSMODE") != "MOD":
    err("B09 が hulft_rcv.prm に入っていない")
if "PASSWORD" in hul["SNDFILE"].get("CDWHS02", {"PASSWORD": 1}):
    err("S06 が hulft_snd.prm に入っていない")
m4 = units.get("/CDWH/CDWH_MONTH_RPT/JN_M04_RPT_REG")
rpt = units.get("/CDWH/CDWH_MONTH_RPT")
if not m4 or not rpt or any(x.endswith(",t=JN_M04_RPT_REG)") for x in pv(rpt, "ar")) or pv(m4, "eun") \
        or pv(m4, "st") != ["1,21:00"] or rpt.get("file") != "03_cdwh_month_rpt.ajs":
    err("B10 が 03_cdwh_month_rpt.ajs に入っていない")
# DWH_REPAY_RESULT に主キーなし（B02 の前提）
if re.search(r"CREATE TABLE DWH_REPAY_RESULT \((?:(?!\n\)).)*PRIMARY KEY", alltxt, re.S):
    err("DWH_REPAY_RESULT に主キーがある")
# ---- sample の禁止語
bad = re.compile(r"BUG|バグ|不具合|わざと|仕込|answer_key|defect", re.I)
for f in glob.glob(os.path.join(S, "**", "*"), recursive=True):
    if os.path.isfile(f):
        if bad.search(os.path.basename(f)):
            err(f"禁止語（ファイル名） {f}")
        for i, line in enumerate(open(f, encoding="utf-8"), 1):
            if bad.search(line):
                err(f"禁止語 {f}:{i}: {line.strip()[:60]}")
# 問題の ID らしきものが sample にない
for f in glob.glob(os.path.join(S, "**", "*"), recursive=True):
    if os.path.isfile(f) and re.search(r"\b[BS]0\d\b|\b[BS]10\b", open(f, encoding="utf-8").read()):
        err(f"問題 ID らしき文字列 {f}")
# ---- 件数
n_pl = sum(p["種類"] != "shell" for p in progs)
n_sh = sum(p["種類"] == "shell" for p in progs)
nB = sum(d["defect_id"].startswith("B") for d in defs)
nS = sum(d["defect_id"].startswith("S") for d in defs)
print(f"表 {len(tset)} / PL/SQL {n_pl} / シェル {n_sh} / ジョブネット {len(jn_ids)}（ファイル {len(ajs)}） / ジョブ {len(job_ids)} / 転送 {len(xfs)} / 不具合 {nB} / 情報セキュリティ {nS} / 列リネージ {len(lc)} / ビュー {len(views)} / 順序 {len(seqs)}")
assert 55 <= len(tset) <= 70 and 35 <= n_pl <= 45 and 13 <= n_sh <= 17 and 13 <= len(jn_ids) <= 18
assert 15 <= len(xfs) <= 20 and nB == 10 and nS == 8
# 使われていないプログラム（ジョブからも他から呼ばれないもの）を表示
used = {r["呼ぶシェルまたは program_id"] for r in jobs}
print("ジョブから直接呼ばれないプログラム:", sorted(pset - used))
print("lineage に出ない表:", sorted(tset - {r["table_name"] for r in lt}))
print("エラー", len(errs))
for e in errs:
    print("  ", e)
