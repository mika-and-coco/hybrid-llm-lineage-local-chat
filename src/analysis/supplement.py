# -*- coding: utf-8 -*-
"""解析キットが読まないものを、見本の定義から機械的に表にする（AI は使わない）。
  jp1_waits.csv       JP1 の待ち合わせ条件（eun）と、シェルからの ajsentry による起動。完全名は /CDWH/... にそろえる
  hulft_transfers.csv HULFT の集信・配信の定義（1 定義 1 行、項目は横に並べる。暗号キーは有無だけ）
  ctl_columns.csv     SQL*Loader の制御ファイルの、受信ファイルの項目 → 取り込む表の列
  issues.csv          全体の設計書の「人の判断が要る所」（Markdown の表）を 1 件 1 行に
使い方: python supplement.py <見本の写し raw/cdwh> <解析の出力 output/CDWH> <出力フォルダ>
"""
import csv
import re
import sys
from pathlib import Path

raw, ai, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)


def write(name, head, rows):
    with (out / name).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)
    print("%-22s %d 行" % (name, len(rows)))


# ---- JP1: 待ち合わせ条件と ajsentry -------------------------------------------
GROUP = "/CDWH"
waits = []
for f in sorted((raw / "jp1").glob("*.ajs")):
    stack = []
    for no, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        s = line.strip()
        m = re.match(r"unit=([^,;]+)", s)
        if m:
            stack.append(m.group(1))
        for e in re.findall(r"eun=([^;]+);", s):
            full = "/" + "/".join(stack)
            if not full.startswith(GROUP + "/") and full != GROUP:
                full = GROUP + full
            waits.append(["待ち合わせ（eun）", full, e.strip().strip('"'), f.name, no, "左のユニットは、右のユニットの終了を待ってから始まる"])
        if s.startswith("}") and stack:
            stack.pop()
env = {}
for line in (raw / "shell" / "batch.env").read_text(encoding="utf-8").splitlines():
    m = re.match(r"(?:export\s+)?(\w+)=(\S+)", line.strip())
    if m:
        env[m.group(1)] = m.group(2).strip("'\"")
for f in sorted((raw / "shell").rglob("*.sh")):
    for no, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        a = re.match(r"(\w+)=(\S+)$", line.strip())  # シェルの中で決めた変数も、環境ファイルと同じに読み替える
        if a:
            env[a.group(1)] = a.group(2).strip("'\"")
        m = re.search(r"AJSENTRY_CMD\S*\s+-n\s+(\S+)|ajsentry\s+-n\s+(\S+)", line)
        if m:
            waits.append(["シェルからの起動（ajsentry）", "/cdwh/bin/" + f.name, re.sub(r"\$\{?(\w+)\}?", lambda x: env.get(x.group(1), x.group(0)).strip(), (m.group(1) or m.group(2)).strip('"')), f.name, no, "左のシェルが、右のジョブネットを即時実行で登録する"])
write("jp1_waits.csv", ["種類", "元", "先", "定義ファイル", "行", "意味"], waits)

# ---- HULFT ---------------------------------------------------------------------
defs, keys = [], []
for f in sorted((raw / "plsql" / "CDWH" / "data" / "hulft").glob("*.prm")):
    cur = None
    for no, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s == "END":
            if cur and cur["種類"] in ("RCVFILE", "SNDFILE"):
                defs.append(cur)
            cur = None
            continue
        k, _, v = s.partition("=")
        if cur is None:
            cur = {"種類": k, "ID": v, "定義ファイル": f.name, "行": no}
            continue
        if cur["種類"] not in ("RCVFILE", "SNDFILE"):
            continue
        if k not in keys:
            keys.append(k)
        if k == "PASSWORD":
            cur["PASSWORD"] = "あり"  # 値は写さない
        else:
            cur[k] = v
head = ["種類", "ID", "定義ファイル", "行"] + keys
rows = []
for d in defs:
    if d["種類"] in ("RCVFILE", "SNDFILE"):
        d.setdefault("PASSWORD", "なし")
    rows.append([d.get(k, "") for k in head])
write("hulft_transfers.csv", head, rows)

# ---- SQL*Loader ----------------------------------------------------------------
cols = []
for f in sorted((raw / "shell").rglob("*.ctl")):
    text = f.read_text(encoding="utf-8")
    table = (re.search(r"INTO TABLE\s+(?:\w+\.)?(\w+)", text) or [None, ""])[1]
    mode = (re.search(r"^(TRUNCATE|APPEND|REPLACE|INSERT)\s*$", text, re.M) or [None, ""])[1]
    when = (re.search(r"^WHEN\s+(.+)$", text, re.M) or [None, ""])[1].strip()
    src = (re.search(r"（(RCV\d+)、([^）]+)）", text) or [None, "", ""])
    body = text[text.index("(", text.index("TRAILING NULLCOLS")) + 1:text.rindex(")")]
    pos = 0
    for no, line in enumerate(text.splitlines(), 1):
        m = re.match(r"\s+(\w+)\s+(.*?),?\s*$", line)
        if not m or line.strip().startswith("--") or m.group(1) not in body:
            continue
        name, spec = m.group(1), m.group(2)
        if spec.startswith(("EXPRESSION", "SEQUENCE", "SYSDATE", "CONSTANT")):
            kind, fpos = "ファイルの項目ではない（" + spec.split("(")[0].split()[0] + "）", ""
        else:
            pos += 1
            kind, fpos = ("読み飛ばす（FILLER）" if "FILLER" in spec else "列に入れる"), pos
        cols.append([f.name, src[1], src[2], table, mode, when, fpos, name, kind, spec, no])
write("ctl_columns.csv", ["制御ファイル", "受信の番号", "受信ファイル", "表", "取り込み方", "WHEN", "ファイルの何項目め", "列", "扱い", "定義", "行"], cols)

# ---- 人の判断が要る所 ------------------------------------------------------------
issues, kind = [], ""
for line in (ai / "overall" / "99-open-issues.md").read_text(encoding="utf-8").splitlines():
    if line.startswith("## "):
        kind = line[3:].strip()
    if kind in ("業務の意図", "不明", "不具合の可能性") and re.match(r"\|\s*[BUD]\d+\s*\|", line):
        c = [x.strip() for x in line.strip().strip("|").split(" | ")]
        issues.append([c[0], kind] + c[1:6])
write("issues.csv", ["番号", "種類", "内容", "関わる項目", "根拠", "出どころ", "確かめる相手・資料"], issues)
