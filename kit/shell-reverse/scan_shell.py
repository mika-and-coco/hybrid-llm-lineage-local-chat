#!/usr/bin/env python3
"""scan_shell.py - シェルスクリプト群の読み取り専用の棚卸しツール。

対象フォルダを読むだけで、何も実行せず、対象フォルダには何も書き込まない。
出力（CSV / JSON / Mermaid）は --out で指定した別フォルダに書く。

使い方:
    python scan_shell.py <対象フォルダ> --out <出力フォルダ> [--utf8-copy <UTF-8写しの出力先>]
"""
import argparse
import csv
import json
import re
import shlex
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from pathlib import Path

SHELL_EXT = {".sh": "sh", ".bash": "bash", ".ksh": "ksh", ".csh": "csh", ".tcsh": "csh"}
SHELL_NAMES = {"sh", "bash", "ksh", "ksh93", "pdksh", "mksh", "csh", "tcsh", "zsh", "dash", "ash"}
CSH_FAMILY = {"csh", "tcsh"}

# 外部コマンドの見張りリスト（コマンド名 -> 分類）
COMMANDS = {
    **dict.fromkeys(["sqlplus", "sqlldr", "exp", "imp", "expdp", "impdp", "psql", "pg_dump",
                     "mysql", "mysqldump", "db2", "bcp", "isql", "sqlcmd"], "DB"),
    **dict.fromkeys(["ftp", "sftp", "scp", "rcp", "rsync", "lftp", "utlsend", "utlrecv",
                     "hulsnd", "hulrcv"], "ファイル転送"),
    **dict.fromkeys(["ssh", "rsh", "remsh", "rexec", "telnet", "nc"], "リモート実行"),
    **dict.fromkeys(["mail", "mailx", "sendmail", "mutt"], "メール"),
    **dict.fromkeys(["curl", "wget"], "HTTP通信"),
    **dict.fromkeys(["crontab", "jevsend", "ajsplan", "ajsentry", "jobinfo"],
                    "ジョブ・スケジュール"),
    **dict.fromkeys(["java", "python", "python3", "perl", "ruby", "php", "awk", "nawk", "gawk"],
                    "他言語"),
    **dict.fromkeys(["su", "sudo", "chown", "chmod", "chgrp"], "権限"),
    **dict.fromkeys(["mount", "umount", "df", "lsvg", "lslv"], "ストレージ"),
    **dict.fromkeys(["aws", "az", "gcloud", "gsutil", "azcopy"], "クラウドCLI"),
    **dict.fromkeys(["lp", "lpr"], "印刷"),
    **dict.fromkeys(["hostname", "uname"], "環境判定"),
    **dict.fromkeys(["kill", "pkill", "nohup"], "プロセス制御"),
    **dict.fromkeys(["nkf", "iconv"], "文字コード変換"),
    **dict.fromkeys(["tar", "gzip", "gunzip", "zip", "unzip", "compress", "cpio"], "圧縮・退避"),
}

PATH_CLASS = [
    (("/dev/", "/proc/", "/sys/"), "デバイス等"),
    (("/tmp", "/var/tmp"), "一時領域"),
    (("/var/log",), "ログ領域"),
    (("/bin/", "/sbin/", "/usr/bin/", "/usr/sbin/", "/usr/local/bin/", "/lib", "/usr/lib"),
     "OSコマンド"),
    (("/etc",), "OS設定"),
    (("/opt", "/usr/local"), "導入製品"),
    (("/home", "/export/home", "/users"), "ホーム"),
    (("/mnt", "/media", "/net", "/nfs"), "マウント領域"),
]

CRED_NAME = re.compile(r"(?i)(pass(word|wd)?|pwd|secret|token|api_?key|credential)")
C = r"(?:[\w.\-+@%*?]|\$\{[^}]+\}|\$\w+|\$\$|\$\([^)]*\)|`[^`]*`)"
ABS_PATH = re.compile(r"(?<![\w$}/.~)\-])/" + C + r"+(?:/" + C + r"*)*")
VAR_PATH = re.compile(r"(?<![\w/])(?:\$\{\w+\}|\$\w+)(?:/" + C + r"+)+/?")
URL = re.compile(r"\b(?:https?|s?ftp|s3|gs|jdbc:\w+)://[^\s'\"]+")
IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
USER_AT_HOST = re.compile(r"(?<![\w/.])[A-Za-z_][\w.\-]*@[A-Za-z0-9][\w.\-]+")
SH_ASSIGN = re.compile(
    r"^\s*(?:(?:export|readonly|local)\s+|(?:typeset|declare)\s+(?:-\w+\s+)*)?"
    r"([A-Za-z_]\w*)=(.*)$")
CSH_SETENV = re.compile(r"^\s*setenv\s+([A-Za-z_]\w*)\s+(.+)$")
CSH_SET = re.compile(r"^\s*set\s+([A-Za-z_]\w*)\s*=\s*(.+)$")
DB_CRED = re.compile(r"(?i)\b(sqlplus|sqlldr|exp|imp|expdp|impdp)\b.*?\s[\w$\{\}]+/[^\s@/]+@")
BARE_VAR = re.compile(r"(?<![\w/$])(?:\$\{\w+\}|\$[A-Za-z_]\w*)(?![\w/{\[])")
HEREDOC = re.compile(r"<<-?\s*['\"\\]?(\w+)")

# --- 不足情報（missing.csv）用 ---
# シェル以外で、写しに入っているはずの設定・SQL などの拡張子（実行時にできるデータは含めない）
REF_EXT = {".sql", ".ctl", ".awk", ".sed", ".pl", ".py", ".rb", ".env", ".conf", ".cfg",
           ".ini", ".properties", ".par", ".prm"}
ECHO = ("echo", "print", "printf")
SINGLE_QUOTED = re.compile(r"'[^']*'")
DEF_ANY = re.compile(r"(?<![\w$.{/\-])([A-Za-z_]\w*)=")
DEF_KW = re.compile(r"\b(?:for|foreach|select|setenv|set|export|typeset|local|declare|readonly"
                    r"|getopts\s+\S+)\s+(?:-\w+\s+)*([A-Za-z_]\w*)")
DEF_READ = re.compile(r"\bread\s+(?:-\w+\s+)*([A-Za-z_][\w \t]*)")
DEF_AT = re.compile(r"^\s*@\s+([A-Za-z_]\w*)")
REF_ANY = re.compile(r"\$\{#?([A-Za-z_]\w*)|\$([A-Za-z_]\w*)")
DEFAULTED = re.compile(r"\$\{([A-Za-z_]\w*):?[-=?]")
# シェルや OS が用意する変数（定義が無くても不足とはみなさない）
BUILTIN_VARS = {
    "HOME", "PATH", "USER", "LOGNAME", "PWD", "OLDPWD", "SHELL", "HOSTNAME", "HOST", "LANG",
    "TERM", "TZ", "IFS", "PS1", "PS2", "RANDOM", "SECONDS", "LINENO", "OPTARG", "OPTIND",
    "REPLY", "PPID", "UID", "EUID", "TMPDIR", "MAIL", "EDITOR", "DISPLAY", "ENV", "BASH",
    "BASH_SOURCE", "FUNCNAME", "PIPESTATUS", "BASH_VERSION", "KSH_VERSION", "ERRNO",
    "LD_LIBRARY_PATH", "LIBPATH", "SHLIB_PATH", "MANPATH", "NLSPATH", "COLUMNS", "LINES",
    "argv", "status", "cwd", "home", "user", "path", "shell", "term", "prompt",
}
FTP_USER = re.compile(r"^\s*(?:quote\s+)?user\s+\S+\s+\S+", re.I)
EXIT = re.compile(r"\bexit\s+(\d+)\b")
VAR_REF = re.compile(r"\$\{(\w+)\}|\$(\w+)")
TOKEN_SPLIT = re.compile(r"[\s;|&()<>\"'`=,]+")
ARG_DEFAULT = re.compile(r"\$\{(\d+):?-(?:[^{}]|\{[^{}]*\})*\}")
FUNC_START =re.compile(r"^\s*(?:function\s+[\w.\-]+|[\w.\-]+\s*\(\s*\))")


def decode(data: bytes):
    """(テキスト, 文字コード名) を返す。バイナリなら (None, 'binary')。"""
    if b"\x00" in data[:8192]:
        return None, "binary"
    try:
        text = data.decode("ascii")
        return text, "ascii"
    except UnicodeDecodeError:
        pass
    for enc in ("utf-8-sig", "euc_jp", "cp932"):
        try:
            return data.decode(enc), {"utf-8-sig": "utf-8"}.get(enc, enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1"), "不明"


def detect_shell(path: Path, lines):
    first = lines[0] if lines else ""
    if first.startswith("#!"):
        m = re.search(r"([\w.\-]+)\s*(?:-\S+\s*)*$", first.strip())
        words = re.findall(r"[\w.\-]+", first)
        for w in reversed(words):
            if w in SHELL_NAMES:
                return w, "shell"
        if m:
            return words[-1] if words else "", "text"
    ext = path.suffix.lower()
    if ext in SHELL_EXT:
        return SHELL_EXT[ext], "shell"
    body = "\n".join(lines[:400])
    if re.search(r"^\s*(setenv\s+\w+\s|foreach\s|endif\b|end\s*$)", body, re.M):
        return "csh?", "shell"
    if re.search(r"^\s*(if\s+\[|fi\s*$|esac\s*$|done\s*$|export\s+\w+|\.\s+\S+)", body, re.M):
        return "sh?", "shell"
    return "", "text"


def read_table(path: Path):
    """起動の一覧（.xlsx か CSV）を、行ごとのセルの並びにして返す。標準機能だけで読む。"""
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        rid = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
        with zipfile.ZipFile(str(path)) as z:
            names = set(z.namelist())
            shared = []
            if "xl/sharedStrings.xml" in names:
                for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
                    shared.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])
                                          ))
            sheet = "xl/worksheets/sheet1.xml"
            try:  # 1 枚目のシートの場所を調べる（見つからなければ sheet1.xml）
                first = ET.fromstring(z.read("xl/workbook.xml")).find("m:sheets/m:sheet", ns)
                for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels")):
                    if r.get("Id") == first.get(rid):
                        target = r.get("Target").lstrip("/")
                        sheet = target if target.startswith("xl/") else "xl/" + target
            except (KeyError, AttributeError, ET.ParseError):
                pass
            rows = []
            for row in ET.fromstring(z.read(sheet)).iter("{%s}row" % ns["m"]):
                cells = {}
                for c in row.findall("m:c", ns):
                    col = 0
                    for ch in re.match(r"[A-Z]*", c.get("r", "A")).group(0) or "A":
                        col = col * 26 + ord(ch) - 64
                    v = c.find("m:v", ns)
                    if c.get("t") == "s" and v is not None:
                        val = shared[int(v.text)]
                    elif c.get("t") == "inlineStr":
                        val = "".join(t.text or "" for t in c.iter("{%s}t" % ns["m"]))
                    else:
                        val = v.text if v is not None and v.text else ""
                    cells[col - 1] = val
                rows.append([cells.get(i, "") for i in range(max(cells) + 1)] if cells else [])
            return rows
    text, _ = decode(path.read_bytes())
    if text is None:
        sys.exit(f"起動の一覧を読めません（.xlsx か CSV にしてください）: {path}")
    delim = "\t" if text.count("\t") > text.count(",") else ","
    return [row for row in csv.reader(text.splitlines(), delimiter=delim)]


def split_words(s: str):
    try:
        return shlex.split(s)
    except ValueError:
        return s.split()


def load_jobs(path: Path):
    """起動の一覧から「実行するシェル」と「パラメータ」を取り出す。

    見出しの行は、「shell」か「シェル」を含むセルがある最初の行。パラメータの列は任意。
    実行するシェルの欄は `sh /opt/batch/bin/a.sh` のようにコマンドごと書かれていてもよい。
    """
    rows = read_table(path)
    head = shell_col = param_col = None
    for i, row in enumerate(rows[:30]):
        for j, cell in enumerate(row):
            c = cell.strip().lower()
            if shell_col is None and ("shell" in c or "シェル" in c):
                head, shell_col = i, j
        if head is not None:
            for j, cell in enumerate(row):
                c = cell.strip().lower()
                if j != shell_col and ("パラメータ" in c or "パラメーター" in c or "引数" in c or "param" in c):
                    param_col = j
            break
    if head is None:
        sys.exit("起動の一覧に、見出し「実行shell」の列が見つかりません: " + str(path))
    jobs = []
    for i, row in enumerate(rows[head + 1:], head + 2):
        cell = row[shell_col].strip() if shell_col < len(row) else ""
        if not cell:
            continue
        words = split_words(cell)
        while len(words) > 1 and (words[0].rsplit("/", 1)[-1] in SHELL_NAMES or words[0].startswith("-")):
            words = words[1:]
        extra = row[param_col].strip() if param_col is not None and param_col < len(row) else ""
        jobs.append({"row": i, "written": cell, "shell": words[0],
                     "params": words[1:] + split_words(extra)})
    return jobs


def mask_param(p: str, secrets: set) -> str:
    """パラメータに認証情報らしい値があれば伏せる（値は点検用に secrets へ入れる）。"""
    m = re.match(r"([\w.$]+)/([^\s@/]+)(@\S+)$", p)          # ユーザー/パスワード@DB
    if m:
        secrets.add(m.group(2))
        return m.group(1) + "/***" + m.group(3)
    m = re.match(r"(-*[A-Za-z_][\w\-]*)=(.+)$", p)            # PASSWORD=xxx
    if m and CRED_NAME.search(m.group(1)):
        secrets.add(m.group(2))
        return m.group(1) + "=***"
    return p


def strip_comment(line: str) -> str:
    """引用符の外にある # 以降を取り除く。"""
    quote = None
    prev = " "
    for i, ch in enumerate(line):
        if quote:
            if ch == quote and prev != "\\":
                quote = None
        elif ch in "'\"":
            quote = ch
        elif ch == "#" and (i == 0 or prev in " \t;"):
            return line[:i]
        prev = ch
    return line


def clean_value(v: str) -> str:
    v = v.strip()
    if v[:1] in "'\"":
        end = v.find(v[0], 1)
        return v[1:end] if end > 0 else v[1:]
    if "$(" in v or "`" in v:  # コマンドの結果を使う値は、途中で切らずにそのまま残す
        return v
    return re.split(r"[\s;]", v, maxsplit=1)[0]


def classify_path(p: str) -> str:
    if p.startswith("$"):
        return "変数依存(未解決)"
    for prefixes, name in PATH_CLASS:
        if any(p == x.rstrip("/") or p.startswith(x if x.endswith("/") else x + "/") or p == x
               for x in prefixes):
            return name
    return "業務領域"


def narrow(cands, written, caller):
    """同じ名前のファイルが複数あるとき、候補を絞る。

    1. 書かれたパスと、後ろから長く一致するもの（conf/app.env より sales/conf/app.env）
    2. それでも残れば、呼び出し元と同じフォルダの系列にあるもの（同じサブシステムのもの）
    """
    if len(cands) < 2:
        return cands
    w = [x for x in written.lstrip("@").split("/") if x]

    def tail(c):
        cc, n = c.split("/"), 0
        while n < min(len(cc), len(w)) and cc[-1 - n] == w[-1 - n]:
            n += 1
        return n

    best = max(tail(c) for c in cands)
    cands = [c for c in cands if tail(c) == best]
    if len(cands) > 1:
        cl = caller.split("/")

        def head(c):
            cc, n = c.split("/"), 0
            while n < min(len(cc), len(cl)) and cc[n] == cl[n]:
                n += 1
            return n

        best = max(head(c) for c in cands)
        cands = [c for c in cands if head(c) == best]
    return cands


def expand(expr: str, *tables, used=None) -> str:
    """変数を、値が1通りに決まるものだけ展開する。tables は近い順（自分 → 処理の系列 → 全体）。

    used に集合を渡すと、展開に使った変数の名前が入る。
    """
    def rep_default(m):  # ${1:-既定値} は、$1 の値が分かっていればその値になる
        vals = tables[0].get(m.group(1)) if tables else None
        if vals and len(vals) == 1:
            if used is not None:
                used.add(m.group(1))
            return next(iter(vals))
        return m.group(0)
    expr = ARG_DEFAULT.sub(rep_default, expr)
    for _ in range(10):
        def rep(m):
            name = m.group(1) or m.group(2)
            for table in tables:
                vals = table.get(name)
                if vals and len(vals) == 1:
                    if used is not None:
                        used.add(name)
                    return next(iter(vals))
            return m.group(0)
        new = VAR_REF.sub(rep, expr)
        if new == expr:
            break
        expr = new
    return expr


def usage_hint(code: str, start: int, first: str) -> str:
    before = code[:start].rstrip()
    if before.endswith(">>"):
        return "追記出力"
    if before.endswith(">"):
        return "出力"
    if before.endswith("<"):
        return "入力"
    if before.endswith("="):
        return "変数定義"
    if before.endswith(":"):
        prev = re.split(r"[\s=\"']", before)[-1]
        return "パスの並び" if "/" in prev else "相手先側の可能性"
    return first


def scan(src: Path, jobs=None, skip=(), _extra=None, _depth=0):
    """jobs は load_jobs() の結果（起動の一覧。無ければ None）。skip は読まないファイル。

    _extra と _depth は内部用。呼ぶ側が渡している引数の値を、呼ばれる側の $1 $2 … に伝えるために、
    値が増えなくなるまで読み直す。
    """
    files, texts = [], {}
    for p in sorted(src.rglob("*")):
        if not p.is_file() or p.resolve() in skip:
            continue
        rel = p.relative_to(src).as_posix()
        data = p.read_bytes()
        text, enc = decode(data)
        if text is None:
            files.append({"path": rel, "kind": "binary", "shell": "", "encoding": enc,
                          "newline": "", "lines": 0, "code_lines": 0})
            continue
        lines = text.splitlines()
        shell, kind = detect_shell(p, lines)
        files.append({"path": rel, "kind": kind, "shell": shell, "encoding": enc,
                      "newline": "CRLF" if "\r\n" in text else "LF",
                      "lines": len(lines), "code_lines": 0})
        texts[rel] = (text, lines)

    by_name = defaultdict(list)
    for f in files:
        if f["kind"] != "binary":
            by_name[f["path"].rsplit("/", 1)[-1]].append(f["path"])
    kind_of = {f["path"]: f["kind"] for f in files}

    variables, raw_paths, calls, commands, findings, dynamic = [], [], [], [], [], []
    secrets = set()  # 認証情報らしい値。点検用に呼び出し元へ返すだけで、ファイルには書かない
    defined_at = defaultdict(set)   # 変数名 -> 定義している (ファイル, 行)
    var_refs, defaulted, missing_refs, dyn_src = [], [], [], []
    local_vars = defaultdict(lambda: defaultdict(set))
    global_vars = defaultdict(set)
    meta = {f["path"]: {"exit_codes": set(), "has_trap": False, "has_set_e": False}
            for f in files}

    # --- 起動の一覧（実行するシェルとパラメータ）を、写しのファイルと突き合わせる ---
    pos = {}                        # ファイル -> {"1": {値}, "2": {値}}（$1 $2 … に入る値）
    from_jobs = set()               # 起動の一覧の値で決まった変数の名前
    job_rows, job_miss = [], []
    job_count, prod_of, argsets = defaultdict(int), defaultdict(set), defaultdict(list)
    for j in jobs or []:
        base = j["shell"].rstrip("/").rsplit("/", 1)[-1]
        cands = narrow([c for c in by_name.get(base, []) if kind_of[c] == "shell"], j["shell"], "")
        shown = [mask_param(p, secrets) for p in j["params"]]
        row = {"row": j["row"], "written": j["written"], "shell": j["shell"],
               "params": " ".join(shown), "matched": "", "note": ""}
        if len(cands) == 1:
            rel = row["matched"] = cands[0]
            job_count[rel] += 1
            prod_of[rel].add(j["shell"])
            argsets[rel].append(list(zip(j["params"], shown)))
        elif cands:
            row["note"] = "候補が複数: " + " / ".join(cands)
            job_miss.append(("起動一覧のシェルの候補が複数", j["shell"], j["row"], row["note"]))
        else:
            row["note"] = "写しに無い"
            job_miss.append(("起動一覧のシェルが写しに無い", j["shell"], j["row"],
                             "写しの取り漏れか、名前の違いを確かめる"))
        job_rows.append(row)
    arg_diff, call_args = [], []
    for rel, sets in argsets.items():
        table = pos.setdefault(rel, {})
        for i in range(max(len(s) for s in sets)):
            real = {s[i][0] if i < len(s) else "" for s in sets}
            if len(real) == 1 and next(iter(real)) and next(iter(real)) not in secrets:
                table[str(i + 1)] = real
            elif len(real) > 1:
                arg_diff.append((rel, i + 1, sorted({s[i][1] if i < len(s) else "（なし）" for s in sets})))
    differs = {(rel, str(i)) for rel, i, _ in arg_diff}
    for rel, table in (_extra or {}).items():  # 呼ぶ側が渡している値
        tgt = pos.setdefault(rel, {})
        for k, vals in table.items():
            if (rel, k) not in differs:
                tgt[k] = tgt.get(k, set()) | vals

    for f in files:
        rel = f["path"]
        if rel not in texts:
            continue
        is_shell = f["kind"] == "shell"
        csh = f["shell"].rstrip("?") in CSH_FAMILY
        heredoc_end = None  # ヒアドキュメント（別のコマンドに渡す入力）の中かどうか
        in_func = False     # 関数の中かどうか（関数の中の $1 は、関数に渡された値）
        for no, line in enumerate(texts[rel][1], 1):
            code = strip_comment(line).rstrip()
            if not code.strip():
                continue
            f["code_lines"] += 1
            if is_shell and not csh:
                if FUNC_START.match(code):
                    in_func = not code.endswith("}")
                elif in_func and code.startswith("}"):
                    in_func = False
            args = {} if in_func else pos.get(rel, {})
            in_heredoc = heredoc_end is not None
            if in_heredoc and line.strip() == heredoc_end:
                heredoc_end = None
            elif not in_heredoc:
                hm0 = HEREDOC.search(code)
                if hm0 and is_shell:
                    heredoc_end = hm0.group(1)
            toks = [t for t in TOKEN_SPLIT.split(code.strip()) if t]
            first = toks[0] if toks else ""

            # --- 変数定義 ---
            m = None
            if is_shell or f["kind"] == "text":
                m = (CSH_SETENV.match(code) or CSH_SET.match(code)) if csh else SH_ASSIGN.match(code)
            if m:
                name, val = m.group(1), clean_value(m.group(2))
                secret = bool(CRED_NAME.search(name))
                variables.append({"file": rel, "line": no, "name": name,
                                  "value": "***(伏せ字)" if secret else val,
                                  "secret": secret})
                if secret:
                    findings.append((rel, no, "認証情報", f"変数 {name} に値を直接設定"))
                    if len(val) >= 4 and "$" not in val:
                        secrets.add(val)
                elif val:
                    new = expand(val, args)  # PROC_DATE=$1 のような値は、起動の一覧の値に置き換える
                    if new != val:
                        from_jobs.add(name)
                    val = new
                    local_vars[rel][name].add(val)
                    global_vars[name].add(val)

            if not is_shell and f["kind"] != "text":
                continue

            # --- パス ---
            for rx in (ABS_PATH, VAR_PATH):
                for pm in rx.finditer(code):
                    raw = pm.group(0).rstrip(".,:")
                    if len(raw) < 2 or (rx is VAR_PATH and "@" in raw):  # ユーザー/パスワード@DB を除く
                        continue
                    raw_paths.append({"file": rel, "line": no, "raw": raw, "args": args,
                                      "usage": usage_hint(code, pm.start(), first)})
            if not m:  # 変数だけで書かれたパス（find ${LOG_DIR} など）。展開して / で始まるものだけ残す
                for pm in BARE_VAR.finditer(code):
                    raw_paths.append({"file": rel, "line": no, "raw": pm.group(0), "bare": True, "args": args,
                                      "usage": usage_hint(code, pm.start(), first)})

            if not is_shell:
                continue

            # --- 変数の定義と参照（不足情報用） ---
            for rx in (DEF_ANY, DEF_KW, DEF_AT):
                for dm in rx.finditer(code):
                    defined_at[dm.group(1)].add((rel, no))
            for dm in DEF_READ.finditer(code):
                for name in dm.group(1).split():
                    defined_at[name].add((rel, no))
            for rm in REF_ANY.finditer(SINGLE_QUOTED.sub("''", code)):
                var_refs.append((rel, no, rm.group(1) or rm.group(2)))
            for dm in DEFAULTED.finditer(code):
                defaulted.append((rel, no, dm.group(1)))

            # --- 呼び出し関係 ---
            sourcing = first in (".", "source")
            launcher = first in SHELL_NAMES or first in ("exec", "nohup", "time", "eval")
            n_calls = len(calls)
            for t in toks[1:] if (sourcing or launcher) else toks:
                base = t.rstrip("/").rsplit("/", 1)[-1]
                if not base or base.startswith("-"):
                    continue
                strong = "/" in t or "." in base or sourcing or launcher
                cands = by_name.get(base, []) if strong else []
                cands = [c for c in cands if c != rel]
                if cands:
                    targets = narrow(cands, t, rel)
                    for c in targets:
                        ctype = "source" if sourcing else ("call" if kind_of[c] == "shell" else "ref")
                        calls.append({"from": rel, "line": no, "to": c, "type": ctype,
                                      "written": t, "ambiguous": len(targets) > 1})
                    if len(targets) == 1 and not sourcing and kind_of[targets[0]] == "shell" and t in code:
                        rest = re.split(r"[<>|;&)]", code.split(t, 1)[1])[0]
                        call_args.append((rel, targets[0], split_words(rest), args))
                elif not m and first not in ECHO and base not in by_name:
                    is_src_target = sourcing and len(toks) > 1 and t == toks[1]
                    ext = Path(base).suffix.lower()
                    if "$" in base or "`" in base:
                        if is_src_target:
                            dyn_src.append((rel, no, t))
                        continue
                    if is_src_target:
                        kind = "取り込み先が写しに無い"
                    elif ext in SHELL_EXT:
                        kind = "呼び出し先が写しに無い"
                    elif ext in REF_EXT and not re.search(r">\s*" + re.escape(t), code):
                        kind = "参照先が写しに無い"
                    else:
                        continue
                    remote = re.search(r"\b(ssh|rsh|remsh|rexec)\b", code)
                    calls.append({"from": rel, "line": no, "to": "", "type": "対象外",
                                  "written": t, "ambiguous": False})
                    findings.append((rel, no, "呼び出し先なし", f"{t} が対象フォルダに無い"))
                    missing_refs.append((rel, no, kind, t.lstrip("@"),
                                         f"{remote.group(1)} の行。相手サーバー側のものの可能性"
                                         if remote else "写しの取り漏れか、別の場所にあるかを確かめる"))

            if (first.startswith("$") or first == "eval") and len(calls) == n_calls:
                dynamic.append((rel, no, first))

            # --- 外部コマンド ---
            for t in toks:
                base = t.rsplit("/", 1)[-1]
                if base in COMMANDS and (first not in ("echo", "print", "printf") or "|" in code):
                    commands.append({"file": rel, "line": no, "command": base,
                                     "category": COMMANDS[base]})

            # --- その他の所見 ---
            if DB_CRED.search(code):
                findings.append((rel, no, "認証情報", "DB接続の記述にユーザー/パスワードの可能性"))
            if FTP_USER.match(code):
                findings.append((rel, no, "認証情報", "転送のログイン情報を直接記述の可能性"))
            for um in URL.finditer(code):
                findings.append((rel, no, "URL", re.sub(r"//[^/@\s]+@", "//***@", um.group(0))))
            for im in IPV4.finditer(code):
                if all(int(x) <= 255 for x in im.group(0).split(".")):
                    findings.append((rel, no, "IPアドレス", im.group(0)))
            for hm in USER_AT_HOST.finditer(code):
                findings.append((rel, no, "接続先", hm.group(0)))
            if re.search(r"\brm\s+-\w*[rR]", code):
                findings.append((rel, no, "削除処理", "フォルダごと削除"))
            if re.search(r"\bfind\b.*(-exec\s+rm|-delete)", code):
                findings.append((rel, no, "削除処理", "条件に合うファイルを探して削除"))
            if not in_heredoc:  # ヒアドキュメントの中の exit は、渡した先のコマンドのもの
                for em in EXIT.finditer(code):
                    meta[rel]["exit_codes"].add(int(em.group(1)))
            if first == "trap" or first == "onintr":
                meta[rel]["has_trap"] = True
            if re.match(r"\s*set\s+-\w*e", code):
                meta[rel]["has_set_e"] = True

    # --- 変数の見える範囲 ---
    # 同じ名前の変数がサブシステムごとに別の値で定義されていても解けるように、
    # 「自分」→「自分と、自分を呼ぶ側が取り込んでいるファイル」→「全体」の順に値を探す。
    src_of, callers = defaultdict(set), defaultdict(set)
    for c in calls:
        if c["to"]:
            callers[c["to"]].add(c["from"])
            if c["type"] == "source":
                src_of[c["from"]].add(c["to"])
    scope_cache = {}

    def closure(start, edges):
        seen_nodes, stack = set(), list(start)
        while stack:
            node = stack.pop()
            if node not in seen_nodes:
                seen_nodes.add(node)
                stack.extend(edges[node])
        return seen_nodes

    def scope_vars(rel):
        if rel not in scope_cache:
            merged = defaultdict(set)
            for f in closure(closure([rel], callers), src_of):
                for k, v in local_vars[f].items():
                    merged[k] |= v
            scope_cache[rel] = merged
        return scope_cache[rel]

    # --- 動的呼び出し（変数を展開しても実行するものが決まらないものだけ） ---
    for rel, no, first in dynamic:
        target = expand(first, local_vars[rel], scope_vars(rel), global_vars)
        if first == "eval" or "$" in target or "`" in target:
            findings.append((rel, no, "動的呼び出し", "実行するものが変数で決まる（要目視）"))

    # --- パスの解決と分類 ---
    paths = []
    for p in raw_paths:
        args = p.pop("args")
        tables = (local_vars[p["file"]], scope_vars(p["file"]), global_vars)
        used = set()
        resolved = expand(p["raw"], args, *tables, used=used)
        if p.get("bare") and not (resolved.startswith("/") and "$" not in resolved):
            continue
        if "$" not in p["raw"]:
            how = "直書き"
        elif "$" not in resolved and "`" not in resolved:
            # 起動の一覧のパラメータが無いと決まらないパスは、区別して示す
            by_jobs = any(n.isdigit() or n in from_jobs for n in used)
            how = "起動一覧で展開" if by_jobs else "変数展開"
        else:
            how = "未解決"
        paths.append({**p, "resolved": resolved, "how": how, "class": classify_path(resolved)})

    # --- 入口候補 ---
    called = defaultdict(set)
    calls_out = defaultdict(set)
    for c in calls:
        if c["to"]:
            called[c["to"]].add(c["from"])
            calls_out[c["from"]].add(c["to"])
    for f in files:
        rel = f["path"]
        mt = meta[rel]
        f["called_by"] = len(called[rel])
        f["calls"] = len(calls_out[rel])
        f["entry_candidate"] = f["kind"] == "shell" and not called[rel]
        f["has_trap"] = mt["has_trap"]
        f["has_set_e"] = mt["has_set_e"]
        f["exit_codes"] = " ".join(str(x) for x in sorted(mt["exit_codes"]))

    # --- 不足している情報のまとめ（missing.csv） ---
    missing = []

    def miss(kind, detail, file, line, note=""):
        missing.append({"kind": kind, "detail": detail, "file": file, "line": line, "note": note})

    for rel, no, kind, t, note in missing_refs:
        miss(kind, t, rel, no, note)
    for rel, no, t in dyn_src:  # . $ENVFILE のように、取り込むファイルが変数で書かれているもの
        target = expand(t, local_vars[rel], scope_vars(rel), global_vars)
        if "$" in target or "`" in target:
            findings.append((rel, no, "動的呼び出し", "取り込むファイルが変数で決まる（要目視）"))
        else:
            cands = narrow([c for c in by_name.get(target.rsplit("/", 1)[-1], []) if c != rel],
                           target, rel)
            for c in cands:
                calls.append({"from": rel, "line": no, "to": c, "type": "source",
                              "written": t, "ambiguous": len(cands) > 1})
                called[c].add(rel)
                calls_out[rel].add(c)
            if not cands:
                calls.append({"from": rel, "line": no, "to": "", "type": "対象外",
                              "written": t, "ambiguous": False})
                miss("取り込み先が写しに無い", target, rel, no, f"記述は {t}")
    for f in files:  # 上で呼び出し関係が増えた分を反映する
        f["called_by"], f["calls"] = len(called[f["path"]]), len(calls_out[f["path"]])
        f["entry_candidate"] = f["kind"] == "shell" and not called[f["path"]]
        f["in_jobs"] = job_count[f["path"]] if jobs is not None else ""
        f["prod_path"] = " / ".join(sorted(prod_of[f["path"]]))
    for kind, shell, row, note in job_miss:
        miss(kind, shell, "（起動の一覧）", row, note)
    for rel, i, shown in arg_diff:
        miss("引数が起動ごとに違う", f"${i}", rel, "", "候補: " + " / ".join(shown))
    if jobs:
        for f in files:
            if f["entry_candidate"] and not job_count[f["path"]]:
                miss("起動一覧に無い入口候補", f["path"], f["path"], "",
                     "使われていない可能性。ほかに起動している所が無いかを確かめる")
    for rel, no, kind, detail in findings:
        if kind == "動的呼び出し":
            miss("実行するものが変数で決まる", detail, rel, no, "実際に何が動くかを起動する側で確かめる")

    undefined = defaultdict(list)
    for rel, no, name in var_refs:
        if name not in defined_at and name not in BUILTIN_VARS and not name.startswith("LC_"):
            undefined[(name, rel)].append(no)
    for (name, rel), lines in sorted(undefined.items()):
        miss("定義が無い変数", name, rel, lines[0],
             f"{len(lines)} か所で使用。ジョブ側や起動する側で設定されている可能性")
    seen = set()
    for rel, no, name in defaulted:
        if not (defined_at[name] - {(rel, no)}) and name not in BUILTIN_VARS and (name, rel) not in seen:
            seen.add((name, rel))
            miss("外から渡せる変数", name, rel, no, "既定値つき。起動する側で値を渡しているかを確かめる")
    seen = set()
    for p in paths:
        if p["how"] != "未解決":
            continue
        for rm in REF_ANY.finditer(p["resolved"]):
            name = rm.group(1) or rm.group(2)
            vals = global_vars.get(name, set())
            if len(vals) > 1 and (name, p["file"]) not in seen:
                seen.add((name, p["file"]))
                miss("値が場合によって変わる変数", name, p["file"], p["line"],
                     "候補: " + " / ".join(sorted(vals)))
    for c in calls:
        if c["ambiguous"]:
            miss("呼び出し先の候補が複数", c["written"], c["from"], c["line"], f"候補の 1 つ: {c['to']}")
    for f in files:
        if f["encoding"] == "不明":
            miss("文字コードが不明", f["path"], f["path"], "", "日本語が化けている可能性")
        if f["shell"].endswith("?"):
            miss("シェルの種類が推定", f["shell"], f["path"], "", "1 行目の指定も拡張子も無い。起動する側で確かめる")
        if f["kind"] == "binary":
            miss("中身を読めないファイル", f["path"], f["path"], "", "実行ファイルなど。役割を確かめる")

    # 不足が、どの入口候補から始まる処理に含まれるか（呼び出し・取り込みをたどって求める）
    graph = defaultdict(set)
    for c in calls:
        if c["to"]:
            graph[c["from"]].add(c["to"])
    reach = defaultdict(set)
    for f in files:
        if not f["entry_candidate"]:
            continue
        stack, seen_nodes = [f["path"]], {f["path"]}
        while stack:
            node = stack.pop()
            reach[node].add(f["path"])
            for nxt in graph[node] - seen_nodes:
                seen_nodes.add(nxt)
                stack.append(nxt)
    for x in missing:
        x["entries"] = " / ".join(sorted(reach.get(x["file"], ())))

    # 呼ぶ側が渡している引数の値を、呼ばれる側の $1 $2 … に伝える（どの呼び出しでも同じ値のときだけ）
    if jobs and _depth < 6:
        n_calls, got = defaultdict(int), defaultdict(lambda: defaultdict(list))
        for caller, callee, words, cargs in call_args:
            n_calls[callee] += 1
            for i, w in enumerate(words, 1):
                got[callee][str(i)].append(
                    expand(w, cargs, local_vars[caller], scope_vars(caller), global_vars))
        extra = {}
        for callee, table in got.items():
            for k, vals in table.items():
                v = vals[0]
                if (len(vals) == n_calls[callee] and len(set(vals)) == 1 and v
                        and "$" not in v and "`" not in v and v not in secrets):
                    extra.setdefault(callee, {})[k] = {v}
        if extra != (_extra or {}):
            return scan(src, jobs, skip, extra, _depth + 1)

    findings = [{"file": a, "line": b, "type": c, "detail": d} for a, b, c, d in findings]
    return {"files": files, "calls": calls, "paths": paths, "variables": variables,
            "commands": commands, "findings": findings, "missing": missing,
            "jobs": job_rows}, texts, secrets


def mermaid(result) -> str:
    ids, out = {}, ["flowchart LR"]

    def nid(path):
        if path not in ids:
            ids[path] = f"n{len(ids)}"
            entry = next((f["entry_candidate"] for f in result["files"] if f["path"] == path), False)
            out.append(f'    {ids[path]}["{path}"]' + (":::entry" if entry else ""))
        return ids[path]

    seen = set()
    for c in result["calls"]:
        if not c["to"] or (c["from"], c["to"], c["type"]) in seen:
            continue
        seen.add((c["from"], c["to"], c["type"]))
        a, b = nid(c["from"]), nid(c["to"])
        arrow = {"source": "-.->|読込|", "ref": "-.->|参照|"}.get(c["type"], "-->")
        out.append(f"    {a} {arrow} {b}")
    for f in result["files"]:
        if f["kind"] == "shell":
            nid(f["path"])
    out.append("    classDef entry stroke-width:3px")
    return "\n".join(out) + "\n"


def write_csv(path: Path, rows, fields):
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def inside(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def main(argv=None):
    ap = argparse.ArgumentParser(description="シェルスクリプト群の読み取り専用の棚卸し")
    ap.add_argument("src", type=Path, help="解析対象フォルダ（読むだけ）")
    ap.add_argument("--out", type=Path, required=True, help="結果の出力フォルダ")
    ap.add_argument("--utf8-copy", type=Path, help="UTF-8 に変換した写しの出力先（任意）")
    ap.add_argument("--jobs", type=Path,
                    help="起動の一覧（.xlsx か CSV。見出し: 実行shell, パラメータ）（任意）")
    a = ap.parse_args(argv)
    if not sys.stdout.isatty():  # Windows でパイプ越しに日本語が化けるのを防ぐ
        sys.stdout.reconfigure(encoding="utf-8")

    if not a.src.is_dir():
        sys.exit(f"対象フォルダが見つかりません: {a.src}")
    for target in (a.out, a.utf8_copy):
        if target and inside(target, a.src):
            sys.exit(f"出力先を対象フォルダの中に置くことはできません: {target}")
    if a.jobs and not a.jobs.is_file():
        sys.exit(f"起動の一覧が見つかりません: {a.jobs}")

    jobs = load_jobs(a.jobs) if a.jobs else None
    result, texts, _ = scan(a.src, jobs, {a.jobs.resolve()} if a.jobs else ())
    a.out.mkdir(parents=True, exist_ok=True)
    write_csv(a.out / "files.csv", result["files"],
              ["path", "kind", "shell", "encoding", "newline", "lines", "code_lines",
               "called_by", "calls", "entry_candidate", "in_jobs", "prod_path",
               "has_trap", "has_set_e", "exit_codes"])
    if jobs is not None:
        write_csv(a.out / "jobs.csv", result["jobs"],
                  ["row", "written", "shell", "params", "matched", "note"])
    write_csv(a.out / "calls.csv", result["calls"],
              ["from", "line", "to", "type", "written", "ambiguous"])
    write_csv(a.out / "paths.csv", result["paths"],
              ["resolved", "class", "how", "raw", "usage", "file", "line"])
    write_csv(a.out / "variables.csv", result["variables"],
              ["name", "value", "secret", "file", "line"])
    write_csv(a.out / "commands.csv", result["commands"],
              ["category", "command", "file", "line"])
    write_csv(a.out / "findings.csv", result["findings"], ["type", "detail", "file", "line"])
    write_csv(a.out / "missing.csv", result["missing"], ["kind", "detail", "file", "line", "entries", "note"])
    (a.out / "inventory.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    (a.out / "graph.mmd").write_text(mermaid(result), encoding="utf-8")

    if a.utf8_copy:
        for rel, (text, _) in texts.items():
            dst = a.utf8_copy / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(text, encoding="utf-8", newline="")

    shells = [f for f in result["files"] if f["kind"] == "shell"]
    encs = defaultdict(int)
    for f in result["files"]:
        encs[f["encoding"]] += 1
    print(f"ファイル数: {len(result['files'])}（シェル {len(shells)}）")
    print("文字コード: " + ", ".join(f"{k}={v}" for k, v in sorted(encs.items())))
    print(f"入口候補: {sum(f['entry_candidate'] for f in shells)}")
    if jobs is not None:
        print(f"起動の一覧: {len(result['jobs'])} 行（写しと対応 "
              f"{sum(bool(j['matched']) for j in result['jobs'])} 行）")
    print(f"呼び出し関係: {len(result['calls'])} / パス記述: {len(result['paths'])}"
          f"（未解決 {sum(p['how'] == '未解決' for p in result['paths'])}）")
    print(f"外部コマンド: {len(result['commands'])} / 所見: {len(result['findings'])}")
    kinds = defaultdict(int)
    for x in result["missing"]:
        kinds[x["kind"]] += 1
    print(f"不足している情報（missing.csv）: {len(result['missing'])} 件")
    for k, v in sorted(kinds.items()):
        print(f"  - {k}: {v}")
    print(f"出力先: {a.out}")


if __name__ == "__main__":
    main()
