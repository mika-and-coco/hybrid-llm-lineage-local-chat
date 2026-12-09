#!/usr/bin/env python3
"""4 つのキット（JP1 / シェル / PL/SQL / APEX）の出力を突き合わせ、対応表を作る（試作）。

各キットの出力は読むだけで、書き換えない。Python の標準機能だけで動く（3.7 以上）。

使い方:
    python3 -X utf8 xref_build.py --out <出力先>
        [--jp1 <jp1_bridge の出力先>] [--shell <shell-reverse の出力先>]
        [--plsql <plsql-reverse の output/<サブシステム名>>] [--apex <apex-reverse の output>]
        [--plsql-scan <scan_plsql.py の出力先>] [--alias <対応づけの表>]
    どれも複数回書ける。渡したものだけで作る。
"""
import argparse
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

CALL_RELS = ("起動", "呼ぶ", "取り込む", "参照")      # 入口へさかのぼるときにたどる関係
DATA_RELS = ("読む", "書く")
RANK = {"機械で拾った": 3, "設計書（事実）": 3, "人が書いた": 3, "設計書（推測）": 2, "設計書（不明）": 1,
        "名前の一致": 1}
KIND_NAME = {"job": "ジョブ", "shell": "シェル", "file": "ファイル", "proc": "サブプログラム",
             "pkg": "パッケージ", "dbobj": "DB オブジェクト", "data": "テーブル", "apex": "APEX の画面・部品"}
WRITE_SQL = r"(?:insert\s+into|update|delete\s+from|delete|merge\s+into|truncate\s+table|into\s+table)"
# into table は、SQL*Loader の制御ファイルの入れ先（INTO TABLE）
READ_SQL = r"(?:from|join)"
MAX_PATHS = 50


def read_csv(path):
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class Xref:
    def __init__(self):
        self.nodes = {}                 # id -> {"kind", "name", "logical", "kits"}
        self.edges = {}                 # (元, 関係, 先) -> {"mark", "kit", "ev", "note"}
        self.unmatched = []             # [種類, 対象, 内容]
        self.shell_prod = defaultdict(set)   # ファイル名 -> 本番でのパス
        self.jp1_jobs = set()           # JP1 のジョブの完全名
        self.pending = []               # 名前の解決を後回しにする関係
        self.texts = []                 # (ノードを作るための情報, 根拠の前置き, 文字) 名前の一致用
        self.job_args = defaultdict(list)    # (ジョブ, シェル) -> 起動のときの引数
        self.triggers, self.views, self.synonyms = [], [], []   # scan_plsql.py の出力から

    # --- ノードと関係 ---
    def node(self, nid, kit, name=None, logical=""):
        kind = nid.split(":", 1)[0].rstrip("?")
        n = self.nodes.setdefault(nid, {"kind": kind, "name": name or nid.split(":", 1)[1],
                                        "logical": "", "kits": set()})
        n["kits"].add(kit)
        if logical and not n["logical"]:
            n["logical"] = logical
        return nid

    def edge(self, src, rel, dst, mark, kit, ev="", note=""):
        e = self.edges.setdefault((src, rel, dst), {"mark": mark, "kit": set(), "ev": [], "note": []})
        if RANK[mark] > RANK[e["mark"]]:
            e["mark"] = mark
        e["kit"].add(kit)
        for box, val in ((e["ev"], ev), (e["note"], note)):
            if val and val not in box:
                box.append(val)

    # --- 名前の解決（キットごとに書き方が違うもの） ---
    def shell_id(self, kit, prod, base):
        """シェルは、本番でのパスが分かればそれを名前にする。ファイル名しか無ければ、パスを探す。"""
        if prod:
            return self.node("shell:" + prod, kit)
        prods = self.shell_prod.get(base, set())
        if len(prods) == 1:
            return self.node("shell:" + next(iter(prods)), kit)
        if len(prods) > 1:
            self.unmatched.append(["同じ名前のシェルが複数", base,
                                   "%s の出力はファイル名だけなので、どれか決められない: %s"
                                   % (kit, " / ".join(sorted(prods)))])
            return self.node("shell?:" + base, kit)
        return self.node("shell:" + base, kit)

    def job_id(self, kit, name):
        """PL/SQL の設計書のジョブ（ジョブネット/ジョブ）を、JP1 の完全名に合わせる。"""
        hits = [j for j in self.jp1_jobs if j == "/" + name or j.endswith("/" + name)]
        if len(hits) == 1:
            return self.node("job:" + hits[0], kit)
        if self.jp1_jobs:
            self.unmatched.append(["ジョブが JP1 の定義と対応しない", name,
                                   "候補が %d 個: %s" % (len(hits), " / ".join(sorted(hits)) or "なし")])
        return self.node("job?:" + name, kit)

    @staticmethod
    def proc_id(name):
        name = name.replace("`", "").strip().upper()
        return ("proc:" if "." in name else "pkg:") + name


# ---------------------------------------------------------------- JP1
def load_jp1(x, path):
    rows = read_csv(path / "shell" / "jobs.csv")
    if not rows:
        sys.exit("jp1_bridge の出力（shell/jobs.csv）が見つかりません: %s" % path)
    for r in rows:
        words = r["実行shell"].split()
        while len(words) > 1 and (words[0].rsplit("/", 1)[-1] in
                                  ("sh", "bash", "ksh", "csh", "tcsh", "zsh") or words[0].startswith("-")):
            words = words[1:]
        prod = words[0]
        x.shell_prod[prod.rsplit("/", 1)[-1]].add(prod)
        x.jp1_jobs.add(r["ユニット"])
        params = " ".join(words[1:] + r["パラメータ"].split())
        job = x.node("job:" + r["ユニット"], "JP1")
        x.edge(job, "起動", x.node("shell:" + prod, "JP1"), "機械で拾った", "JP1",
               "%s:%s" % (r["定義ファイル"], r["行"]), "引数: " + params if params else "")
        if params:
            x.job_args[(job, "shell:" + prod)].append(params)


# ---------------------------------------------------------------- シェル
def written_paths(path, files):
    """起動の一覧に無いシェルの、本番でのパス。呼ぶ側のシェルが絶対パスをそのまま書いていれば、それを使う。"""
    found = defaultdict(set)
    for c in read_csv(path / "scan" / "calls.csv"):
        f = files.get(c["to"])
        w = c.get("written", "")
        if (f and f["kind"] == "shell" and not f.get("prod_path") and w.startswith("/") and "$" not in w
                and w.rsplit("/", 1)[-1] == c["to"].rsplit("/", 1)[-1]):
            found[c["to"]].add(w)
    return {rel: next(iter(ws)) for rel, ws in found.items() if len(ws) == 1}


def load_shell_names(x, path):
    files = {f["path"]: f for f in read_csv(path / "scan" / "files.csv")}
    for f in files.values():
        if f.get("prod_path"):
            x.shell_prod[f["path"].rsplit("/", 1)[-1]].add(f["prod_path"])
    for rel, prod in written_paths(path, files).items():
        x.shell_prod[rel.rsplit("/", 1)[-1]].add(prod)


def load_shell(x, path):
    files = {f["path"]: f for f in read_csv(path / "scan" / "files.csv")}
    if not files:
        sys.exit("shell-reverse の出力（scan/files.csv）が見つかりません: %s" % path)

    written = written_paths(path, files)

    def nid(rel):
        f = files.get(rel)
        if f and f["kind"] == "shell":
            return x.shell_id("シェル", f.get("prod_path", "") or written.get(rel, ""), rel.rsplit("/", 1)[-1])
        return x.node("file:" + rel, "シェル")

    for rel, f in files.items():
        if f["kind"] == "shell":
            nid(rel)
        text = path / "work" / "utf8-src" / rel
        if text.is_file():
            x.texts.append((nid(rel), rel, text.read_text(encoding="utf-8", errors="replace")))
    rels = {"call": "起動", "source": "取り込む", "ref": "参照"}
    for c in read_csv(path / "scan" / "calls.csv"):
        if c["type"] in rels and c["to"] in files:
            x.edge(nid(c["from"]), rels[c["type"]], nid(c["to"]), "機械で拾った", "シェル",
                   "%s:%s" % (c["from"], c["line"]))
    for j in read_csv(path / "scan" / "jobs.csv"):
        if not j["matched"]:
            x.unmatched.append(["起動の一覧のシェルが写しに無い", j["shell"], j["note"]])


# ---------------------------------------------------------------- PL/SQL
def load_plsql(x, path):
    lin, sub = path / "lineage", path.name
    procs = read_csv(lin / "processes.csv")
    if not procs:
        sys.exit("plsql-reverse のリネージ（lineage/processes.csv）が見つかりません: %s" % path)
    kinds = {p["process"]: p for p in procs}
    data = {d["dataset"]: d for d in read_csv(lin / "datasets.csv")}

    def ev(text):
        return ";".join(sub + "/" + e for e in text.split(";") if e)

    def pid(name):
        p = kinds.get(name, {})
        kind = p.get("kind") or ("job" if "/" in name else "shell" if re.search(r"\.(k?sh|csh)$", name) else "")
        if kind == "job":
            nid = x.job_id("PL/SQL", name)
        elif kind == "shell":
            nid = x.shell_id("PL/SQL", "", name)
        elif kind == "jobnet":
            return None
        elif kind not in ("", "package", "external") and "." not in name:
            nid = x.node("dbobj:" + name.replace("`", "").strip().upper(), "PL/SQL")
        else:
            nid = x.node(x.proc_id(name), "PL/SQL")
        if p.get("logical_name"):
            x.nodes[nid]["logical"] = x.nodes[nid]["logical"] or p["logical_name"]
        return nid

    def did(name):
        d = data.get(name, {})
        kind = d.get("kind", "table")
        if kind != "table":
            return x.node("file:" + name, "PL/SQL", logical=d.get("logical_name", ""))
        table = name.upper()
        if table.count(".") == 1 and "@" not in table and re.fullmatch(r"[\w$#]+\.[\w$#<>]+", table):
            table = table.split(".")[1]      # スキーマ.テーブル は、テーブルの名前にそろえる（機械の一覧と同じ）
        return x.node("data:" + table, "PL/SQL", logical=d.get("logical_name", ""))

    for p in procs:
        pid(p["process"])
    for c in read_csv(lin / "calls.csv"):
        a, b = pid(c["caller"]), pid(c["callee"])
        if a and b:
            rel = "起動" if a.startswith("job") else "呼ぶ"
            x.edge(a, rel, b, "設計書（事実）", "PL/SQL", ev(c["evidence"]))
            if rel == "起動" and c.get("note"):
                x.job_args[(a, b)].append(c["note"])
    for e in read_csv(lin / "edges.csv"):
        p = pid(e["process"])
        if not p:
            continue
        mark = "設計書（%s）" % (e["mark"] if e["mark"] in ("事実", "推測", "不明") else "不明")
        x.edge(p, "書く", did(e["target_dataset"]), mark, "PL/SQL", ev(e["evidence"]).split(";")[0])
        reads = {c.rsplit(".", 1)[0] for c in e["condition_columns"].split(";") if "." in c}   # 最後の . の前がデータの名前
        if e["source_dataset"]:
            reads.add(e["source_dataset"])
        for name in reads:
            x.edge(p, "読む", did(name), mark, "PL/SQL", ev(e["evidence"]).split(";")[0])
    for name in data:
        did(name)


# ---------------------------------------------------------------- PL/SQL（機械で拾った一覧）
SCAN_KIT = "PL/SQL（機械）"
SCAN_OPS = {"SELECT": "読む", "INSERT": "書く", "UPDATE": "書く", "DELETE": "書く", "MERGE": "書く",
            "TRUNCATE": "書く", "CREATE": "書く", "DROP": "書く"}


def load_plsql_scan(x, path):
    """scan_plsql.py の出力（table_access.csv など）を読む。AI が書いたリネージは要らない。"""
    if not (path / "table_access.csv").is_file():
        sys.exit("scan_plsql.py の出力（table_access.csv）が見つかりません: %s" % path)
    sub = path.parent.parent.name if path.parent.name == "scan" else path.name

    def uid(name):
        if "/" in name or re.search(r"(?i)\.(sql|pks|pkb|pls|plb|pck|prc|fnc|trg|vw|tps|tpb|ddl)$", name):
            return x.node("file:" + name, SCAN_KIT)
        if "." in name:
            return x.node("proc:" + name.upper(), SCAN_KIT)
        return x.node("dbobj:" + name.upper(), SCAN_KIT)

    for s in read_csv(path / "subprograms.csv"):
        uid(s["unit"])
    for c in read_csv(path / "calls.csv"):
        if c["callee_kind"] in ("input", "missing"):
            note = "相手のソースが入力に無い" if c["callee_kind"] == "missing" else ""
            x.edge(uid(c["caller"]), "呼ぶ", uid(c["callee"]), "機械で拾った", SCAN_KIT,
                   "%s/%s:%s" % (sub, c["file"], c["line"]), note)
    for a in read_csv(path / "table_access.csv"):
        rel = SCAN_OPS.get(a["op"])
        if not rel:
            continue
        name = a["object"] + ("@" + a["dblink"] if a["dblink"] else "")
        note = "文字列の中に書かれた SQL（動的 SQL）" if a["how"] == "string" else ""
        x.edge(uid(a["unit"]), rel, x.node("data:" + name, SCAN_KIT), "機械で拾った", SCAN_KIT,
               "%s/%s:%s" % (sub, a["file"], a["line"]), note)
    for o in read_csv(path / "objects.csv"):
        ev = "%s/%s:%s" % (sub, o["file"], o["line_start"])
        if o["kind"] == "trigger" and o["target"]:
            x.triggers.append((o["name"], o["target"], o["note"], ev))
        elif o["kind"] == "synonym" and o["target"]:
            x.synonyms.append((o["name"], o["target"].split(".")[-1], ev))
        elif o["kind"] in ("view", "materialized view"):
            x.views.append((o["name"], ev))
        if o["kind"] in ("table", "view", "materialized view") and o.get("comment"):
            x.node("data:" + o["name"], SCAN_KIT, logical=o["comment"])


def follow_objects(x):
    """トリガー、ビュー、シノニムの先へ、関係を延ばす。"""
    for name, target, when, ev in x.triggers:      # テーブルへ書く処理は、そのテーブルのトリガーも動かす
        t = x.node("dbobj:" + name, SCAN_KIT)
        for (src, rel, dst) in list(x.edges):
            if rel == "書く" and dst == "data:" + target and src != t:
                x.edge(src, "呼ぶ", t, "名前の一致", "突き合わせ", ev,
                       "トリガー（%s へ書くと動く。%s。書き方によっては動かない）" % (target, when))
    for name, ev in x.views:                       # ビューを読む処理は、ビューの元のテーブルも読む
        base = [dst for (src, rel, dst) in x.edges if src == "dbobj:" + name and rel == "読む"]
        for (src, rel, dst) in list(x.edges):
            if dst == "data:" + name and rel == "読む":
                for b in base:
                    x.edge(src, "読む", b, "機械で拾った", SCAN_KIT, ev, "ビュー %s を通して" % name)
    for name, target, ev in x.synonyms:            # シノニムを触る処理は、その先を触る
        for (src, rel, dst) in list(x.edges):
            if dst == "data:" + name and rel in DATA_RELS:
                x.edge(src, rel, x.node("data:" + target, SCAN_KIT), "機械で拾った", SCAN_KIT, ev,
                       "シノニム %s の先" % name)


# ---------------------------------------------------------------- APEX
def md_tables(path):
    """Markdown の見出しごとに、表の行（セルのリスト）を返す。"""
    out, head = defaultdict(list), ""
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("#"):
            head = line.lstrip("# ").strip()
        elif line.startswith("|") and not re.match(r"\|\s*-", line):
            out[head].append([c.strip() for c in line.strip().strip("|").split("|")])
    return out


def load_apex(x, path):
    inv = path / "01-inventory.md"
    if not inv.is_file():
        sys.exit("apex-reverse の棚卸し（01-inventory.md）が見つかりません: %s" % path)
    t = md_tables(inv)

    def section(prefix):
        for head, rows in t.items():
            if head.startswith(prefix):
                return rows[1:]
        return []

    app = next((r[1] for r in section("1.") if r[0] == "アプリ番号"), "?")
    pages = {r[0]: r[1] for r in section("3.")}

    def place(text):
        text = text.strip()
        m = re.match(r"DB:\s*(\S+)", text)
        if m:
            name = m.group(1).upper()
            return x.node(("proc:" if "." in name else "dbobj:") + name, "APEX")
        m = re.match(r"ページ\s*(\d+)", text)
        if m:
            return x.node("apex:f%s/ページ %s" % (app, m.group(1)), "APEX",
                          logical=pages.get(m.group(1), ""))
        return x.node("apex:f%s/%s" % (app, re.sub(r"「.*", "", text)), "APEX")

    for r in section("9.2"):
        if len(r) < 4 or r[1] in ("—", ""):
            continue
        table = x.node("data:" + r[0].strip("`").upper(), "APEX")
        rel = "読む" if r[1].startswith("読む") else "書く"
        part = re.search(r"「(.*)」", r[2])
        note = r[1] + ("（%s）" % part.group(1) if part else "")
        x.edge(place(r[2]), rel, table, "機械で拾った", "APEX", "f%s 行 %s" % (app, r[3]), note)
    for r in section("9.3"):
        if len(r) < 6 or not r[1].startswith("`"):
            continue
        proc = x.node(x.proc_id(r[0] + "." + r[1]), "APEX")
        for p in filter(None, (s.strip() for s in r[5].split("、"))):
            x.edge(place(p), "呼ぶ", proc, "機械で拾った", "APEX", "f%s の棚卸し 9.3" % app)


# ---------------------------------------------------------------- 突き合わせ
def match_names(x):
    """シェルや SQL の文字の中から、分かっているサブプログラムの名前を探す。"""
    procs = [n for n in x.nodes if n.startswith("proc:")]
    tables = [n for n in x.nodes if n.startswith("data:")]
    for src, rel, text in x.texts:
        lines = [(i, ln) for i, ln in enumerate(text.splitlines(), 1)
                 if not ln.lstrip().startswith(("#", "--"))]
        for t in tables:       # シェルや SQL に直接書かれた SQL の文
            name = re.escape(t[5:])
            for op, words in (("書く", WRITE_SQL), ("読む", READ_SQL)):
                pat = re.compile(r"(?<![\w.])%s\s+(?:\w+\.)?%s(?![\w.])" % (words, name), re.I)
                hit = [i for i, ln in lines if pat.search(ln)
                       and not (op == "読む" and re.search(r"(?i)delete\s+from\s+(?:\w+\.)?%s(?![\w.])" % name, ln))]
                if hit:
                    x.edge(src, op, t, "名前の一致", "突き合わせ", "%s:%d" % (rel, hit[0]))
        for p in procs:
            pkg, sub = p[5:].split(".", 1)
            pat = re.compile(r"(?<![\w.])%s\s*\.\s*%s(?!\w)" % (re.escape(pkg), re.escape(sub)), re.I)
            for i, line in enumerate(text.splitlines(), 1):
                if pat.search(line) and not line.lstrip().startswith(("#", "--")):
                    if (src, "呼ぶ", p) in x.edges:      # 設計書にもある（両方で確かめられた）
                        x.edges[(src, "呼ぶ", p)]["kit"].add("突き合わせ")
                    else:
                        x.edge(src, "呼ぶ", p, "名前の一致", "突き合わせ", "%s:%d" % (rel, i))
                    break


def split_launcher(x):
    """共通の起動シェル（引数で渡された名前を呼ぶシェル）の呼び先を、ジョブごとに分ける。

    シェル → サブプログラムの関係のうち、(1) そのシェルを起動するジョブの引数にサブプログラムの名前があり、
    (2) シェルの本文にはその名前が書かれていないものは、引数で決まる呼び先とみなす。
    その関係をシェルから外し、引数に名前を書いたジョブ → サブプログラムの関係に付け替える。
    """
    texts = defaultdict(list)
    for nid, _, text in x.texts:
        texts[nid].append("\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith(("#", "--"))))
    starters = defaultdict(list)
    for (job, shell), args in x.job_args.items():
        if (job, "起動", shell) in x.edges:
            starters[shell].append((job, " ".join(args)))
    for (shell, rel, proc), e in list(x.edges.items()):
        if rel != "呼ぶ" or shell not in starters or not proc.startswith("proc:"):
            continue
        pkg, sub = proc[5:].split(".", 1)
        pat = re.compile(r"(?<![\w.])%s\s*\.\s*%s(?!\w)" % (re.escape(pkg), re.escape(sub)), re.I)
        jobs = [job for job, args in starters[shell] if pat.search(args)]
        if not jobs or any(pat.search(t) for t in texts[shell]):
            continue
        del x.edges[(shell, rel, proc)]
        for job in jobs:
            x.edge(job, "呼ぶ", proc, e["mark"], "突き合わせ", ";".join(e["ev"][:1]),
                   "共通の起動シェル %s が、引数で渡された名前を呼ぶ" % x.nodes[shell]["name"])
            x.edges[(job, "呼ぶ", proc)]["kit"] |= e["kit"]


# ---------------------------------------------------------------- 対応づけの表（人が渡す）
ALIAS_KIT = "対応づけ"
ALIAS_HEAD = ["種類", "元の名前", "合わせる名前", "理由"]
ALIAS_KINDS = {"シェル": ("shell", "shell?"), "ジョブ": ("job", "job?"), "サブプログラム": ("proc", "pkg", "dbobj"),
               "テーブル": ("data",), "ファイル": ("file",)}
UPPER_KINDS = ("サブプログラム", "テーブル")
CALL_ROW = "呼ぶ"                # 名前を合わせるのではなく、「元の名前が、合わせる名前を呼ぶ」という関係を足す行
CALL_ENDS = ("job", "shell", "file", "proc", "pkg", "dbobj", "apex")


def find_by_name(x, name):
    """名前からノードを探す（ジョブ、シェル、ファイル、サブプログラム、画面）。大文字と小文字は区別しない。"""
    hit = [i for i, n in x.nodes.items() if i.split(":", 1)[0] in CALL_ENDS and n["name"].lower() == name.lower()]
    if not hit and "/" not in name:               # シェルは、ファイル名だけでも探す
        hit = [i for i in x.nodes if i.startswith("shell:") and i.rsplit("/", 1)[-1].lower() == name.lower()]
    return hit
SOLVED_BY_ALIAS = ("同じ名前のシェルが複数", "ジョブが JP1 の定義と対応しない")


def load_alias(path):
    """対応づけの表（CSV。見出し: 種類, 元の名前, 合わせる名前）。合わせる名前が空の行は読み飛ばす。"""
    data = path.read_bytes()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp932")              # Excel で保存した CSV
    rows, seen = [], {}
    for n, r in enumerate(csv.DictReader(text.splitlines()), 2):
        kind, src, dst = ((r.get(h) or "").strip() for h in ALIAS_HEAD[:3])
        if not kind and not src:
            continue
        if (kind not in ALIAS_KINDS and kind != CALL_ROW) or not src:
            sys.exit("対応づけの表の %d 行め: 種類は %s / %s のどれか、元の名前は必ず書いてください: %s"
                     % (n, " / ".join(ALIAS_KINDS), CALL_ROW, path))
        if not dst:
            continue
        if kind != CALL_ROW and seen.setdefault((kind, src), dst) != dst:
            sys.exit("対応づけの表の %d 行め: %s「%s」の合わせる名前が 2 通りあります: %s" % (n, kind, src, path))
        rows.append((kind, src, dst))
    return rows


def merge_node(x, a, b, note):
    """ノード a を b にまとめる。a に付いていた関係は b に付け替える。"""
    old = x.nodes.pop(a)
    new = x.nodes.setdefault(b, {"kind": b.split(":", 1)[0], "name": b.split(":", 1)[1], "logical": "", "kits": set()})
    new["kits"] |= old["kits"] | {ALIAS_KIT}
    new["logical"] = new["logical"] or old["logical"]
    for key in [k for k in x.edges if a in (k[0], k[2])]:
        e = x.edges.pop(key)
        src, rel, dst = (b if key[0] == a else key[0]), key[1], (b if key[2] == a else key[2])
        if src == dst:
            continue
        t = x.edges.setdefault((src, rel, dst), {"mark": e["mark"], "kit": set(), "ev": [], "note": []})
        if RANK[e["mark"]] > RANK[t["mark"]]:
            t["mark"] = e["mark"]
        t["kit"] |= e["kit"] | {ALIAS_KIT}
        for box, vals in ((t["ev"], e["ev"]), (t["note"], e["note"] + [note])):
            box.extend(v for v in vals if v not in box)


def apply_alias(x, rows):
    """対応づけの表のとおりに、名前をまとめる。(使った行数, 当たらなかった行数)"""
    used = missed = 0
    for kind, src, dst in rows:
        if kind == CALL_ROW:
            a, b = find_by_name(x, src), find_by_name(x, dst)
            if len(a) != 1 or len(b) != 1:
                missed += 1
                bad = "、".join("「%s」が %s" % (n, "見つからない" if not h else "%d 個ある" % len(h))
                               for n, h in ((src, a), (dst, b)) if len(h) != 1)
                x.unmatched.append(["対応づけの表の名前が見つからない", src, "呼ぶ「%s → %s」: %s" % (src, dst, bad)])
                continue
            x.edge(a[0], "呼ぶ", b[0], "人が書いた", ALIAS_KIT, "", "対応づけの表: %s が %s を呼ぶ" % (src, dst))
            used += 1
            continue
        names = {src, src.upper()} if kind in UPPER_KINDS else {src}
        ids = [p + ":" + n for p in ALIAS_KINDS[kind] for n in names if p + ":" + n in x.nodes]
        if not ids and kind == "シェル" and "/" not in src:
            ids = [i for i in x.nodes if i.startswith("shell:") and i.rsplit("/", 1)[-1] == src]
        if not ids:
            missed += 1
            x.unmatched.append(["対応づけの表の名前が見つからない", src, "%s「%s」は、渡された出力の中に無い" % (kind, src)])
            continue
        name = dst.upper() if kind in UPPER_KINDS else dst
        for a in ids:
            if kind == "サブプログラム":
                b = next((p + ":" + name for p in ALIAS_KINDS[kind] if p + ":" + name in x.nodes),
                         ("proc:" if "." in name else a.split(":", 1)[0] + ":") + name)
            else:
                b = ALIAS_KINDS[kind][0] + ":" + name
            if a != b:
                merge_node(x, a, b, "対応づけの表: %s → %s" % (src, dst))
        used += 1
        x.unmatched = [r for r in x.unmatched if not (r[0] in SOLVED_BY_ALIAS and r[1] == src)]
    return used, missed


def alias_candidates(x):
    """名前の付き方だけが違うように見える組を、対応づけの表の候補として出す。自動では当てない。"""
    rows = []
    for nid, n in sorted(x.nodes.items()):
        kind = nid.split(":", 1)[0]
        if kind.endswith("?"):
            why = next((r[2] for r in x.unmatched if r[1] == n["name"]), "相手を 1 つに決められなかった")
            rows.append(["シェル" if kind == "shell?" else "ジョブ", n["name"], "", why])
    groups = defaultdict(list)
    for nid, n in sorted(x.nodes.items()):
        kind, name = nid.split(":", 1)
        if kind == "shell":
            base = name.rsplit("/", 1)[-1].lower()
            groups[("シェル", base.rsplit(".", 1)[0] if "." in base[1:] else base)].append(nid)
        elif kind in ("proc", "pkg", "dbobj"):
            groups[("サブプログラム", ".".join(name.split(".")[-2:]) if name.count(".") >= 2 else name)].append(nid)
        elif kind == "data":
            groups[("テーブル", name.split("@")[0].split(".")[-1])].append(nid)
    has_out = {k[0] for k in x.edges}
    for (kind, key), ids in sorted(groups.items()):
        if len(ids) < 2:
            continue
        if kind == "シェル":       # 中身が読めている方（シェルのキットにあるか、先へ進める方）へ合わせる
            good = [i for i in ids if "シェル" in x.nodes[i]["kits"] or i in has_out]
        else:                      # スキーマ名や DB リンクが付いていない方へ合わせる
            good = [i for i in ids if i.split(":", 1)[1] == key]
        for i in ids:
            if i in good:
                continue
            name = x.nodes[i]["name"]
            if "@" in name:
                rows.append([kind, name, "", "DB リンクの先。同じものなら「%s」と書く。別物なら行を消す" % key])
            elif len(good) == 1:
                rows.append([kind, name, x.nodes[good[0]]["name"], "名前の付き方だけが違うように見える。別物なら行を消す"])
            else:
                rows.append([kind, name, "", "候補: " + (" / ".join(x.nodes[g]["name"] for g in good) or
                                                         " / ".join(x.nodes[g]["name"] for g in ids if g != i))])
    return rows


def entry_paths(x, start):
    """start を呼んでいる側を、入口（誰からも呼ばれないもの）までさかのぼる。"""
    callers = defaultdict(list)
    for (a, rel, b), e in x.edges.items():
        if rel in CALL_RELS:
            callers[b].append((a, e["mark"]))
    out, stack = [], [([start], 3)]
    while stack and len(out) < MAX_PATHS:
        path, rank = stack.pop()
        ups = [(a, m) for a, m in callers[path[0]] if a not in path]
        if not ups or len(path) > 12:
            out.append((path, rank))
        for a, m in ups:
            stack.append(([a] + path, min(rank, RANK[m])))
    return out


def label(x, nid):
    n = x.nodes[nid]
    return n["name"] + ("（%s）" % n["logical"] if n["logical"] else "")


def entry_kind(n):
    if n["kind"] == "job":
        return "ジョブ"
    if n["kind"] == "apex":
        return "画面" if "/ページ " in n["name"] else "APEX の部品"
    return "入口が分からない（%s）" % KIND_NAME[n["kind"]]


def build_usage(x):
    rank_name = {3: "確か", 2: "推測を含む", 1: "名前の一致・不明を含む"}
    rows = []
    for (src, rel, dst), e in sorted(x.edges.items()):
        if rel not in DATA_RELS:
            continue
        for path, rank in entry_paths(x, src):
            entry = x.nodes[path[0]]
            rows.append({
                "データ": x.nodes[dst]["name"], "論理名": x.nodes[dst]["logical"], "操作": rel,
                "処理": x.nodes[src]["name"],
                "入口の種類": entry_kind(entry),
                "入口": label(x, path[0]),
                "経路": " → ".join(x.nodes[p]["name"] for p in path),
                "確かさ": rank_name[min(rank, RANK[e["mark"]])],
                "キット": "＋".join(sorted(set().union(*(x.nodes[p]["kits"] for p in path)))),
                "根拠": ";".join(e["ev"][:3]),
            })
    return rows


def write_csv(path, head, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def write(x, usage, out):
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "nodes.csv", ["id", "種類", "名前", "論理名", "キット"],
              [[i, KIND_NAME[n["kind"]], n["name"], n["logical"], "＋".join(sorted(n["kits"]))]
               for i, n in sorted(x.nodes.items())])
    write_csv(out / "edges.csv", ["元", "関係", "先", "確かさ", "キット", "根拠", "添え書き"],
              [[a, rel, b, e["mark"], "＋".join(sorted(e["kit"])), ";".join(e["ev"][:5]), " / ".join(e["note"][:5])]
               for (a, rel, b), e in sorted(x.edges.items())])
    head = ["データ", "論理名", "操作", "処理", "入口の種類", "入口", "経路", "確かさ", "キット", "根拠"]
    write_csv(out / "table_usage.csv", head, [[r[h] for h in head] for r in usage])
    seen, rows = set(), []
    for r in x.unmatched:
        if tuple(r) not in seen:
            seen.add(tuple(r))
            rows.append(r)
    write_csv(out / "unmatched.csv", ["種類", "対象", "内容"], rows)
    write_csv(out / "alias_candidates.csv", ALIAS_HEAD, alias_candidates(x))

    by_data = defaultdict(list)
    for r in usage:
        by_data[r["データ"]].append(r)
    lines = ["# 対応表（試作）", "",
             "ジョブ・シェル・PL/SQL・APEX の画面が、どのデータを読み書きしているかを、4 つのキットの出力から突き合わせたもの。",
             "", "- 確かさ「名前の一致・不明を含む」は、文字の並びが同じというだけの対応を経路に含む。人が確かめる。",
             "- 入口が「分からない」の行は、その処理を呼ぶ側が、渡された出力の中に無い。", "",
             "## 1. バッチと画面の両方が触るデータ", "",
             "| データ | 書く入口 | 読む入口 |", "|---|---|---|"]

    def entries(rs, rel):
        return "<br>".join(sorted({"%s: %s" % (r["入口の種類"], r["入口"]) for r in rs if r["操作"] == rel})) or "—"

    both = 0
    for name in sorted(by_data):
        kinds = {r["入口の種類"] for r in by_data[name]}
        if "ジョブ" in kinds and kinds & {"画面", "APEX の部品"}:
            both += 1
            lines.append("| `%s` | %s | %s |" % (name, entries(by_data[name], "書く"), entries(by_data[name], "読む")))
    if not both:
        lines.append("| （無し） | | |")
    lines += ["", "## 2. データごとの読み書き", "",
              "| データ | 操作 | 入口 | 経路 | 確かさ |", "|---|---|---|---|---|"]
    for name in sorted(by_data):
        for r in by_data[name]:
            lines.append("| `%s`%s | %s | %s: %s | %s | %s |" % (
                name, " " + r["論理名"] if r["論理名"] else "", r["操作"], r["入口の種類"], r["入口"],
                r["経路"], r["確かさ"]))
    lines += ["", "## 3. 対応が付かなかったもの", ""]
    lines += ["- %s: `%s`（%s）" % tuple(r) for r in rows] or ["（無し）"]
    (out / "xref.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return both


def build(jp1=(), shell=(), plsql=(), apex=(), plsql_scan=(), alias=()):
    x = Xref()
    x.alias_used = x.alias_missed = 0
    for p in jp1:
        load_jp1(x, p)
    for p in shell:           # 本番でのパスを先に集める（PL/SQL のファイル名と合わせるため）
        load_shell_names(x, p)
    for p in shell:
        load_shell(x, p)
    for p in plsql:
        load_plsql(x, p)
    for p in plsql_scan:
        load_plsql_scan(x, p)
    for p in apex:
        load_apex(x, p)
    match_names(x)
    split_launcher(x)
    if alias:
        x.alias_used, x.alias_missed = apply_alias(x, list(alias))
    follow_objects(x)
    usage = build_usage(x)
    reached = {r["入口"] for r in usage}
    for nid, n in sorted(x.nodes.items()):
        if n["kind"] == "job" and label(x, nid) not in reached:
            x.unmatched.append(["読み書きが見つからないジョブ", n["name"],
                                "このジョブから先に、データを読み書きする処理が見つからない"])
    return x, usage


def main(argv=None):
    ap = argparse.ArgumentParser(description="4 つのキットの出力を突き合わせ、対応表を作る（試作）")
    ap.add_argument("--out", type=Path, required=True)
    for name in ("jp1", "shell", "plsql", "apex"):
        ap.add_argument("--" + name, type=Path, action="append", default=[])
    ap.add_argument("--plsql-scan", type=Path, action="append", default=[],
                    help="scan_plsql.py の出力先（AI が書いたリネージの代わりに、または一緒に使える）")
    ap.add_argument("--alias", type=Path, action="append", default=[],
                    help="対応づけの表（CSV。見出し: 種類, 元の名前, 合わせる名前）。合わなかった名前を人が合わせる")
    a = ap.parse_args(argv)
    for p in a.alias:
        if not p.is_file():
            sys.exit("対応づけの表が見つかりません: %s" % p)
    alias = [r for p in a.alias for r in load_alias(p)]
    given = a.jp1 + a.shell + a.plsql + a.apex + a.plsql_scan
    if not given:
        sys.exit("--jp1 / --shell / --plsql / --plsql-scan / --apex のどれかを指定してください")
    for p in given:
        if not p.is_dir():
            sys.exit("フォルダが見つかりません: %s" % p)
        if a.out.resolve() == p.resolve() or p.resolve() in a.out.resolve().parents:
            sys.exit("出力先をキットの出力の中に置くことはできません: %s" % a.out)
    x, usage = build(a.jp1, a.shell, a.plsql, a.apex, a.plsql_scan, alias)
    both = write(x, usage, a.out)
    if alias:
        print("対応づけの表: %d 行を使った。%d 行は、名前が見つからなかった" % (x.alias_used, x.alias_missed))
    cands = len(read_csv(a.out / "alias_candidates.csv"))
    if cands:
        print("対応づけの候補: %d 件（alias_candidates.csv。確かめて、--alias で渡す）" % cands)
    print("ノード: %d 個 / 関係: %d 本" % (len(x.nodes), len(x.edges)))
    print("データごとの読み書き: %d 行（バッチと画面の両方が触るデータ: %d 個）" % (len(usage), both))
    print("対応が付かなかったもの: %d 件" % len({tuple(r) for r in x.unmatched}))
    print("出力先: %s" % a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
