import hashlib
import json
from pathlib import Path
import shutil
import unittest

from scripts.build_zipapp import build
from scripts.portable_checkout_replay import run


ROOT = Path(__file__).resolve().parent


class PortableCheckoutTests(unittest.TestCase):
    def check_controls(self, rows):
        self.assertEqual(len(rows), 8)
        self.assertEqual(len({(r["policy"], r["autocrlf"], r["eol"]) for r in rows}), 8)
        self.assertTrue(all(r["clean_working_directory"] for r in rows))
        self.assertTrue(all(r["demo"] == {"--demo": True, "--demo-recovery": True} for r in rows))
        pinned = [r for r in rows if r["policy"] == "pinned"]
        self.assertEqual(len(pinned), 4)
        self.assertEqual(len({r["zipapp_sha256"] for r in pinned}), 1)
        for r in pinned:
            self.assertEqual(r["source_sha256"], r["checkout_sha256"])
            self.assertEqual(r["checkout_crlf"], {"batchreceipt.py": 0, "LICENSE": 0})
        return pinned

    def test_archived_actual_git_controls(self):
        rows = json.loads((ROOT / "examples/portable-checkout/git-2.56.1-linux.json").read_text())
        pinned = self.check_controls(rows)
        before = [r for r in rows if r["policy"] == "unmarked" and r["autocrlf"] == "true"][0]
        self.assertNotEqual(before["zipapp_sha256"], pinned[0]["zipapp_sha256"])
        self.assertNotEqual(before["source_sha256"], before["checkout_sha256"])
        self.assertGreater(before["checkout_crlf"]["batchreceipt.py"], 0)

    @unittest.skipUnless(shutil.which("git"), "Git is required for checkout replay")
    def test_actual_checkout_and_executable_zipapp(self):
        rows = run()
        pinned = self.check_controls(rows)
        expected = hashlib.sha256(build(ROOT)).hexdigest()
        self.assertTrue(all(r["zipapp_sha256"] == expected for r in pinned))


if __name__ == "__main__":
    unittest.main()
