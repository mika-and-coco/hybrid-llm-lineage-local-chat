# -*- coding: utf-8 -*-
"""共通シェル run_plsql.sh が引数で決める呼び先を、対応づけの表（xref_build.py の --alias）にする。
もとにするのは見本そのもの: JP1 の起動の一覧（jp1_bridge.py の shell/jobs.csv）と、シェルのソース。
使い方: python make_alias.py <mech/jp1/shell/jobs.csv> <シェルのフォルダ> <出力の CSV>
"""
import csv
import re
import sys
from pathlib import Path

jobs_csv, shell_dir, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])


def target(prog):
    return prog + ".RUN" if prog.startswith("PKG_") else prog


rows = []
with jobs_csv.open(encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        if r["実行shell"].endswith("/run_plsql.sh") and r["パラメータ"].strip():
            prog = r["パラメータ"].split()[0]
            rows.append(("呼ぶ", r["ユニット"], target(prog), "run_plsql.sh の第 1 引数（%s:%s）" % (r["定義ファイル"], r["行"])))
pat = re.compile(r"run_plsql\.sh\"?\s+([A-Z][A-Z0-9_]+)")
for sh in sorted(shell_dir.glob("*.sh")):
    for no, line in enumerate(sh.read_text(encoding="utf-8").splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        m = pat.search(line)
        if m:
            rows.append(("呼ぶ", "/cdwh/bin/" + sh.name, target(m.group(1)), "%s:%d が run_plsql.sh を呼ぶ" % (sh.name, no)))
with out.open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["種類", "元の名前", "合わせる名前", "理由"])
    w.writerows(rows)
print("対応づけ: %d 行" % len(rows))
