#!/usr/bin/env python3
"""scan_plsql.py - PL/SQL のソースを、実行せずに機械的に読んで一覧にする。AI は使わない。

使い方:
    python3 scan_plsql.py <対象フォルダ> --out <出力先>

対象フォルダ（サブシステムのフォルダか、PL/SQL のフォルダ）の下の .pks .pkb .sql などを読む。
対象フォルダは読むだけで、書き換えない。SQL は実行しない。

出力（<出力先> の下）:
    objects.csv       オブジェクト（パッケージ、プロシージャ、トリガー、ビュー、テーブル、シノニム など）。
                      テーブルには COMMENT ON TABLE の文面も付ける
    subprograms.csv   サブプログラム（パッケージの中のプロシージャとファンクション）
    calls.csv         呼び出し（どの処理が、どのサブプログラムを呼ぶか）
    table_access.csv  テーブルなどの読み書き（どの処理が、何を、どう触るか）
    findings.csv      気をつける所（動的 SQL、COMMIT、WHEN OTHERS、DB リンク など）

文字の並びから拾うので、拾い漏れと拾いすぎがある。特に、文字列を組み立てて実行する SQL の相手は、
文字列に書かれた名前しか拾えない。認証情報らしい値は出さず、場所だけを出す。
"""
import argparse
import bisect
import csv
import re
import sys
from collections import namedtuple
from pathlib import Path

EXTS = {".pks", ".pkb", ".sql", ".pls", ".plb", ".pck", ".prc", ".fnc", ".trg", ".vw", ".tps", ".tpb", ".ddl"}
SKIP_DIRS = {"scan", "data"}

Tok = namedtuple("Tok", "kind text up line")      # kind: id / str / num / sym
END_TOK = Tok("sym", "", "", 0)

TOKEN = re.compile(r"""
  (?P<c1>--[^\n]*)
 |(?P<c2>/\*.*?\*/)
 |(?P<q>[nN]?[qQ]'(?:\[.*?\]|\{.*?\}|\(.*?\)|<.*?>|(?P<d>[^\s\[\{\(<]).*?(?P=d))')
 |(?P<s>[nN]?'(?:[^']|'')*')
 |(?P<qi>"[^"\n]*")
 |(?P<id>[^\W\d][\w$#]*)
 |(?P<num>\d+(?:\.\d+)?)
 |(?P<sym>:=|=>|\|\||\.\.|<>|!=|<=|>=|\*\*|\S)
""", re.S | re.X)

# SQL*Plus の命令の行。PL/SQL の文ではないので、読むときは空行として扱う
PLUS = re.compile(r"^\s*((prompt|rem|remark|spool|whenever|define|undefine|column|show|connect|conn|accept|pause|"
                  r"ttitle|btitle|host|variable|print|exit|quit)\b|set\s+(serveroutput|serverout|echo|feedback|feed|"
                  r"heading|head|verify|termout|term|pagesize|pages|linesize|lines|trimspool|trims|trimout|define|timing|"
                  r"time|sqlblanklines|newpage|long|longchunksize|colsep|autocommit|autotrace|scan|escape|tab|wrap|null|"
                  r"numwidth|numformat|sqlprompt|arraysize|underline|markup|errorlogging|exitcommit)\b)", re.I)
PLUS_KEEP = re.compile(r"^\s*(exit\s+when\b|exit\s*;|exit\s+\w+\s*;)", re.I)   # PL/SQL の EXIT は残す
INCLUDE = re.compile(r"^\s*(@@?|start\s+)\s*(\S+)", re.I)
CONNECT = re.compile(r"^\s*conn(ect)?\s+\S", re.I)

MODS = {"OR", "REPLACE", "AND", "RESOLVE", "COMPILE", "NO", "FORCE", "EDITIONABLE", "NONEDITIONABLE", "PUBLIC",
        "GLOBAL", "PRIVATE", "TEMPORARY", "UNIQUE", "BITMAP", "SHARED"}
NOT_TABLE = {"SELECT", "TABLE", "LATERAL", "ONLY", "THE", "XMLTABLE", "JSON_TABLE", "UNNEST", "WITH", "VALUES",
             "SET", "WHERE", "DUAL"}
FROM_STOP = {"WHERE", "GROUP", "ORDER", "HAVING", "CONNECT", "START", "UNION", "MINUS", "INTERSECT", "EXCEPT",
             "FOR", "RETURNING", "LOOP", "MODEL", "FETCH", "OFFSET", "WINDOW", "THEN", "BULK", "INTO", "USING",
             "WHEN", "SELECT", "BEGIN", "END", "IS", "AS"}
NOT_FROM_FUNC = {"EXTRACT", "TRIM", "SUBSTRING", "OVERLAY"}
COLLECTION = {"COUNT", "EXISTS", "DELETE", "EXTEND", "FIRST", "LAST", "NEXT", "PRIOR", "TRIM", "LIMIT"}
BUILTIN = re.compile(r"^(DBMS_|UTL_|APEX_|HTP$|HTF$|OWA|SYS$|CTX_|SDO_|WWV_|STANDARD$)")
OUTSIDE = {"UTL_HTTP": "外部とのやり取り", "UTL_SMTP": "外部とのやり取り", "UTL_TCP": "外部とのやり取り",
           "UTL_MAIL": "外部とのやり取り", "DBMS_PIPE": "外部とのやり取り", "DBMS_AQ": "外部とのやり取り",
           "DBMS_JOB": "ジョブの登録", "DBMS_SCHEDULER": "ジョブの登録", "UTL_FILE": "ファイル入出力",
           "DBMS_SQL": "動的 SQL", "DBMS_LOCK": "ロック・待ち"}
STATEMENT_START = {";", "BEGIN", "THEN", "ELSE", "LOOP", "EXEC", "EXECUTE", "CALL", "DECLARE", ""}
SCRIPT_START = {"SELECT", "INSERT", "UPDATE", "DELETE", "MERGE", "TRUNCATE", "LOCK", "WITH", "COMMIT", "ROLLBACK",
                "EXEC", "EXECUTE", "CALL", "SAVEPOINT"}
STR_SQL = re.compile(r"\b(INSERT\s+INTO|MERGE\s+INTO|DELETE\s+FROM|TRUNCATE\s+TABLE|CREATE\s+TABLE|DROP\s+TABLE|"
                     r"UPDATE|FROM|JOIN)(?:\s+([A-Z_][\w$#]*(?:\.[A-Z_][\w$#]*)?)(@[\w.$#]+)?|\s*$)")
STR_OP = {"INSERT": "INSERT", "MERGE": "MERGE", "DELETE": "DELETE", "TRUNCATE": "TRUNCATE", "CREATE": "CREATE",
          "DROP": "DROP", "UPDATE": "UPDATE", "FROM": "SELECT", "JOIN": "SELECT"}


# ---------- 読み込みと字句 ----------

def decode(data):
    if b"\x00" in data[:8192]:
        return None
    for enc in ("ascii", "utf-8-sig", "euc_jp", "cp932"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return None


def tokenize(text, first_line=1):
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    out = []
    for m in TOKEN.finditer(text):
        kind = m.lastgroup
        if kind in ("c1", "c2"):
            continue
        if kind == "d":
            kind = "q"
        line = first_line + bisect.bisect_right(starts, m.start()) - 1
        t = m.group(0)
        if kind == "q":
            body = t[t.index("'") + 2:-2]
            out.append(Tok("str", body, body.upper(), line))
        elif kind == "s":
            body = t[t.index("'") + 1:-1].replace("''", "'")
            out.append(Tok("str", body, body.upper(), line))
        elif kind == "qi":
            out.append(Tok("id", t[1:-1], t[1:-1].upper(), line))
        elif kind == "id":
            out.append(Tok("id", t, t.upper(), line))
        else:
            out.append(Tok(kind, t, t.upper(), line))
    return out


def chunks_of(text, notes):
    """「/」だけの行で区切る。SQL*Plus の命令の行は空行にする。[(最初の行番号, テキスト)]"""
    out, buf, first = [], [], 1
    for n, line in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"), 1):
        if line.strip() == "/":
            out.append((first, "\n".join(buf)))
            buf, first = [], n + 1
            continue
        m = INCLUDE.match(line)
        if m and not buf_open(buf):
            notes.append(("取り込み", m.group(2).rstrip(";"), n))
            line = ""
        elif PLUS.match(line) and not PLUS_KEEP.match(line):
            if CONNECT.match(line):
                notes.append(("認証情報", "接続の命令（値は出さない）", n))
            line = ""
        buf.append(line)
    out.append((first, "\n".join(buf)))
    return out


def buf_open(buf):
    """書きかけの文の途中か（@ で始まる行を、取り込みと取り違えないため）。"""
    for line in reversed(buf):
        s = line.split("--")[0].strip()
        if s:
            return not s.endswith(";")
    return False


# ---------- 構造 ----------

class Unit:
    def __init__(self, name, kind, file, tokens, package="", target=""):
        self.name, self.kind, self.file, self.tokens = name, kind, file, tokens
        self.package, self.target = package, target

    @property
    def lines(self):
        return (self.tokens[0].line, self.tokens[-1].line) if self.tokens else (0, 0)


def name_at(toks, i):
    """i から [スキーマ.]名前[@リンク] を読む。(名前の部品, リンク, 次の位置)。名前でなければ None。"""
    if i >= len(toks) or toks[i].kind != "id":
        return None
    parts = [toks[i].up]
    i += 1
    while i + 1 < len(toks) and toks[i].text == "." and toks[i + 1].kind == "id":
        parts.append(toks[i + 1].up)
        i += 2
    link = ""
    if i + 1 < len(toks) and toks[i].text == "@" and toks[i + 1].kind == "id":
        link = toks[i + 1].up
        i += 2
        while i + 1 < len(toks) and toks[i].text == "." and toks[i + 1].kind == "id":
            link += "." + toks[i + 1].up
            i += 2
    return parts, link, i


def header_end(toks, i):
    """PROCEDURE / FUNCTION の見出しの終わり。(本体があるか, 見出しの次の位置, 引数の文字)"""
    depth, j, params = 0, i + 2, []
    while j < len(toks):
        t = toks[j]
        if t.text == "(":
            depth += 1
        elif t.text == ")":
            depth -= 1
        elif depth == 0 and t.text == ";":
            return False, j + 1, " ".join(params)
        elif depth == 0 and t.up in ("IS", "AS") and t.kind == "id":
            nxt = toks[j + 1].up if j + 1 < len(toks) else ""
            if nxt in ("LANGUAGE", "EXTERNAL"):
                while j < len(toks) and toks[j].text != ";":
                    j += 1
                return False, j + 1, " ".join(params)
            return True, j + 1, " ".join(params)
        if depth > 0 or t.text == ")":
            params.append(t.text if t.kind != "str" else "'…'")
        j += 1
    return False, j, " ".join(params)


def split_body(toks, start, on_sub, on_decl):
    """パッケージ本体（start は IS/AS の次）を、サブプログラムごとに分ける。"""
    depth, pending, cur, k, decl = 0, 0, None, start, []
    n = len(toks)
    while k < n:
        t = toks[k]
        prev = toks[k - 1] if k else END_TOK
        up = t.up if t.kind == "id" and prev.text != "$" else ""
        if up in ("PROCEDURE", "FUNCTION") and depth == 0 and k + 1 < n and toks[k + 1].kind == "id":
            body, nxt, params = header_end(toks, k)
            if cur is None:
                if body:
                    cur = {"name": toks[k + 1].up, "kind": up.lower(), "start": k, "params": params}
                k = nxt
                continue
            if body:
                pending += 1
            k = nxt
            continue
        if up == "BEGIN":
            if depth == 0 and cur is None:
                cur = {"name": "#init", "kind": "init", "start": k, "params": ""}
            depth += 1
        elif up == "CASE" and prev.up != "END":
            depth += 1
        elif up == "END":
            nxt = toks[k + 1].up if k + 1 < n else ""
            if nxt in ("IF", "LOOP"):
                k += 2
                continue
            depth -= 1
            if nxt == "CASE":
                k += 1
            if depth < 0:
                break
            if depth == 0 and cur is not None:
                if pending:
                    pending -= 1
                else:
                    end = k
                    while end < n and toks[end].text != ";":
                        end += 1
                    on_sub(cur, toks[cur["start"]:end + 1])
                    cur, k = None, end + 1
                    continue
        elif cur is None and depth == 0:
            decl.append(t)
        k += 1
    if cur is not None:                       # END が足りない。残りを全部その処理として扱う
        on_sub(cur, toks[cur["start"]:])
    if decl:
        on_decl(decl)


def block_end(toks, i):
    """i（DECLARE か BEGIN）から始まる無名ブロックの終わりの次の位置。"""
    depth, pending, seen, k, n = 0, 0, False, i, len(toks)
    while k < n:
        t = toks[k]
        up = t.up if t.kind == "id" else ""
        if up in ("PROCEDURE", "FUNCTION") and depth == 0 and not seen:
            body, nxt, _ = header_end(toks, k)
            pending += 1 if body else 0
            k = nxt
            continue
        if up == "BEGIN":
            depth += 1
            if depth == 1 and not pending:
                seen = True
        elif up == "CASE" and toks[k - 1].up != "END":
            depth += 1
        elif up == "END":
            nxt = toks[k + 1].up if k + 1 < n else ""
            if nxt in ("IF", "LOOP"):
                k += 2
                continue
            depth -= 1
            if nxt == "CASE":
                k += 1
            if depth == 0:
                if seen:
                    while k < n and toks[k].text != ";":
                        k += 1
                    return k + 1
                pending = max(0, pending - 1)
        k += 1
    return n


def statement_end(toks, i):
    depth = 0
    while i < len(toks):
        if toks[i].text == "(":
            depth += 1
        elif toks[i].text == ")":
            depth -= 1
        elif toks[i].text == ";" and depth <= 0:
            return i + 1
        i += 1
    return i


class Scan:
    def __init__(self):
        self.objects, self.subs, self.units, self.notes = [], [], [], []
        self.packages, self.standalone, self.defined, self.public = {}, set(), {}, {}
        self.comments = {}                        # COMMENT ON TABLE の文面（テーブルの日本語の名前）

    def read_file(self, path, rel):
        text = decode(path.read_bytes())
        if text is None:
            self.notes.append(("", "読めないファイル", "文字コードが分からないか、テキストではない", rel, 0))
            return
        plus = []
        script = []
        for first, body in chunks_of(text, plus):
            toks = tokenize(body, first)
            self.read_chunk(toks, rel, script)
        for kind, detail, line in plus:
            self.notes.append((rel, kind, detail, rel, line))
        if script:
            self.units.append(Unit(rel, "script", rel, script))
            self.objects.append([rel, "script", rel, "", script[0].line, script[-1].line, ""])

    def add_object(self, rel, kind, name, target, toks, note=""):
        self.objects.append([rel, kind, name, target, toks[0].line, toks[-1].line, note])
        if kind in ("table", "view", "synonym", "sequence", "materialized view"):
            self.defined[name] = kind if kind != "synonym" else "synonym→" + target

    def read_chunk(self, toks, rel, script):
        i, n = 0, len(toks)
        while i < n:
            t = toks[i]
            if t.up == "CREATE" and t.kind == "id":
                j = i + 1
                while j < n and toks[j].up in MODS:
                    j += 1
                kind = toks[j].up if j < n else ""
                if kind in ("PACKAGE", "TYPE") and j + 1 < n and toks[j + 1].up == "BODY":
                    kind, j = kind + " BODY", j + 1
                elif kind == "MATERIALIZED" and j + 1 < n and toks[j + 1].up == "VIEW":
                    kind, j = "MATERIALIZED VIEW", j + 1
                elif kind == "DATABASE" and j + 1 < n and toks[j + 1].up == "LINK":
                    kind, j = "DATABASE LINK", j + 1
                got = name_at(toks, j + 1)
                if got is None:
                    i = statement_end(toks, i)
                    continue
                name = got[0][-1]
                if kind in ("PACKAGE", "PACKAGE BODY", "PROCEDURE", "FUNCTION", "TRIGGER", "TYPE BODY"):
                    self.read_plsql(kind, name, toks[i:], j + 1 - i, rel)
                    return
                end = statement_end(toks, i)
                part = toks[i:end]
                self.read_ddl(kind, name, part, got[2] - i, rel)
                i = end
            elif t.up in ("DECLARE", "BEGIN") and t.kind == "id":
                end = block_end(toks, i)
                script += toks[i:end] + [Tok("sym", ";", ";", toks[end - 1].line)]
                i = end
            elif t.up in ("EXEC", "EXECUTE") and t.kind == "id" and (i + 1 >= n or toks[i + 1].up != "IMMEDIATE"):
                end = i + 1                       # SQL*Plus の EXEC は、行の終わりまで
                while end < n and toks[end].line == t.line and toks[end].text != ";":
                    end += 1
                script += toks[i:end] + [Tok("sym", ";", ";", t.line)]
                i = end + (1 if end < n and toks[end].text == ";" else 0)
            else:
                end = statement_end(toks, i)
                if t.up == "COMMENT" and i + 5 < n and toks[i + 2].up in ("TABLE", "MATERIALIZED"):
                    got = name_at(toks, i + (4 if toks[i + 2].up == "MATERIALIZED" else 3))
                    if got and got[2] + 1 < n and toks[got[2]].up == "IS" and toks[got[2] + 1].kind == "str":
                        self.comments[got[0][-1]] = toks[got[2] + 1].text
                if t.up in SCRIPT_START:
                    script += toks[i:end]
                    if script[-1].text != ";":
                        script.append(Tok("sym", ";", ";", script[-1].line))
                i = end

    def read_ddl(self, kind, name, toks, after_name, rel):
        low = kind.lower()
        if kind in ("VIEW", "MATERIALIZED VIEW"):
            k = next((x for x in range(after_name, len(toks) - 1)
                      if toks[x].up == "AS" and toks[x + 1].up in ("SELECT", "WITH", "(")), None)
            self.add_object(rel, low, name, "", toks)
            if k is not None:
                self.units.append(Unit(name, low, rel, toks[k + 1:]))
        elif kind == "SYNONYM":
            k = next((x for x in range(after_name, len(toks)) if toks[x].up == "FOR"), None)
            got = name_at(toks, k + 1) if k is not None else None
            target = (".".join(got[0]) + ("@" + got[1] if got[1] else "")) if got else ""
            self.add_object(rel, "synonym", name, target, toks)
        elif kind == "TABLE":
            self.add_object(rel, "table", name, "", toks)
            k = next((x for x in range(after_name, len(toks) - 1)
                      if toks[x].up == "AS" and toks[x + 1].up in ("SELECT", "WITH")), None)
            if k is not None:
                self.units.append(Unit(rel, "script", rel, toks[k + 1:]))
        elif kind == "INDEX":
            k = next((x for x in range(after_name, len(toks)) if toks[x].up == "ON"), None)
            got = name_at(toks, k + 1) if k is not None else None
            self.add_object(rel, "index", name, got[0][-1] if got else "", toks)
        elif kind == "DATABASE LINK":
            self.add_object(rel, "database link", name, "", toks)
            if any(x.up == "IDENTIFIED" for x in toks):
                self.notes.append((name, "認証情報", "DB リンクの定義（値は出さない）", rel, toks[0].line))
        elif kind in ("SEQUENCE", "DIRECTORY", "TYPE"):
            self.add_object(rel, low, name, "", toks)

    def read_plsql(self, kind, name, toks, name_i, rel):
        low = kind.lower()
        if kind == "PACKAGE":
            self.add_object(rel, "package", name, "", toks)
            pub = self.public.setdefault(name, set())
            for k in range(len(toks) - 1):
                if toks[k].up in ("PROCEDURE", "FUNCTION") and toks[k + 1].kind == "id":
                    pub.add(toks[k + 1].up)
            self.packages.setdefault(name, set()).update(pub)
            return
        if kind == "PACKAGE BODY":
            self.add_object(rel, "package body", name, "", toks)
            start = next((k + 1 for k in range(name_i, len(toks)) if toks[k].up in ("IS", "AS")), len(toks))
            names = self.packages.setdefault(name, set())

            def on_sub(cur, part):
                if cur["kind"] != "init":
                    names.add(cur["name"])
                    self.subs.append([name + "." + cur["name"], name, cur["name"], cur["kind"], cur["params"][:300],
                                      rel, part[0].line, part[-1].line])
                self.units.append(Unit(name + "." + cur["name"], cur["kind"], rel, part, package=name))

            def on_decl(part):
                self.units.append(Unit(name + ".#decl", "declaration", rel, part, package=name))
            split_body(toks, start, on_sub, on_decl)
            return
        if kind == "TRIGGER":
            on = next((k for k in range(name_i, len(toks)) if toks[k].up == "ON"), None)
            got = name_at(toks, on + 1) if on is not None else None
            target = got[0][-1] if got else ""
            events = " ".join(t.up for t in toks[name_i + 1:on or name_i + 1]
                              if t.up in ("BEFORE", "AFTER", "INSTEAD", "INSERT", "UPDATE", "DELETE", "OR"))
            each = "行ごと" if any(toks[k].up == "EACH" and toks[k + 1].up == "ROW" for k in range(len(toks) - 1)) else "文ごと"
            self.add_object(rel, "trigger", name, target, toks, "%s（%s）" % (events, each))
            body = next((k for k in range(on or name_i, len(toks)) if toks[k].up in ("DECLARE", "BEGIN")), len(toks))
            self.units.append(Unit(name, "trigger", rel, toks[body:], target=target))
            return
        self.add_object(rel, low, name, "", toks)
        if kind in ("PROCEDURE", "FUNCTION"):
            self.standalone.add(name)
            _, nxt, params = header_end(toks, name_i - 1)
            self.subs.append([name, "", name, low, params[:300], rel, toks[0].line, toks[-1].line])
            self.units.append(Unit(name, low, rel, toks[nxt:]))
        else:
            self.units.append(Unit(name, low, rel, toks))


# ---------- 中身の読み取り ----------

def analyze(unit, scan):
    """(読み書き, 呼び出し, 気をつける所)。読み書き: (名前の部品, リンク, 操作, 書かれ方, 行)。"""
    toks, n = unit.tokens, len(unit.tokens)
    acc, calls, finds = [], [], []
    local = scan.packages.get(unit.package, set()) if unit.package else set()
    cte = set()
    for k in range(n - 3):
        if toks[k].up in ("WITH", ",") and toks[k + 1].kind == "id" and toks[k + 2].up == "AS" and toks[k + 3].text == "(":
            cte.add(toks[k + 1].up)
    dynamic = any((toks[k].up == "EXECUTE" and k + 1 < n and toks[k + 1].up == "IMMEDIATE") or toks[k].up == "DBMS_SQL"
                  for k in range(n)) or any(
        toks[k].up == "OPEN" and k + 3 < n and toks[k + 2].up == "FOR"
        and toks[k + 3].up not in ("SELECT", "WITH", "(") for k in range(n))

    def tk(k):
        return toks[k] if 0 <= k < n else END_TOK

    def ref(k, op):
        """k の位置の名前を、op の相手として記録する。次の位置を返す。"""
        if tk(k).kind != "id" or tk(k).up in NOT_TABLE:
            return k
        parts, link, nxt = name_at(toks, k)
        if tk(nxt).text == "(" and op == "SELECT":   # 表を返すファンクション
            return k
        if len(parts) == 1 and parts[0] in cte:
            return nxt
        acc.append((parts, link, op, "static", toks[k].line))
        if link:
            finds.append(("DB リンク", "%s@%s" % (".".join(parts), link), toks[k].line))
        return nxt

    def from_list(k, op="SELECT"):
        """FROM（k はその次）に並ぶ表を読む。"""
        j = ref(k, op)
        d = 0
        while j < n:
            t = toks[j]
            if t.text == "(":
                d += 1
            elif t.text == ")":
                if d == 0:
                    return
                d -= 1
            elif d == 0:
                if t.text == ";" or (t.kind == "id" and t.up in FROM_STOP):
                    return
                if t.text == "," or t.up == "JOIN":
                    j = ref(j + 1, op)
                    continue
            j += 1

    stack, merge = [], False
    for k in range(n):
        t = toks[k]
        prev, nxt = tk(k - 1), tk(k + 1)
        if t.text == "(":
            stack.append(prev.up if prev.kind == "id" else "")
            continue
        if t.text == ")":
            if stack:
                stack.pop()
            continue
        if t.text == ";":
            merge = False
            continue
        if t.kind == "str":
            if dynamic and len(t.text) >= 5:
                for m in STR_SQL.finditer(t.up):
                    op = STR_OP[m.group(1).split()[0]]
                    if m.group(2) is None:
                        finds.append(("テーブル名を組み立てている", "%s の相手が文字列の外にある" % " ".join(m.group(1).split()), t.line))
                    elif m.group(2) not in NOT_TABLE:
                        acc.append((m.group(2).split("."), (m.group(3) or "")[1:], op, "string", t.line))
            continue
        if t.kind != "id" or prev.text == "$":
            continue
        up = t.up
        # ---- SQL の相手
        if up == "FROM":
            if prev.up == "DELETE" or (stack and stack[-1] in NOT_FROM_FUNC):
                pass
            else:
                from_list(k + 1)
        elif up == "INSERT" and prev.up not in ("BEFORE", "AFTER", "OR", "OF"):
            j = k + 1
            if tk(j).up in ("ALL", "FIRST"):
                j += 1
            if tk(j).up == "INTO":
                ref(j + 1, "INSERT")
        elif up == "UPDATE" and prev.up not in ("FOR", "BEFORE", "AFTER", "OR", "OF", "THEN", "ON") and prev.text != ".":
            got = name_at(toks, k + 1)
            if got and tk(k + 1).up not in ("SET", "OF", "ON", "OR") and any(tk(x).up == "SET" for x in range(got[2], got[2] + 3)):
                ref(k + 1, "UPDATE")
        elif up == "DELETE" and prev.up not in ("BEFORE", "AFTER", "OR", "OF", "ON", "THEN") and prev.text != ".":
            j = k + 2 if nxt.up == "FROM" else k + 1
            if tk(j).kind == "id" and tk(j).up not in ("WHERE", "OR", "ON", "CASCADE", "SET"):
                ref(j, "DELETE")
        elif up == "MERGE" and nxt.up == "INTO":
            ref(k + 2, "MERGE")
            merge = True
        elif up == "USING" and merge:
            ref(k + 1, "SELECT")
        elif up == "TRUNCATE" and nxt.up == "TABLE":
            ref(k + 2, "TRUNCATE")
        elif up == "LOCK" and nxt.up == "TABLE":
            ref(k + 2, "LOCK")
        elif up in ("NEXTVAL", "CURRVAL") and prev.text == ".":
            j = k - 2
            parts = [tk(j).up]
            while tk(j - 1).text == "." and tk(j - 2).kind == "id":
                parts.insert(0, tk(j - 2).up)
                j -= 2
            acc.append((parts, "", up, "static", t.line))
        # ---- 気をつける所
        if up == "EXECUTE" and nxt.up == "IMMEDIATE":
            finds.append(("動的 SQL", "EXECUTE IMMEDIATE", t.line))
        elif up == "OPEN" and tk(k + 2).up == "FOR" and tk(k + 3).up not in ("SELECT", "WITH", "("):
            finds.append(("動的 SQL", "OPEN … FOR（文字列か変数）", t.line))
        elif up == "COMMIT" and prev.text != ".":
            finds.append(("COMMIT", "", t.line))
        elif up == "ROLLBACK" and prev.text != ".":
            finds.append(("ROLLBACK", "TO " + tk(k + 3 if tk(k + 2).up == "SAVEPOINT" else k + 2).text
                          if nxt.up == "TO" else "", t.line))
        elif up == "SAVEPOINT" and prev.up not in ("TO",) and nxt.kind == "id":
            finds.append(("SAVEPOINT", nxt.text, t.line))
        elif up == "OTHERS" and prev.up == "WHEN":
            if nxt.up == "THEN" and tk(k + 2).up == "NULL" and tk(k + 3).text == ";":
                finds.append(("WHEN OTHERS THEN NULL", "例外を捨てている", t.line))
            else:
                finds.append(("WHEN OTHERS", "", t.line))
        elif up == "AUTONOMOUS_TRANSACTION":
            finds.append(("自律トランザクション", "PRAGMA AUTONOMOUS_TRANSACTION", t.line))
        elif up == "RAISE_APPLICATION_ERROR":
            code = "".join(tk(x).text for x in (k + 2, k + 3) if tk(x).text == "-" or tk(x).kind == "num")
            finds.append(("RAISE_APPLICATION_ERROR", code, t.line))
        elif up == "IDENTIFIED" and nxt.up == "BY":
            finds.append(("認証情報", "IDENTIFIED BY（値は出さない）", t.line))
        # ---- 呼び出し
        if prev.text == "." or prev.up in ("PROCEDURE", "FUNCTION", "END", "PACKAGE", "BODY", "TRIGGER", "TYPE"):
            continue
        got = name_at(toks, k)
        parts, link, after = got
        if link:
            if tk(after).text == "(" and len(parts) >= 2 and prev.up not in ("INTO", "FROM", "JOIN", "UPDATE", "USING", "TABLE"):
                calls.append((".".join(parts[-2:]) + "@" + link, "dblink", t.line))
            continue
        if len(parts) >= 2 and parts[-2] in scan.packages and parts[-1] in scan.packages[parts[-2]]:
            calls.append((parts[-2] + "." + parts[-1], "input", t.line))
        elif len(parts) == 1 and up in local and (tk(after).text in ("(", ";") or prev.text == ":="):
            calls.append((unit.package + "." + up, "input", t.line))
        elif len(parts) == 1 and up in scan.standalone and tk(after).text in ("(", ";") \
                and prev.up not in ("FROM", "INTO", "UPDATE", "JOIN", "TABLE"):
            calls.append((up, "input", t.line))
        elif 2 <= len(parts) <= 3 and parts[-1] not in COLLECTION:
            pkg = parts[-2]
            if pkg in OUTSIDE and (pkg != "DBMS_SQL" or parts[-1] == "PARSE"):
                finds.append((OUTSIDE[pkg], pkg + "." + parts[-1], t.line))
            if BUILTIN.match(parts[0]) or BUILTIN.match(pkg):
                if tk(after).text in ("(", ";"):
                    calls.append((pkg + "." + parts[-1], "builtin", t.line))
            elif tk(after).text == "(" and (prev.up in STATEMENT_START or prev.text == ":=") and prev.kind != "str":
                d, j = 0, after
                while j < n:                       # 対応する ) の次が := や . なら、配列への代入
                    if toks[j].text == "(":
                        d += 1
                    elif toks[j].text == ")":
                        d -= 1
                        if d == 0:
                            break
                    j += 1
                if tk(j + 1).text not in (":=", "."):
                    calls.append((pkg + "." + parts[-1], "missing", t.line))
            elif tk(after).text == ";" and prev.up in STATEMENT_START and prev.kind != "str" and len(parts) == 2:
                calls.append((pkg + "." + parts[-1], "missing", t.line))
    return acc, calls, finds


# ---------- 出力 ----------

def write_csv(path, head, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        w.writerows([[str(c).replace("\t", " ").replace("\n", " ") for c in r] for r in rows])


def merge_rows(items):
    """同じ中身の行をまとめて、(中身, 最初の行, 回数, 行の並び) にする。"""
    order, seen = [], {}
    for key, line in items:
        if key not in seen:
            seen[key] = []
            order.append(key)
        if line not in seen[key]:
            seen[key].append(line)
    for key in order:
        lines = seen[key]
        yield key, lines[0], len(lines), " ".join(str(x) for x in lines[:20]) + (" …" if len(lines) > 20 else "")


def run(src, out):
    scan = Scan()
    files = [src] if src.is_file() else sorted(
        p for p in src.rglob("*") if p.is_file() and p.suffix.lower() in EXTS
        and not (set(p.relative_to(src).parts[:-1]) & SKIP_DIRS) and out not in p.parents)
    # パッケージの仕様を先に読む（呼び出しの相手を見分けるため）
    files.sort(key=lambda p: (p.suffix.lower() not in (".pks", ".tps"), p.as_posix()))
    for p in files:
        scan.read_file(p, p.name if src.is_file() else p.relative_to(src).as_posix())
    scan.objects.sort(key=lambda r: (r[0], r[4]))
    acc_rows, call_rows, find_rows = [], [], []
    for file, kind, detail, rel, line in scan.notes:
        find_rows.append([file, kind, detail, rel, line])
    for u in sorted(scan.units, key=lambda u: (u.file, u.lines[0])):
        acc, calls, finds = analyze(u, scan)
        for (parts, link, op, how), line, count, lines in merge_rows(
                ((tuple(a[0]), a[1], a[2], a[3]), a[4]) for a in acc):
            name = parts[-1]
            acc_rows.append([u.name, name, ".".join(parts[:-1]), op, how, link, scan.defined.get(name, ""),
                             u.file, line, count, lines])
        for (callee, kind), line, count, lines in merge_rows(((c[0], c[1]), c[2]) for c in calls):
            call_rows.append([u.name, callee, kind, u.file, line, count, lines])
        for (kind, detail), line, count, lines in merge_rows(((f[0], f[1]), f[2]) for f in finds):
            find_rows.append([u.name, kind, detail, u.file, line if count == 1 else lines])
    for row in scan.subs:
        pkg = row[1]
        row.insert(4, "" if not pkg else "public" if row[2] in scan.public.get(pkg, set()) else "private")
    for row in scan.objects:
        row.append(scan.comments.get(row[2], "") if row[1] in ("table", "view", "materialized view") else "")
    write_csv(out / "objects.csv", ["file", "kind", "name", "target", "line_start", "line_end", "note", "comment"],
              scan.objects)
    write_csv(out / "subprograms.csv", ["unit", "package", "name", "kind", "scope", "params", "file", "line_start",
                                        "line_end"], scan.subs)
    write_csv(out / "calls.csv", ["caller", "callee", "callee_kind", "file", "line", "count", "lines"], call_rows)
    write_csv(out / "table_access.csv", ["unit", "object", "schema", "op", "how", "dblink", "defined", "file", "line",
                                         "count", "lines"], acc_rows)
    write_csv(out / "findings.csv", ["unit", "kind", "detail", "file", "line"], find_rows)
    return {"files": len(files), "objects": len(scan.objects), "subprograms": len(scan.subs),
            "calls": len(call_rows), "table_access": len(acc_rows), "findings": len(find_rows)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="PL/SQL のソースを、実行せずに機械的に読んで一覧にする")
    ap.add_argument("src", type=Path, help="サブシステムのフォルダ、PL/SQL のフォルダ、または 1 つのファイル")
    ap.add_argument("--out", type=Path, required=True, help="出力先のフォルダ")
    a = ap.parse_args(argv)
    if not a.src.exists():
        sys.exit("対象が見つかりません: %s" % a.src)
    got = run(a.src.resolve(), a.out.resolve())
    if not got["files"]:
        sys.exit("PL/SQL のファイル（%s）が 1 つも見つかりませんでした: %s" % (" ".join(sorted(EXTS)), a.src))
    print("読んだファイル: %(files)d。オブジェクト: %(objects)d、サブプログラム: %(subprograms)d、"
          "呼び出し: %(calls)d、読み書き: %(table_access)d、気をつける所: %(findings)d" % got)
    print("作成: %s" % a.out)


if __name__ == "__main__":
    main()
