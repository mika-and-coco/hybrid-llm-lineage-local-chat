"""解析の作業フォルダづくり（src/analysis/prepare_analysis.py）のテスト。AI は使わない。"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "src" / "analysis" / "prepare_analysis.py"


def run(*args):
    return subprocess.run([sys.executable, "-X", "utf8", str(TOOL)] + [str(a) for a in args],
                          capture_output=True, text=True, encoding="utf-8")


def count(d):
    return sum(1 for p in d.rglob("*") if p.is_file())


class PrepareAnalysisTest(unittest.TestCase):
    def test_makes_work_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "work"
            r = run(out)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            d = out / "input" / "CDWH"
            want = {"jobnet": 4, "shell": 16, "plsql": 44, "ddl": 10, "data/hulft": 4, "docs": 1,
                    "scan/jp1": 5, "scan/shell": 10, "scan/plsql": 5}
            self.assertEqual({k: count(d / k) for k in want}, want)
            self.assertFalse((d / "shell" / "ctl").exists())       # 制御ファイルは、起動シェルから呼ばれないので入らない
            self.assertTrue((out / ".claude/skills/plsql-reverse/SKILL.md").is_file())
            self.assertTrue((out / "CLAUDE.md").is_file())
            self.assertNotIn(b"\r\n", (d / "plsql" / "00_param.sql").read_bytes())
            # 正解と仕込みの定義は写さない
            names = {p.name for p in out.rglob("*")}
            self.assertFalse({"answer_key", "defects.csv", "programs_def.py"} & names)

            # 2 回目は止まる。--force なら作り直し、output/ は残す
            (out / "output" / "CDWH").mkdir(parents=True)
            (out / "output" / "CDWH" / "01-inventory.md").write_text("x", encoding="utf-8")
            self.assertNotEqual(run(out).returncode, 0)
            self.assertEqual(run(out, "--force").returncode, 0)
            self.assertTrue((out / "output" / "CDWH" / "01-inventory.md").is_file())

    def test_refuses_inside_repo(self):
        r = run(ROOT / "out" / "analysis_work")
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((ROOT / "out" / "analysis_work").exists())


if __name__ == "__main__":
    unittest.main()
