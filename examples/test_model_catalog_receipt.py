import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from model_catalog_receipt import audit


def page(names, token=None):
    result = {"models": [{"name": name} for name in names]}
    if token is not None:
        result["nextPageToken"] = token
    return json.dumps(result)


class CatalogReceiptTest(unittest.TestCase):
    def test_terminal_and_empty_intermediate(self):
        report, names = audit([page(["a"], "p2"), page([], "p3"), page(["b"])], 0)
        self.assertTrue(report["matches"])
        self.assertEqual(names, ["a", "b"])
        self.assertEqual(audit([page([])], 0)[1], [])

    def test_truncation_and_partial_failure(self):
        for code in (0, 2):
            report, names = audit([page(["a"], "next")], code)
            self.assertFalse(report["matches"])
            self.assertIsNone(names)
            self.assertIn("no_observed_terminal", [r["reason"] for r in report["errors"]])
        self.assertFalse(audit([page(["a"])], 1)[0]["matches"])

    def test_repeat_and_after_terminal(self):
        for lines in ([page(["a"], "x"), page(["b"], "x")],
                      [page(["a"], "x"), page(["a"])],
                      [page(["a"]), page(["b"])]):
            self.assertFalse(audit(lines, 0)[0]["matches"])
        self.assertFalse(audit([], 0)[0]["matches"])

    def test_refuse_projected_or_invalid_schema(self):
        for line in ('"models/foo"', '{"models":[],"nextPageToken":null}',
                     '{"models":[{}]}', '{"models":[],"models":[]}',
                     '{"models":NaN}', '{"models":[]'):
            with self.assertRaises(ValueError):
                audit([line], 0)

    def test_cli_withholds_partial_projection(self):
        with TemporaryDirectory() as td:
            path = Path(td) / "pages.ndjson"
            cmd = [sys.executable, str(Path(__file__).with_name("model_catalog_receipt.py")),
                   str(path), "--producer-exit", "0", "--names"]
            path.write_text(page(["a"], "next") + "\n", encoding="utf-8")
            res = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual((res.returncode, res.stdout), (1, ""))
            path.write_text(page(["a"], "next") + "\n" + page(["b"]) + "\n", encoding="utf-8")
            res = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(res.returncode, 0)
            self.assertEqual(json.loads(res.stdout), ["a", "b"])
