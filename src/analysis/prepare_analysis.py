#!/usr/bin/env python3
"""解析（クラウドの AI）を流すための作業フォルダを作る（AI は使わない）。

使い方: python -X utf8 src/analysis/prepare_analysis.py <作業フォルダ> [--force]

作るもの（<作業フォルダ> の下）:
  CLAUDE.md                         解析の進め方（kit/analysis_CLAUDE.md の写し）
  .claude/skills/plsql-reverse/     スキル（kit/plsql-reverse/ の写し）
  input/CDWH/                       見本（sample/）を、スキルが読む並びにしたもの
    jobnet/ scan/jp1/               JP1 のユニット定義から jp1_bridge.py が切り出す
    shell/                          ジョブが起動するシェルと、そこから呼ぶ・取り込むファイル
    plsql/ ddl/ data/hulft/ docs/   見本の写し
    scan/shell/ scan/plsql/         scan_shell.py・scan_plsql.py が拾った一覧

作業フォルダは、このリポジトリの外に置く。リポジトリには見本の正解（answer_key/）、仕込みの定義（src/gen/）、
記事で使った解析の結果（runs/analysis/）があり、解析の AI に読ませないためである。
"""
import argparse
import csv
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUB = "CDWH"
BRIDGE = ROOT / "kit/jp1-reverse/jp1_bridge.py"
SCAN_SHELL = ROOT / "kit/shell-reverse/scan_shell.py"
SCAN_PLSQL = ROOT / "kit/plsql-reverse/scripts/scan_plsql.py"


def run(*args):
    r = subprocess.run([sys.executable, "-X", "utf8"] + [str(a) for a in args],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        sys.exit("道具が失敗しました: %s\n%s%s" % (args[0], r.stdout[-2000:], r.stderr[-2000:]))


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def copy_lf(src, dst):
    """フォルダを写す。改行は LF にそろえる（Windows で取得すると CRLF になっていることがある。行の数は変わらない）。"""
    for p in sorted(src.rglob("*")):
        if p.is_file():
            out = dst / p.relative_to(src)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(p.read_bytes().replace(b"\r\n", b"\n"))


def subsystem_map(jobs, path):
    """ルートジョブネットはファイルごとに分かれているので、割り当て表でサブシステム CDWH にまとめる。"""
    rows = ["ユニット,サブシステム", "/%s,%s" % (SUB, SUB)]
    for f in sorted(jobs.glob("*.ajs")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.startswith("unit="):
                name = line[5:].split(",")[0].split(";")[0]
                if name != SUB:
                    rows.append("/%s,%s" % (name, SUB))
                break
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def started_shells(scan):
    """ジョブが起動するシェルと、そこから呼ぶ・取り込む・参照するファイル。"""
    kind = {f["path"] for f in read_csv(scan / "files.csv")}
    down = {}
    for c in read_csv(scan / "calls.csv"):
        if c["to"] in kind:
            down.setdefault(c["from"], set()).add(c["to"])
    seen = {j["matched"] for j in read_csv(scan / "jobs.csv") if j.get("matched") in kind}
    todo = list(seen)
    while todo:
        for n in down.get(todo.pop(), ()):
            if n not in seen:
                seen.add(n)
                todo.append(n)
    return sorted(seen)


def build(out):
    d = out / "input" / SUB
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        copy_lf(ROOT / "sample", t / "sample")
        s = t / "sample"
        subsystem_map(s / "jobs", t / "subsystem_map.csv")
        run(BRIDGE, s / "jobs", "--out", t / "bridge", "--map", t / "subsystem_map.csv")
        made = t / "bridge" / "plsql" / "input" / SUB
        shutil.copytree(made / "jobnet", d / "jobnet")
        shutil.copytree(made / "scan", d / "scan")
        for src, dst in (("plsql", "plsql"), ("ddl", "ddl"), ("transfer", "data/hulft")):
            shutil.copytree(s / src, d / dst)
        (d / "docs").mkdir()
        shutil.copyfile(s / "README.md", d / "docs" / "README.md")
        run(SCAN_SHELL, s / "shell", "--out", t / "all" / "scan", "--utf8-copy", t / "all" / "utf8",
            "--jobs", t / "bridge" / "shell" / "jobs.csv")
        for rel in started_shells(t / "all" / "scan"):
            (d / "shell" / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(t / "all" / "utf8" / rel, d / "shell" / rel)
        run(SCAN_SHELL, d / "shell", "--out", d / "scan" / "shell",
            "--jobs", t / "bridge" / "shell" / "by_subsystem" / (SUB + ".csv"))
        run(SCAN_PLSQL, d, "--out", d / "scan" / "plsql")
    shutil.copytree(ROOT / "kit" / "plsql-reverse", out / ".claude" / "skills" / "plsql-reverse",
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copyfile(ROOT / "kit" / "analysis_CLAUDE.md", out / "CLAUDE.md")


def main(argv=None):
    ap = argparse.ArgumentParser(description="解析を流すための作業フォルダを作る（AI は使わない）")
    ap.add_argument("out", type=Path, help="作業フォルダ（このリポジトリの外）")
    ap.add_argument("--force", action="store_true", help="作業フォルダの input/・.claude/skills/plsql-reverse/・CLAUDE.md を作り直す（output/ は残す）")
    a = ap.parse_args(argv)
    out = a.out.resolve()
    if out == ROOT or ROOT in out.parents:
        sys.exit("作業フォルダは、このリポジトリの外にしてください（正解と前の結果を解析の AI に読ませないため）: %s" % out)
    made = [out / "input" / SUB, out / ".claude" / "skills" / "plsql-reverse", out / "CLAUDE.md"]
    if any(p.exists() for p in made):
        if not a.force:
            sys.exit("作業フォルダに前の準備が残っています。作り直すなら --force を付けてください: %s" % out)
        for p in made:
            shutil.rmtree(p) if p.is_dir() else p.unlink(missing_ok=True)
    build(out)
    d = out / "input" / SUB
    print("作業フォルダを作りました: %s" % out)
    for part in ("jobnet", "shell", "plsql", "ddl", "data/hulft", "docs", "scan/jp1", "scan/shell", "scan/plsql"):
        print("  input/%s/%s: %d ファイル" % (SUB, part, sum(1 for p in (d / part).rglob("*") if p.is_file())))
    print("このフォルダで Claude Code を起こし、「CDWH の解析を通しで実施してください」と頼みます。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
