import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

from scripts.build_zipapp import build


SOURCE = Path(__file__).resolve().parent


class ZipappTests(unittest.TestCase):
    def test_reproducible_and_standalone(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy = root / "copy"
            copy.mkdir()
            for name in ("batchreceipt.py", "LICENSE"):
                shutil.copyfile(SOURCE / name, copy / name)
                os.utime(copy / name, (100, 100))
            # Only authored benign data: packaging must not discover unrelated
            # generated examples or untracked modules in the working directory.
            (copy/"examples"/"local-output").mkdir(parents=True)
            (copy/"examples"/"local-output"/"marker.txt").write_text("synthetic local-only")
            (copy/"local_marker.py").write_text("# synthetic untracked module")
            payload = build(SOURCE)
            self.assertEqual(payload, build(copy))
            work = root / "独立 测试"
            work.mkdir()
            app = work / "batchreceipt.pyz"
            app.write_bytes(payload)
            with zipfile.ZipFile(app) as z:
                self.assertEqual(sorted(z.namelist()), ["LICENSE", "__main__.py", "batchreceipt.py"])
                self.assertIsNone(z.testzip())
            def run(*args):
                return subprocess.run([sys.executable, str(app), *args], cwd=work,
                                      capture_output=True, text=True)
            demo = run("--demo")
            self.assertEqual(demo.returncode, 0, demo.stderr)
            self.assertTrue(json.loads(demo.stdout)["demo_ok"])
            (work / "plan.csv").write_text("input_id,path,kind\n001,a.json,json\n002,b.json,json\n")
            compiler = run("--compile-contract", "plan.csv", "--out", "contract.json")
            self.assertEqual(compiler.returncode, 0, compiler.stderr)
            self.assertEqual(json.loads((work / "contract.json").read_text())["inputs"][0]["id"], "001")
            producer = "from pathlib import Path;import sys;Path(sys.argv[1],'a.json').write_text('{}')"
            receipt = run("--contract", "contract.json", "--stage", "out", "--",
                          sys.executable, "-c", producer, "{out}")
            self.assertEqual(receipt.returncode, 1, receipt.stderr)
            self.assertEqual(json.loads(receipt.stdout)["retry_candidates"], ["002"])

    def test_builder_refuses_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "existing.pyz"
            app.write_bytes(b"keep")
            p = subprocess.run([sys.executable, str(SOURCE / "scripts" / "build_zipapp.py"),
                                "--out", str(app)], capture_output=True)
            self.assertEqual(p.returncode, 2)
            self.assertEqual(app.read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()
