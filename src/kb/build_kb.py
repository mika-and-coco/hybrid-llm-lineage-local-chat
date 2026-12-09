"""解析の結果（リネージ CSV・補い・点検・JP1 の機械出力・設計書）から、
SQLite の知識ベース out/kb.sqlite を作る。

- 何度流しても同じものができるように、毎回ファイルを作り直し、行は入力の順に入れる。
- 読むのは runs/analysis の下の決められたファイルだけ。answer_key/・src/gen/・sample/ は読まない。
- 受信ファイル → STG_ の表 のリネージは解析では【不明】なので、ctl_columns.csv で補う。
  補った行は edges.origin に「ctl_columns（機械で補った）」と入れ、mark は「補い」にする。

使い方:
    python -X utf8 src/kb/build_kb.py [--out out/kb.sqlite]
"""
import argparse
import csv
import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AN = os.path.join(ROOT, "runs", "analysis")
LIN = os.path.join(AN, "ai", "CDWH", "lineage")
SUPP = os.path.join(AN, "supp")
SEC = os.path.join(AN, "ai", "seccheck")
JP1 = os.path.join(AN, "mech", "jp1")
DOCS = os.path.join(AN, "ai", "CDWH")

SUPPLEMENT = "ctl_columns（機械で補った）"


def rel(path):
    """根拠に書くための、runs/analysis からの相対パス。"""
    return os.path.relpath(path, AN).replace("\\", "/")


def read_csv(path):
    """CSV を読む。BOM の有無はどちらでもよい。行番号（見出しが 1 行目）を _line に入れる。"""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for i, r in enumerate(rows):
        r["_line"] = i + 2
    return rows


SCHEMA = """
CREATE TABLE datasets(name TEXT PRIMARY KEY, logical_name TEXT, logical_mark TEXT, kind TEXT, role TEXT,
  evidence TEXT, note TEXT, send_id TEXT, send_dest TEXT, recv_id TEXT, recv_from TEXT, src TEXT);
CREATE TABLE columns(dataset TEXT, column TEXT, ordinal INTEGER, data_type TEXT, nullable TEXT, key TEXT,
  logical_name TEXT, logical_mark TEXT, evidence TEXT, src TEXT);
CREATE TABLE processes(name TEXT PRIMARY KEY, kind TEXT, parent TEXT, logical_name TEXT, logical_mark TEXT,
  evidence TEXT, program TEXT, src TEXT);
CREATE TABLE calls(caller TEXT, callee TEXT, note TEXT, evidence TEXT, src TEXT);
CREATE TABLE edges(id INTEGER PRIMARY KEY, edge_id TEXT, target_dataset TEXT, target_column TEXT, source_kind TEXT,
  source_dataset TEXT, source_column TEXT, condition_columns TEXT, process TEXT, program TEXT, transform TEXT,
  mark TEXT, issue TEXT, evidence TEXT, origin TEXT, superseded INTEGER DEFAULT 0, src TEXT);
CREATE TABLE cond_refs(edge INTEGER, dataset TEXT, column TEXT);
CREATE TABLE units(unit TEXT PRIMARY KEY, short TEXT, relpath TEXT, kind TEXT, comment TEXT, sc TEXT, prm TEXT,
  parent TEXT, src TEXT);
CREATE TABLE job_programs(unit TEXT, shell TEXT, params TEXT, program TEXT, how TEXT, src TEXT);
CREATE TABLE unit_order(jobnet TEXT, pred TEXT, succ TEXT, kind TEXT, src TEXT);
CREATE TABLE schedule(unit TEXT, text TEXT, src TEXT);
CREATE TABLE hulft(kind TEXT, id TEXT, filename TEXT, basename TEXT, comment TEXT, grpid TEXT, src TEXT);
CREATE TABLE issues(id TEXT PRIMARY KEY, kind TEXT, content TEXT, items TEXT, evidence TEXT, origin TEXT,
  ask TEXT, src TEXT);
CREATE TABLE findings(id TEXT PRIMARY KEY, face TEXT, aspect TEXT, files TEXT, lines TEXT, target_name TEXT,
  content TEXT, severity TEXT, certainty TEXT, prior TEXT, src TEXT);
CREATE TABLE issue_refs(issue TEXT, ref TEXT);
CREATE TABLE doc_sections(id INTEGER PRIMARY KEY, file TEXT, package TEXT, start_line INTEGER, end_line INTEGER,
  heading TEXT, text TEXT);
CREATE TABLE doc_targets(package TEXT, program TEXT);
CREATE TABLE names(name TEXT, kind TEXT, label TEXT, ref TEXT);
CREATE INDEX ix_edges_t ON edges(target_dataset, target_column);
CREATE INDEX ix_edges_s ON edges(source_dataset, source_column);
CREATE INDEX ix_edges_p ON edges(program);
CREATE INDEX ix_cond ON cond_refs(dataset, column);
CREATE INDEX ix_names ON names(name);
"""


def program_of(process, proc_kind):
    """edges.process（サブプログラムやシェル）から、ジョブが呼ぶ単位のプログラム名を出す。"""
    if not process:
        return ""
    if process.endswith(".sh"):
        return process
    if "." in process and proc_kind.get(process) == "subprogram":
        return process.split(".")[0]
    if "." in process and process.split(".")[0].startswith("PKG_"):
        return process.split(".")[0]
    return process


def load_lineage(db):
    ds_rows = read_csv(os.path.join(LIN, "datasets.csv"))
    hulft_rows = read_csv(os.path.join(SUPP, "hulft_transfers.csv"))
    # HULFT の定義（送受信の ID と、送り先・送り元の説明）
    for h in hulft_rows:
        base = os.path.basename(h["FILENAME"])
        db.execute("INSERT INTO hulft VALUES(?,?,?,?,?,?,?)",
                   (h["種類"], h["ID"], h["FILENAME"], base, h["COMMENT"], h["GRPID"],
                    f"{rel(os.path.join(SUPP, 'hulft_transfers.csv'))}:{h['_line']}（{h['定義ファイル']}:{h['行']}）"))
    snd = {h["ID"]: h for h in hulft_rows if h["種類"] == "SNDFILE"}
    rcv = {os.path.basename(h["FILENAME"]): h for h in hulft_rows if h["種類"] == "RCVFILE"}
    src = rel(os.path.join(LIN, "datasets.csv"))
    for d in ds_rows:
        m = re.search(r"CDWHS\d+", d["note"])
        send_id = m.group(0) if m else ""
        send_dest = snd[send_id]["COMMENT"] if send_id in snd else ""
        r = rcv.get(d["dataset"])
        db.execute("INSERT INTO datasets VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                   (d["dataset"], d["logical_name"], d["logical_mark"], d["kind"], d["role"], d["evidence"],
                    d["note"], send_id, send_dest, r["ID"] if r else "", r["COMMENT"] if r else "",
                    f"{src}:{d['_line']}"))
    src = rel(os.path.join(LIN, "columns.csv"))
    for c in read_csv(os.path.join(LIN, "columns.csv")):
        db.execute("INSERT INTO columns VALUES(?,?,?,?,?,?,?,?,?,?)",
                   (c["dataset"], c["column"], int(c["ordinal"] or 0), c["data_type"], c["nullable"], c["key"],
                    c["logical_name"], c["logical_mark"], c["evidence"], f"{src}:{c['_line']}"))
    pr = read_csv(os.path.join(LIN, "processes.csv"))
    proc_kind = {p["process"]: p["kind"] for p in pr}
    src = rel(os.path.join(LIN, "processes.csv"))
    for p in pr:
        prog = program_of(p["process"], proc_kind) if p["kind"] in ("subprogram", "package", "shell") else p["process"]
        db.execute("INSERT INTO processes VALUES(?,?,?,?,?,?,?,?)",
                   (p["process"], p["kind"], p["parent"], p["logical_name"], p["logical_mark"], p["evidence"],
                    prog, f"{src}:{p['_line']}"))
    src = rel(os.path.join(LIN, "calls.csv"))
    for c in read_csv(os.path.join(LIN, "calls.csv")):
        db.execute("INSERT INTO calls VALUES(?,?,?,?,?)",
                   (c["caller"], c["callee"], c["note"], c["evidence"], f"{src}:{c['_line']}"))
    edges = read_csv(os.path.join(LIN, "edges.csv"))
    src = rel(os.path.join(LIN, "edges.csv"))
    for e in edges:
        cur = db.execute(
            "INSERT INTO edges(edge_id,target_dataset,target_column,source_kind,source_dataset,source_column,"
            "condition_columns,process,program,transform,mark,issue,evidence,origin,src) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (e["edge_id"], e["target_dataset"], e["target_column"], e["source_kind"], e["source_dataset"],
             e["source_column"], e["condition_columns"], e["process"], program_of(e["process"], proc_kind),
             e["transform"], e["mark"], e["issue"], e["evidence"], "lineage", f"{src}:{e['_line']}"))
        add_cond_refs(db, cur.lastrowid, e["condition_columns"])
    return proc_kind


def add_cond_refs(db, edge, cond):
    for item in [x.strip() for x in cond.split(";") if x.strip()]:
        if "." in item:
            ds, col = item.rsplit(".", 1)
        else:
            ds, col = item, "*"
        db.execute("INSERT INTO cond_refs VALUES(?,?,?)", (edge, ds, col))


SUPPLEMENT_NOTE = "datasets の説明（機械で補った）"


def supplement_file_links(db):
    """外部表とファイルの写しのつながりを、datasets.csv の説明（note）から補う。

    リネージの edges には「ファイル → 外部表」「受信ファイル → その写し」の値の行が無い（条件の行だけ）ので、
    出どころが外部表や受信ファイルまで届かない。説明に出てくるパスが別の dataset の名前（そのものか、末尾のファイル名）
    のときだけ、表全体（列 *）のつながりとして 1 行足す。
      - 外部表（説明が「外部表」で始まる表）: 説明のパス = 読むファイル
      - ファイルの写し（説明に「写し」がある file）: 説明のパスの末尾 = 写しの元のファイル
    """
    rows = db.execute("SELECT name, kind, note, src FROM datasets ORDER BY name").fetchall()
    names = {r[0]: r[1] for r in rows}
    added = 0
    for name, kind, note, src in rows:
        note = note or ""
        paths = re.findall(r"/[A-Za-z0-9_./<>]+", note)
        sources = []
        if kind == "table" and note.startswith("外部表"):
            sources = [p for p in paths if p in names and p != name]
        elif kind == "file" and "写し" in note:
            sources = [os.path.basename(p) for p in paths
                       if os.path.basename(p) in names and os.path.basename(p) != name and p != name]
        for sd in sorted(set(sources)):
            how = (f"外部表 {name} はファイル {sd} を読む口（datasets の説明による）" if kind == "table"
                   else f"{name} は {sd} の写し（datasets の説明による）")
            db.execute(
                "INSERT INTO edges(edge_id,target_dataset,target_column,source_kind,source_dataset,source_column,"
                "condition_columns,process,program,transform,mark,issue,evidence,origin,src) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (f"{name}.*<-note:{sd}", name, "*", "column", sd, "*", "", "", "", how, "補い", "", src,
                 SUPPLEMENT_NOTE, src))
            added += 1
    return added


def supplement_ctl(db):
    """受信ファイル → STG_ の表 の【不明】を、制御ファイルの項目の対応で補う。"""
    rows = read_csv(os.path.join(SUPP, "ctl_columns.csv"))
    src = rel(os.path.join(SUPP, "ctl_columns.csv"))
    added = 0
    for r in rows:
        if r["扱い"].startswith("読み飛ばす"):
            continue  # FILLER は表に入らない
        table, col = r["表"], r["列"]
        file_ds = re.sub(r"_YYYYMMDD(?=\.)", "", r["受信ファイル"])
        old = db.execute("SELECT id, process FROM edges WHERE target_dataset=? AND target_column=? "
                         "AND origin='lineage' AND source_kind='none'", (table, col)).fetchall()
        process = old[0][1] if old else ""
        if r["扱い"] == "列に入れる":
            kind, sds, scol = "column", file_ds, col
            how = (f"受信ファイル {file_ds} の {r['ファイルの何項目め']} 項目め（{r['定義']}）を、"
                   f"制御ファイル {r['制御ファイル']} で {table}.{col} に入れる（取り込み方 {r['取り込み方']}、"
                   f"WHEN {r['WHEN']}）")
        elif "EXPRESSION" in r["扱い"]:
            kind, sds, scol = "derived", "", ""
            how = f"ファイルの項目ではない。制御ファイル {r['制御ファイル']} の式 {r['定義']}"
        else:
            kind, sds, scol = "system", "", ""
            how = f"ファイルの項目ではない。制御ファイル {r['制御ファイル']} の {r['定義']}"
        edge_id = f"{table}.{col}<-ctl:{r['制御ファイル']}"
        ev = f"{src}:{r['_line']}（{r['制御ファイル']}:{r['行']}）"
        db.execute(
            "INSERT INTO edges(edge_id,target_dataset,target_column,source_kind,source_dataset,source_column,"
            "condition_columns,process,program,transform,mark,issue,evidence,origin,src) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (edge_id, table, col, kind, sds, scol, "", process, process, how, "補い", "", ev, SUPPLEMENT,
             f"{src}:{r['_line']}"))
        for oid, _ in old:
            db.execute("UPDATE edges SET superseded=1 WHERE id=?", (oid,))
        added += 1
    return added


def load_jp1(db):
    units = read_csv(os.path.join(JP1, "units.csv"))
    src = rel(os.path.join(JP1, "units.csv"))
    for u in units:
        path = u["ユニット"]
        parts = [p for p in path.split("/") if p]
        db.execute("INSERT INTO units VALUES(?,?,?,?,?,?,?,?,?)",
                   (path, parts[-1], "/".join(parts[1:]) if len(parts) > 1 else parts[0], u["種類"], u["コメント"],
                    u["sc"], u["prm"], "/" + "/".join(parts[:-1]) if len(parts) > 1 else "",
                    f"{src}:{u['_line']}（{u['定義ファイル']}:{u['行']}）"))
    # ジョブ → シェル → プログラム
    jobs = read_csv(os.path.join(JP1, "shell", "jobs.csv"))
    src = rel(os.path.join(JP1, "shell", "jobs.csv"))
    shell_calls = {}
    for c in db.execute("SELECT caller, callee, note, src FROM calls WHERE caller LIKE '%.sh' "
                        "AND callee='run_plsql.sh'"):
        m = re.search(r"引数 ([A-Za-z0-9_.]+)", c[2])
        if m:
            shell_calls.setdefault(c[0], []).append((m.group(1), c[3]))
    for j in jobs:
        shell = os.path.basename(j["実行shell"])
        params = j["パラメータ"]
        ev = f"{src}:{j['_line']}（{j['定義ファイル']}:{j['行']}）"
        if shell == "run_plsql.sh":
            prog = params.split()[0] if params else ""
            db.execute("INSERT INTO job_programs VALUES(?,?,?,?,?,?)",
                       (j["ユニット"], shell, params, prog, "run_plsql.sh の引数", ev))
        else:
            db.execute("INSERT INTO job_programs VALUES(?,?,?,?,?,?)",
                       (j["ユニット"], shell, params, shell, "シェル", ev))
            for prog, csrc in shell_calls.get(shell, []):
                db.execute("INSERT INTO job_programs VALUES(?,?,?,?,?,?)",
                           (j["ユニット"], shell, params, prog, f"{shell} が run_plsql.sh で呼ぶ", csrc))
    src = rel(os.path.join(JP1, "order.csv"))
    for o in read_csv(os.path.join(JP1, "order.csv")):
        db.execute("INSERT INTO unit_order VALUES(?,?,?,?,?)",
                   (o["ジョブネット"], o["先行"], o["後続"], "順序（" + o["関連の種類"] + "）",
                    f"{src}:{o['_line']}（{o['定義ファイル']}:{o['行']}）"))
    src = rel(os.path.join(SUPP, "jp1_waits.csv"))

    def unit_path(p):
        # 待ち合わせの定義はグループ /CDWH から書いてあるので、units.csv の書き方（/CDWH_DAILY/...）にそろえる
        return re.sub(r"^/CDWH(?=/CDWH_)", "", p)

    for w in read_csv(os.path.join(SUPP, "jp1_waits.csv")):
        w["元"], w["先"] = unit_path(w["元"]), unit_path(w["先"])
        # 待ち合わせ: 元が先の終了を待つ → 先が先行、元が後続
        if w["種類"].startswith("待ち合わせ"):
            db.execute("INSERT INTO unit_order VALUES(?,?,?,?,?)",
                       ("", w["先"], w["元"], w["種類"], f"{src}:{w['_line']}（{w['定義ファイル']}:{w['行']}）"))
        else:
            db.execute("INSERT INTO unit_order VALUES(?,?,?,?,?)",
                       ("", w["元"], w["先"], w["種類"], f"{src}:{w['_line']}（{w['定義ファイル']}:{w['行']}）"))
    src = rel(os.path.join(JP1, "schedule.csv"))
    for s in read_csv(os.path.join(JP1, "schedule.csv")):
        db.execute("INSERT INTO schedule VALUES(?,?,?)",
                   (s["ユニット"], s["読み替え"], f"{src}:{s['_line']}（{s['定義ファイル']}:{s['行']}）"))


def load_issues(db):
    src = rel(os.path.join(SUPP, "issues.csv"))
    for r in read_csv(os.path.join(SUPP, "issues.csv")):
        db.execute("INSERT INTO issues VALUES(?,?,?,?,?,?,?,?)",
                   (r["番号"], r["種類"], r["内容"], r["関わる項目"], r["根拠"], r["出どころ"],
                    r["確かめる相手・資料"], f"{src}:{r['_line']}"))
        refs = set(re.findall(r"`([^`]+)`", r["関わる項目"] + " " + r["内容"]))
        for ref in sorted(refs):
            db.execute("INSERT INTO issue_refs VALUES(?,?)", (r["番号"], ref))
    src = rel(os.path.join(SEC, "findings.csv"))
    for r in read_csv(os.path.join(SEC, "findings.csv")):
        db.execute("INSERT INTO findings VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                   (r["id"], r["面"], r["観点"], r["対象ファイル"], r["行"], r["対象の名前"], r["内容"],
                    r["重さ"], r["確からしさ"], r["既出"], f"{src}:{r['_line']}"))
        text = r["対象の名前"] + " " + r["対象ファイル"] + " " + r["内容"]
        refs = set(re.findall(r"`([^`]+)`", text))
        refs |= set(re.findall(r"[A-Za-z0-9_]+\.(?:sh|sql|env|ctl|prm|ajs)", text))
        refs |= set(re.findall(r"\b(?:PKG|PRC|DWH|STG|MRT|RPT|CTL|MST)_[A-Z0-9_]+", text))
        for ref in sorted(refs):
            db.execute("INSERT INTO issue_refs VALUES(?,?)", (r["id"], ref))


def load_docs(db):
    files = []
    for pkg in sorted(os.listdir(os.path.join(DOCS, "packages"))):
        for fn in ("10-overview.md", "20-basic-design.md"):
            files.append((os.path.join(DOCS, "packages", pkg, fn), pkg))
    for fn in ("10-system-overview.md", "20-basic-design.md"):
        files.append((os.path.join(DOCS, "overall", fn), "overall"))
    files.append((os.path.join(DOCS, "01-inventory.md"), "inventory"))
    for path, pkg in files:
        with open(path, encoding="utf-8-sig") as f:
            lines = f.read().splitlines()
        if path.endswith("10-overview.md"):
            db.execute("INSERT INTO doc_targets VALUES(?,?)", (pkg, pkg))
            for ln in lines[:8]:
                if ln.startswith("> 対象"):
                    for t in sorted(set(re.findall(r"`([^`]+)`", ln))):
                        if t != pkg and not t.startswith("plsql/"):
                            db.execute("INSERT INTO doc_targets VALUES(?,?)", (pkg, t))
        # 見出し（## と ###）で区切る
        starts = [i for i, ln in enumerate(lines) if re.match(r"#{2,3} ", ln)]
        starts = [0] + [s for s in starts if s != 0]
        for k, s in enumerate(starts):
            e = starts[k + 1] if k + 1 < len(starts) else len(lines)
            heading = lines[s].lstrip("# ").strip() if lines[s].startswith("#") else ""
            text = "\n".join(lines[s:e]).strip()
            db.execute("INSERT INTO doc_sections(file,package,start_line,end_line,heading,text) VALUES(?,?,?,?,?,?)",
                       (rel(path), pkg, s + 1, e, heading, text))


def build_names(db):
    """resolve 用の名前の一覧。name は引き当てる文字列、ref は実体の名前。"""
    ins = "INSERT INTO names VALUES(?,?,?,?)"
    for name, logical, kind in db.execute("SELECT name, logical_name, kind FROM datasets").fetchall():
        k = "表" if kind == "table" else ("ファイル" if kind == "file" else "出力")
        db.execute(ins, (name, k, logical, name))
        if logical:
            db.execute(ins, (logical, k, name, name))
    for ds, col, logical in db.execute("SELECT dataset, column, logical_name FROM columns").fetchall():
        db.execute(ins, (f"{ds}.{col}", "列", logical, f"{ds}.{col}"))
    # ファイルの列（edges にだけ出てくるもの）
    for ds, col in db.execute("SELECT DISTINCT target_dataset, target_column FROM edges e JOIN datasets d "
                              "ON d.name=e.target_dataset WHERE d.kind<>'table' AND target_column<>'*'").fetchall():
        db.execute(ins, (f"{ds}.{col}", "列", "", f"{ds}.{col}"))
    for name, kind, logical in db.execute("SELECT name, kind, logical_name FROM processes "
                                          "WHERE kind IN ('package','subprogram','shell')").fetchall():
        k = {"package": "プログラム", "subprogram": "プログラム", "shell": "シェル"}[kind]
        if "." in name and kind == "subprogram":
            k = "サブプログラム"
        db.execute(ins, (name, k, logical, name))
        if logical and k != "サブプログラム":
            db.execute(ins, (logical, k, name, name))
    for unit, short, relp, kind, comment in db.execute(
            "SELECT unit, short, relpath, kind, comment FROM units").fetchall():
        k = {"n": "ジョブネット", "j": "ジョブ", "rj": "異常通知ジョブ", "g": "グループ"}.get(kind, kind)
        for n in sorted({unit, short, relp}):
            db.execute(ins, (n, k, comment, unit))
        if comment and kind == "n":
            db.execute(ins, (comment, k, short, unit))
    for kind, hid, base, comment in db.execute("SELECT kind, id, basename, comment FROM hulft").fetchall():
        db.execute(ins, (hid, "HULFT の ID", comment, hid))
    for r in read_csv(os.path.join(SUPP, "ctl_columns.csv")):
        f = re.sub(r"_YYYYMMDD(?=\.)", "", r["受信ファイル"])
        db.execute(ins, (r["受信ファイル"], "ファイル", "", f))
        db.execute(ins, (r["制御ファイル"], "制御ファイル", r["表"], r["表"]))
    for iid, kind in db.execute("SELECT id, kind FROM issues").fetchall():
        db.execute(ins, (iid, "指摘", kind, iid))
    for fid, face in db.execute("SELECT id, face FROM findings").fetchall():
        db.execute(ins, (fid, "指摘", face, fid))
    # 重複を除いて入れ直す（順序を固定する）
    rows = db.execute("SELECT DISTINCT name, kind, label, ref FROM names ORDER BY name, kind, ref").fetchall()
    db.execute("DELETE FROM names")
    db.executemany(ins, rows)


def build(out_path):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    tmp = out_path + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    db = sqlite3.connect(tmp)
    db.executescript(SCHEMA)
    load_lineage(db)
    added = supplement_ctl(db)
    added_note = supplement_file_links(db)
    load_jp1(db)
    load_issues(db)
    load_docs(db)
    build_names(db)
    db.commit()
    counts = {}
    for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        counts[t] = db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    counts["edges（ctl で補った）"] = added
    counts["edges（datasets の説明で補った）"] = added_note
    counts["edges（補いで置き換えた【不明】）"] = db.execute(
        "SELECT COUNT(*) FROM edges WHERE superseded=1").fetchone()[0]
    db.close()
    os.replace(tmp, out_path)
    return counts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=os.path.join(ROOT, "out", "kb.sqlite"))
    a = ap.parse_args(argv)
    counts = build(a.out)
    print(f"知識ベース: {a.out}")
    for k, v in counts.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    sys.exit(main())
