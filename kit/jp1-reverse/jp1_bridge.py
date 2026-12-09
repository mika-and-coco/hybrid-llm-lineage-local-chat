#!/usr/bin/env python3
"""JP1/AJS3 のユニット定義（ajsprint の出力）を読み、2 つのキットへ渡す形に直す。

  shell-reverse 用 : 起動の一覧（見出し「実行shell」「パラメータ」の CSV）
  plsql-reverse 用 : input/<サブシステム名>/jobnet/<ジョブネット名>.txt

定義ファイルは読むだけで、書き換えない。Python の標準機能だけで動く（3.7 以上）。

使い方:
    python3 -X utf8 jp1_bridge.py <定義のファイルかフォルダ> --out <出力先> [--map <割り当て表.csv>]
"""
import argparse
import csv
import re
import shlex
import sys
from pathlib import Path

# shell-reverse の scan_shell.py と同じ決まりにそろえてある（起動の一覧の読み方、伏せ字）
SHELL_NAMES = {"sh", "bash", "ksh", "ksh93", "pdksh", "mksh", "csh", "tcsh", "zsh", "dash", "ash"}
CRED_NAME = re.compile(r"(?i)(pass(word|wd)?|pwd|secret|token|api_?key|credential)")

GROUP_TYPES = {"g", "mg"}          # ジョブグループ。この下のユニットをファイルに切り出す
PC_TYPES = {"pj", "rp"}            # PC ジョブ。シェルではないので起動の一覧に入れない
MACRO = re.compile(r"\?AJS2[^?\s]*\?")   # JP1 のマクロ変数
SHELL_META = set("|&;<>()$`")      # これを含むコマンド文は、1 本の起動として扱えない
BAD_NAME = re.compile(r'[\\/:*?"<>|\s]')

JOBS_HEAD = ["実行shell", "パラメータ", "ユニット", "種類", "実行ユーザー", "実行ホスト",
             "環境変数の名前", "サブシステム", "取り出し元", "定義ファイル", "行"]
UNITS_HEAD = ["ユニット", "種類", "コメント", "サブシステム", "sc", "te", "prm", "実行ユーザー",
              "実行ホスト", "環境変数の名前", "定義ファイル", "行", "先行", "後続",
              "読み替えていないパラメーター"]
ORDER_HEAD = ["ジョブネット", "先行", "後続", "関連の種類", "定義ファイル", "行"]
SCHEDULE_HEAD = ["ユニット", "種類", "ルール番号", "開始日", "開始時刻", "処理サイクル", "読み替え",
                 "定義ファイル", "行"]
JUDGE_HEAD = ["ユニット", "種類", "終了判定", "警告しきい値", "異常しきい値", "正常になる終了コード",
              "警告になる終了コード", "異常になる終了コード", "自動リトライ", "リトライする終了コード",
              "リトライの最大回数", "リトライの間隔（分）", "保留", "定義ファイル", "行"]
# 中身を読み替えているパラメーター（これ以外は units.csv の「読み替えていないパラメーター」に名前を出す）
KNOWN = {"ty", "cm", "ar", "sd", "st", "cy", "sc", "te", "prm", "env", "ev", "wkp", "un", "ex",
         "jd", "wth", "tho", "abr", "rjs", "rje", "rec", "rei", "ha"}
JUDGE_KEYS = ("jd", "wth", "tho", "abr", "rjs", "rje", "rec", "rei", "ha")
AR = re.compile(r"f=([^,()]+),\s*t=([^,()]+)(?:,\s*(\w+))?")
JD_TEXT = {"nm": "常に正常", "ab": "常に異常", "mdf": "ファイルが更新されたら正常", "exf": "ファイルが作られたら正常"}
CY_UNIT = {"y": "年", "m": "月", "w": "週", "d": "日"}
NOTES_HEAD = ["種類", "ユニット", "内容", "定義ファイル", "行"]
MAP_HEAD = ["ユニット", "サブシステム"]


class Unit:
    def __init__(self, name, parent, source, line, start):
        self.name = name
        self.parent = parent
        self.full = (parent.full if parent else "") + "/" + name
        self.source = source      # 定義ファイル（入力からの相対パス）
        self.line = line          # unit= の行番号
        self.start = start        # unit= の行の先頭の位置
        self.end = None           # 閉じかっこの直後の位置
        self.params = []          # (名前, 値, 行番号)
        self.children = []

    def get(self, key):
        return [v for k, v, _ in self.params if k == key]

    def first(self, key):
        vals = self.get(key)
        return vals[0] if vals else ""

    @property
    def ty(self):
        return self.first("ty")


def decode(data):
    """(テキスト, 文字コード名) を返す。読めなければ (None, 名前)。"""
    if b"\x00" in data[:8192]:
        return None, "binary"
    for enc in ("ascii", "utf-8-sig", "euc_jp", "cp932"):
        try:
            return data.decode(enc), {"utf-8-sig": "utf-8"}.get(enc, enc)
        except UnicodeDecodeError:
            continue
    return None, "不明"


def unquote(value):
    """引用符で囲まれた値の引用符を外し、#" と ## を元の文字に戻す。"""
    v = value.strip()
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        out, i, body = [], 0, v[1:-1]
        while i < len(body):
            if body[i] == "#" and i + 1 < len(body) and body[i + 1] in '"#':
                out.append(body[i + 1])
                i += 2
            else:
                out.append(body[i])
                i += 1
        return "".join(out)
    return v


def parse(text, source, errors):
    """定義の文字から、いちばん外側のユニットのリストを作る。誤りがあっても止まらない。"""
    roots, stack, pending = [], [], None
    pos, line, n = 0, 1, len(text)

    def err(ln, msg):
        errors.append((source, ln, msg))

    while pos < n:
        ch = text[pos]
        if ch == "\n":
            line += 1
            pos += 1
        elif ch.isspace():
            pos += 1
        elif text.startswith("/*", pos):
            end = text.find("*/", pos + 2)
            if end < 0:
                err(line, "閉じていないコメントがある")
                break
            line += text.count("\n", pos, end)
            pos = end + 2
        elif ch == "{":
            pos += 1
            if pending is None:
                err(line, "unit= が無いのに { がある")
            else:
                stack.append(pending)
                pending = None
        elif ch == "}":
            pos += 1
            if pending is not None:
                err(pending.line, "unit=%s の後に { が無い" % pending.name)
                pending = None
            if stack:
                stack.pop().end = pos
            else:
                err(line, "対になる { が無い } がある")
        else:
            # ; までを 1 つの文として読む。引用符の中の ; { } は文の区切りにしない
            start, start_line, quoted, closed = pos, line, False, False
            while pos < n:
                c = text[pos]
                if quoted and c == "#" and pos + 1 < n:
                    line += text[pos + 1] == "\n"
                    pos += 2
                    continue
                if c == '"':
                    quoted = not quoted
                elif not quoted and c == ";":
                    closed = True
                    break
                elif not quoted and c in "{}":
                    break
                if c == "\n":
                    line += 1
                pos += 1
            stmt = text[start:pos].strip()
            if closed:
                pos += 1
            else:
                err(start_line, "文の終わりの ; が無い: " + stmt[:40].replace("\n", " "))
            if pending is not None:
                err(pending.line, "unit=%s の後に { が無い" % pending.name)
                pending = None
            if "=" not in stmt:
                if stmt:
                    err(start_line, "= が無い文: " + stmt[:40].replace("\n", " "))
                continue
            key, value = stmt.split("=", 1)
            key = key.strip()
            if key == "unit":
                name = unquote(re.split(r',(?=(?:[^"]*"[^"]*")*[^"]*$)', value)[0])
                parent = stack[-1] if stack else None
                bol = text.rfind("\n", 0, start) + 1
                pending = Unit(name, parent, source, start_line, bol)
                (parent.children if parent else roots).append(pending)
            elif stack:
                stack[-1].params.append((key, unquote(value), start_line))
            else:
                err(start_line, "ユニットの外にパラメーターがある: " + key)
    if pending is not None:
        err(pending.line, "unit=%s の後に { が無い" % pending.name)
    for u in stack:
        err(u.line, "unit=%s の } が無い" % u.name)
    return roots


def walk(units):
    for u in units:
        yield u
        for c in walk(u.children):
            yield c


def mask_word(word):
    """認証情報らしい値を伏せる（scan_shell.py の mask_param と同じ見分け方）。"""
    m = re.match(r"([\w.$]+)/([^\s@/]+)(@\S+)$", word)
    if m:
        return m.group(1) + "/***" + m.group(3)
    m = re.match(r"(-*[A-Za-z_][\w\-]*)=(.+)$", word)
    if m and CRED_NAME.search(m.group(1)):
        return m.group(1) + "=***"
    return word


def mask(text):
    return " ".join(mask_word(w) for w in text.split())


def one_line(text):
    return " ".join(text.split())


def env_names(unit):
    names = []
    for value in unit.get("env"):
        for ln in value.splitlines():
            m = re.match(r"\s*([A-Za-z_]\w*)=", ln)
            if m and m.group(1) not in names:
                names.append(m.group(1))
    return names


def simple_command(text):
    """コマンド文の 1 行が「シェルを 1 本起動するだけ」なら True。"""
    if SHELL_META & set(text):
        return False
    try:
        words = shlex.split(text)
    except ValueError:
        return False
    while len(words) > 1 and (words[0].rsplit("/", 1)[-1] in SHELL_NAMES or words[0].startswith("-")):
        words = words[1:]
    return bool(words) and "/" in words[0] and "=" not in words[0]


def load_map(path):
    """割り当て表（ユニット, サブシステム）を読む。見出しの行は読み飛ばす。"""
    text, _ = decode(path.read_bytes())
    if text is None:
        sys.exit("割り当て表を読めません: %s" % path)
    table = {}
    for row in csv.reader(text.splitlines()):
        if len(row) < 2 or not row[0].strip() or row[0].strip() == MAP_HEAD[0]:
            continue
        if not row[1].strip():
            sys.exit("割り当て表のサブシステムが空です: %s" % row[0])
        table[row[0].strip().rstrip("/") or "/"] = row[1].strip()
    return table


def subsystem_of(entry, table):
    """切り出すユニットのサブシステム名を決める。(名前, 決め方) を返す。"""
    best = None
    for key in table:
        if entry.full == key or entry.full.startswith(key.rstrip("/") + "/"):
            if best is None or len(key) > len(best):
                best = key
    if best is not None:
        return table[best], "割り当て表"
    if entry.parent is not None:
        return entry.parent.name, "すぐ上のジョブグループの名前"
    return entry.name, "ユニットの名前（上にジョブグループが無い）"


def safe(name):
    return BAD_NAME.sub("_", name) or "_"


def relations(unit):
    """ar= を (先行, 後続, 関連の種類, 行) にする。読めないものは先行を None にする。"""
    out = []
    for key, value, line in unit.params:
        if key == "ar":
            m = AR.search(value)
            if m:
                out.append((m.group(1).strip().strip('"'), m.group(2).strip().strip('"'),
                            m.group(3) or "seq", line))
            else:
                out.append((None, value, "", line))
    return out


def neighbors(unit):
    """上のジョブネットの ar= から、このユニットの先行と後続の名前を集める。"""
    before, after = [], []
    if unit.parent is not None:
        for f, t, _, _ in relations(unit.parent):
            if t == unit.name and f:
                before.append(f)
            if f == unit.name:
                after.append(t)
    return before, after


def rule_of(value):
    """「N,値」を (ルール番号, 値) に分ける。番号が無ければ番号は空。"""
    m = re.match(r"\s*(\d+)\s*,\s*(.+)$", value, re.S)
    return (m.group(1), m.group(2).strip()) if m else ("", value.strip())


def schedule_rows(u):
    """sd= / st= / cy= を、ルール番号ごとの 1 行にまとめる。"""
    rules, order = {}, []
    for key, value, line in u.params:
        if key in ("sd", "st", "cy"):
            num, val = rule_of(value)
            if num not in rules:
                rules[num] = {"sd": [], "st": [], "cy": [], "line": line}
                order.append(num)
            rules[num][key].append(val)
    rows = []
    for num in order:
        r, said = rules[num], []
        for v in r["sd"]:
            if v == "en":
                said.append("実行登録した日を実行日にする")
            elif v == "ud":
                said.append("スケジュールを定義しない")
        for v in r["st"]:
            m = re.match(r"(\+?)(\d{1,2}):?(\d{2})$", v)
            if m:
                hh = int(m.group(2))
                text = "%02d:%s" % (hh - 24 if hh >= 24 else hh, m.group(3))
                said.append(("相対時刻 " if m.group(1) else "") + ("翌日の " if hh >= 24 else "") + text + " に開始")
        for v in r["cy"]:
            m = re.match(r"\(\s*(\d+)\s*,\s*([ymwd])\s*\)$", v)
            if m:
                said.append("%s %sごと" % (m.group(1), CY_UNIT[m.group(2)]))
        rows.append([u.full, u.ty, num or "（番号なし）", " / ".join(r["sd"]), " / ".join(r["st"]),
                     " / ".join(r["cy"]), "、".join(said), u.source, r["line"]])
    return rows


def code_ranges(jd, wth, tho):
    """終了コードの判定を (正常, 警告, 異常) の文字にする。決められなければ None。"""
    if jd in JD_TEXT:
        return JD_TEXT[jd], "", ""
    if jd not in ("", "cod") or not all(v == "" or v.isdigit() for v in (wth, tho)):
        return None
    if wth == "":
        top = int(tho or 0)                      # tho の省略時は 0
        return ("0" if top == 0 else "0〜%d" % top), "無し", "%d 以上" % (top + 1)
    w = int(wth)
    normal = "0" if w == 0 else "0〜%d" % w
    if tho == "":
        return normal, "%d 以上" % (w + 1), "無し"
    t = int(tho)
    if t < w:
        return None
    warn = "無し" if t == w else str(t) if t == w + 1 else "%d〜%d" % (w + 1, t)
    return normal, warn, "%d 以上" % (t + 1)


def judge_row(u):
    jd, wth, tho = u.first("jd"), u.first("wth"), u.first("tho")
    ranges = code_ranges(jd, wth, tho)
    codes = ""
    if u.first("rjs") or u.first("rje"):
        codes = "%s〜%s" % (u.first("rjs") or "?", u.first("rje") or "?")
    row = [u.full, u.ty, jd or "cod（省略）", wth, tho] + list(ranges or ("", "", "")) + [
        u.first("abr") or "n（省略）", codes, u.first("rec"), u.first("rei"), u.first("ha") or "n（省略）",
        u.source, u.line]
    return row, ranges is not None


def other_params(u):
    seen = []
    for key, _, _ in u.params:
        if key not in KNOWN and key not in seen:
            seen.append(key)
    return " ".join(seen)


def find_entries(roots):
    """ジョブグループの下にある、ジョブグループではないユニット（切り出す単位）。"""
    out = []
    for u in roots:
        if u.ty in GROUP_TYPES:
            out.extend(find_entries(u.children))
        else:
            out.append(u)
    return out


def convert(src, table=None):
    """定義を読み、出力する中身をまとめて返す（ファイルには書かない）。"""
    table = table or {}
    files = [src] if src.is_file() else sorted(p for p in src.rglob("*") if p.is_file())
    jobs, units, notes, mapping, jobnets = [], [], [], [], []
    order, schedule, judge = [], [], []
    where = {}      # ユニット -> (サブシステム, 切り出したファイル, 切り出しの最初の行)
    used = {}
    for path in files:
        rel = path.name if src.is_file() else path.relative_to(src).as_posix()
        text, enc = decode(path.read_bytes())
        if text is None:
            notes.append(["読めないファイル", "", "文字コード: " + enc, rel, ""])
            continue
        errors = []
        with_newlines = text      # decode() は改行（CRLF / LF）を変えない
        roots = parse(with_newlines, rel, errors)
        if not roots:
            notes.append(["ユニット定義が無いファイル", "", "unit= が見つからない", rel, ""])
        for _, ln, msg in errors:
            notes.append(["定義の書き方の誤り", "", msg, rel, ln])
        for entry in find_entries(roots):
            sub, how = subsystem_of(entry, table)
            mapping.append([entry.full, sub])
            if entry.end is None:
                notes.append(["切り出せないユニット", entry.full, "} が無いので切り出していない", rel, entry.line])
            else:
                name = safe(entry.name)
                key = (safe(sub), name.lower())
                if key in used:
                    base = name = safe(entry.full.strip("/").replace("/", "__"))
                    count = 2
                    while name == safe(entry.name) or (safe(sub), name.lower()) in used:
                        name = "%s__%d" % (base, count)   # 完全名まで同じ（定義が重複している）
                        count += 1
                    key = (safe(sub), name.lower())
                    notes.append(["同じ名前のジョブネット", entry.full,
                                  "サブシステム %s に同じ名前があるので、ファイル名を %s.txt にした" % (sub, name),
                                  rel, entry.line])
                used[key] = True
                jobnets.append({"sub": safe(sub), "name": name, "unit": entry.full, "how": how,
                                "source": rel, "line": entry.line,
                                "text": with_newlines[entry.start:entry.end]})
                for u in walk([entry]):
                    where[u.full] = (safe(sub), "jobnet/%s.txt" % name, entry.line)
            for u in walk([entry]):
                collect(u, sub, jobs, units, notes)
                names = {c.name for c in u.children}
                for f, t, kind, line in relations(u):
                    if f is None:
                        notes.append(["読めない実行順序", u.full, "ar=" + one_line(t), rel, line])
                        continue
                    order.append([u.full, f, t, kind, rel, line])
                    for name in (f, t):
                        if name not in names:
                            notes.append(["実行順序のユニットが無い", u.full,
                                          "ar= に書かれた %s が、このジョブネットの下に無い" % name, rel, line])
                schedule.extend(schedule_rows(u))
                if u.first("sc") or u.first("te") or any(u.first(k) for k in JUDGE_KEYS):
                    row, ok = judge_row(u)
                    judge.append(row)
                    if not ok:
                        notes.append(["終了判定を読み替えられない", u.full,
                                      "jd=%s wth=%s tho=%s。終了コードの範囲は空にした"
                                      % (u.first("jd"), u.first("wth"), u.first("tho")), rel, u.line])
                    if u.first("ha") == "y":
                        notes.append(["保留のユニット", u.full,
                                      "ha=y。人が解除するまで動かない見込み。運用を JP1 の運用担当に確かめる",
                                      rel, u.line])
        for u in walk(roots):
            if u.ty in GROUP_TYPES:
                units.append([u.full, u.ty, u.first("cm"), "", "", "", "", "", "", "", u.source, u.line,
                              "", "", other_params(u)])
    return {"jobs": jobs, "units": units, "notes": notes, "map": mapping, "jobnets": jobnets,
            "order": order, "schedule": schedule, "judge": judge, "where": where}


def collect(u, sub, jobs, units, notes):
    """ユニット 1 つ分を、一覧と気をつける点に足す。"""
    sc, te, prm = u.first("sc"), u.first("te"), u.first("prm")
    names = " ".join(env_names(u))
    before, after = neighbors(u)
    units.append([u.full, u.ty, u.first("cm"), sub, one_line(sc), mask(te), mask(prm),
                  u.first("un"), u.first("ex"), names, u.source, u.line,
                  " ".join(before), " ".join(after), other_params(u)])

    def note(kind, msg):
        notes.append([kind, u.full, msg, u.source, u.line])

    if not u.ty:
        note("種類が無いユニット", "ty= が無い")
    if not sc and not te:
        return
    if u.ty in PC_TYPES:
        note("起動の一覧に入れていないジョブ", "PC ジョブ（ty=%s）。シェルではないので入れていない: %s"
             % (u.ty, mask(sc or te)))
        return

    def row(shell, params, origin):
        jobs.append([one_line(shell), one_line(params), u.full, u.ty, u.first("un"), u.first("ex"),
                     names, sub, origin, u.source, u.line])

    if sc:
        row(sc, prm, "sc")
    for ln in te.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        if simple_command(ln):
            row(ln, "", "te")
        else:
            note("起動の一覧に入れていないコマンド文",
                 "シェルを 1 本起動するだけの行ではないので入れていない: " + mask(ln))
    if sc and te:
        note("sc と te の両方がある", "どちらが先に動くかは、JP1 の運用担当に確かめる")
    if te and prm and not sc:
        note("te に prm が付いている", "prm は起動の一覧に入れていない: " + mask(prm))
    macros = sorted(set(MACRO.findall(sc + " " + te + " " + prm)))
    if macros:
        note("マクロ変数", "実行のときに JP1 が値を入れる。起動の一覧には名前のまま入れた: " + " ".join(macros))
    if names:
        note("環境変数を渡している", "名前: %s。シェル側で「定義が無い変数」に挙がったら、ここで渡している" % names)
    if u.first("ev"):
        note("環境変数ファイル", "実行先のホストにあるファイルを読む: " + one_line(u.first("ev")))


def write_csv(path, head, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        w.writerows([[str(c).replace("\t", " ") for c in r] for r in rows])


def scan_rows(rows, unit_i, file_i, line_i, where, sub):
    """サブシステム 1 つ分の行を取り出し、ファイルと行を、切り出したファイルのものに直す。"""
    out = []
    for r in rows:
        w = where.get(r[unit_i])
        if w and w[0] == sub:
            r = list(r)
            if isinstance(r[line_i], int):
                r[line_i] = r[line_i] - w[2] + 1
            r[file_i] = w[1]
            out.append(r)
    return out


def write_scan(result, out):
    """plsql-reverse が照合に使う一覧を、サブシステムごとに input/<サブシステム名>/scan/jp1/ へ書く。

    起動の一覧（jobs.csv）は、引数が値のまま入るので置かない。
    """
    where = result["where"]
    for sub in sorted({w[0] for w in where.values()}):
        d = out / "plsql" / "input" / sub / "scan" / "jp1"
        d.mkdir(parents=True, exist_ok=True)
        write_csv(d / "units.csv", UNITS_HEAD, scan_rows(result["units"], 0, 10, 11, where, sub))
        write_csv(d / "order.csv", ORDER_HEAD, scan_rows(result["order"], 0, 4, 5, where, sub))
        write_csv(d / "schedule.csv", SCHEDULE_HEAD, scan_rows(result["schedule"], 0, 7, 8, where, sub))
        write_csv(d / "judgement.csv", JUDGE_HEAD, scan_rows(result["judge"], 0, 13, 14, where, sub))
        write_csv(d / "notes.csv", NOTES_HEAD, scan_rows(result["notes"], 1, 3, 4, where, sub))


def write(result, out):
    write_csv(out / "shell" / "jobs.csv", JOBS_HEAD, result["jobs"])
    by_sub = {}
    for r in result["jobs"]:
        by_sub.setdefault(safe(r[7]), []).append(r)
    for sub, rows in by_sub.items():
        write_csv(out / "shell" / "by_subsystem" / (sub + ".csv"), JOBS_HEAD, rows)
    for j in result["jobnets"]:
        path = out / "plsql" / "input" / j["sub"] / "jobnet" / (j["name"] + ".txt")
        path.parent.mkdir(parents=True, exist_ok=True)
        text = j["text"] if j["text"].endswith("\n") else j["text"] + "\n"
        with path.open("w", encoding="utf-8", newline="") as f:   # 改行は元のまま
            f.write(text)
    write_scan(result, out)
    write_csv(out / "units.csv", UNITS_HEAD, result["units"])
    write_csv(out / "order.csv", ORDER_HEAD, result["order"])
    write_csv(out / "schedule.csv", SCHEDULE_HEAD, result["schedule"])
    write_csv(out / "judgement.csv", JUDGE_HEAD, result["judge"])
    write_csv(out / "notes.csv", NOTES_HEAD, result["notes"])
    write_csv(out / "subsystem_map.csv", MAP_HEAD, result["map"])
    write_csv(out / "jobnet_index.csv", ["サブシステム", "ファイル", "ユニット", "サブシステムの決め方",
                                         "定義ファイル", "行"],
              [[j["sub"], j["name"] + ".txt", j["unit"], j["how"], j["source"], j["line"]]
               for j in result["jobnets"]])


def main(argv=None):
    ap = argparse.ArgumentParser(description="JP1 のユニット定義を、shell-reverse と plsql-reverse へ渡す形に直す")
    ap.add_argument("src", type=Path, help="ユニット定義（ajsprint の出力）のファイルかフォルダ")
    ap.add_argument("--out", type=Path, required=True, help="出力先（空のフォルダ。定義のフォルダの外）")
    ap.add_argument("--map", type=Path, help="割り当て表（CSV。見出し: ユニット, サブシステム）（任意）")
    a = ap.parse_args(argv)
    if not a.src.exists():
        sys.exit("定義が見つかりません: %s" % a.src)
    if a.map and not a.map.is_file():
        sys.exit("割り当て表が見つかりません: %s" % a.map)
    src, out = a.src.resolve(), a.out.resolve()
    if src.is_dir() and (out == src or src in out.parents):
        sys.exit("出力先を定義のフォルダの中に置くことはできません: %s" % a.out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        sys.exit("出力先が空ではありません。空のフォルダか、まだ無いフォルダを指定してください: %s" % a.out)
    result = convert(src, load_map(a.map) if a.map else None)
    if not result["units"]:
        sys.exit("ユニット定義が 1 つも見つかりませんでした: %s" % a.src)
    write(result, out)
    kinds = {}
    for r in result["notes"]:
        kinds[r[0]] = kinds.get(r[0], 0) + 1
    print("ユニット: %d 個" % len(result["units"]))
    print("起動の一覧: %d 行 -> %s" % (len(result["jobs"]), out / "shell" / "jobs.csv"))
    print("ジョブネットの切り出し: %d 個（サブシステム %d 個） -> %s"
          % (len(result["jobnets"]), len({j["sub"] for j in result["jobnets"]}), out / "plsql" / "input"))
    print("実行順序: %d 本 / スケジュール: %d 行 / 終了判定: %d 個 -> order.csv, schedule.csv, judgement.csv"
          % (len(result["order"]), len(result["schedule"]), len(result["judge"])))
    print("気をつける点: %d 件 -> %s" % (len(result["notes"]), out / "notes.csv"))
    for k in sorted(kinds):
        print("  %s: %d 件" % (k, kinds[k]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
