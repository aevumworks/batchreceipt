"""Optional integration exercising the actual portable app and PowerShell."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
PWSH = shutil.which("pwsh")


@unittest.skipUnless(PWSH, "requires PowerShell 7.4 or newer")
class SaveReceiptPowerShellTest(unittest.TestCase):
    def test_native_exit_and_report_write_failure(self):
        version = subprocess.check_output([PWSH, "-NoProfile", "-NonInteractive",
                                           "-Command", "$PSVersionTable.PSVersion.ToString()"],
                                          text=True).strip()
        if tuple(map(int, version.split(".")[:2])) < (7, 4):
            self.skipTest("requires PowerShell 7.4 or newer")
        with TemporaryDirectory(prefix="receipt test ") as td:
            root = Path(td).resolve()
            app = root / "batchreceipt.pyz"
            subprocess.run([sys.executable, str(ROOT / "scripts/build_zipapp.py"),
                            "--out", str(app)], check=True, capture_output=True)
            script = ROOT / "examples/save_receipt.ps1"

            def run(mode, stage, report):
                return subprocess.run([PWSH, "-NoProfile", "-NonInteractive", "-File",
                                       str(script), "-Python", sys.executable, "-App", str(app),
                                       "-Stage", str(stage), "-Report", str(report),
                                       "-Mode", mode], capture_output=True)

            for mode, status, producer, retry in (
                ("partial", 1, 0, ["b"]), ("all", 0, 0, []), ("failed", 1, 7, [])
            ):
                with self.subTest(mode=mode):
                    stage, report = root / f"stage-{mode}", root / f"receipt-{mode}.json"
                    proc = run(mode, stage, report)
                    self.assertEqual(proc.returncode, status, proc.stderr)
                    data = json.loads(report.read_bytes())
                    self.assertEqual(json.loads(proc.stdout), data)
                    self.assertEqual(data["producer_exit"], producer)
                    self.assertEqual(data["retry_candidates"], retry)
            # A successful producer is not a successful handoff if saving
            # the receipt fails. The output path's parent deliberately doesn't exist.
            missing = root / "missing" / "receipt.json"
            proc = run("all", root / "stage-write-failure", missing)
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse(missing.exists())
