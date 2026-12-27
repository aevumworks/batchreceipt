import json
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

from scripts.build_zipapp import build
from batchreceipt import __version__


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
            self.assertEqual(run("--version").stdout.strip(), __version__)
            demo = run("--demo")
            self.assertEqual(demo.returncode, 0, demo.stderr)
            self.assertTrue(json.loads(demo.stdout)["demo_ok"])
            recovery = run("--demo-recovery")
            self.assertEqual(recovery.returncode, 0, recovery.stdout + recovery.stderr)
            self.assertTrue(json.loads(recovery.stdout)["demo_ok"])
            self.assertEqual(list(work.iterdir()), [app])
            (work / "plan.csv").write_text("input_id,path,kind\n001,a.json,json\n002,b.json,json\n")
            compiler = run("--compile-contract", "plan.csv", "--out", "contract.json")
            self.assertEqual(compiler.returncode, 0, compiler.stderr)
            self.assertEqual(json.loads((work / "contract.json").read_text())["inputs"][0]["id"], "001")
            before = {p.name for p in work.iterdir()}
            preflight = run("--validate-contract", "contract.json")
            self.assertEqual(preflight.returncode, 0, preflight.stderr)
            self.assertEqual(json.loads(preflight.stdout)["artifact_kinds"], {"json": 2})
            self.assertEqual({p.name for p in work.iterdir()}, before)
            producer = "from pathlib import Path;import sys;Path(sys.argv[1],'a.json').write_text('{}')"
            receipt = run("--contract", "contract.json", "--stage", "out", "--",
                          sys.executable, "-c", producer, "{out}")
            self.assertEqual(receipt.returncode, 1, receipt.stderr)
            self.assertEqual(json.loads(receipt.stdout)["retry_candidates"], ["002"])
            producer += ";Path(sys.argv[1],'b.json').write_text('{}');Path(sys.argv[1],'extra.txt').touch()"
            exact = run("--contract", "contract.json", "--stage", "extra", "--exact-stage", "--",
                        sys.executable, "-c", producer, "{out}")
            self.assertEqual(exact.returncode, 1, exact.stderr)
            result = json.loads(exact.stdout)
            self.assertEqual(result["retry_candidates"], [])
            self.assertEqual(result["stage_inventory"]["unexpected_files"], ["extra.txt"])
            (work / "known.csv").write_text(
                "input_id,path,kind,expected_sha256\n"
                f"fixed,a.json,file,{hashlib.sha256(b'{}').hexdigest()}\n", encoding="utf-8")
            compiled_digest = run("--compile-contract", "known.csv", "--out", "known.json")
            self.assertEqual(compiled_digest.returncode, 0, compiled_digest.stderr)
            pin = hashlib.sha256((work / "known.json").read_bytes()).hexdigest()
            denied = run("--contract", "known.json", "--require-contract-sha256", "0"*64,
                         "--stage", "wrong-pin", "--", sys.executable, "-c", "raise SystemExit(9)")
            self.assertEqual(denied.returncode, 2, denied.stderr)
            self.assertFalse((work / "wrong-pin").exists())
            checked = run("--contract", "known.json", "--stage", "known",
                          "--require-contract-sha256", pin, "--",
                          sys.executable, "-c", "from pathlib import Path;import sys;Path(sys.argv[1],'a.json').write_bytes(b'[]')", "{out}")
            self.assertEqual(checked.returncode, 1, checked.stderr)
            self.assertEqual(json.loads(checked.stdout)["inputs"][0]["artifacts"][0]["status"], "wrong_digest")
            self.assertEqual(json.loads(checked.stdout)["contract_sha256"], pin)
            rechecked = run("--verify-stage", "--contract", "known.json", "--stage", "known",
                            "--require-contract-sha256", pin)
            self.assertEqual(rechecked.returncode, 1, rechecked.stderr)
            review = json.loads(rechecked.stdout)
            self.assertEqual(review["artifacts_match"], False)
            self.assertEqual(review["producer_executed"], False)
            self.assertNotIn("producer_exit", review)
            self.assertNotIn("ok", review)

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
