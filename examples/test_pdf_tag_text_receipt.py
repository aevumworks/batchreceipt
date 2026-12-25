import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pdf_tag_text_receipt import inspect_structure


@unittest.skipUnless(shutil.which("pdfinfo") and all(importlib.util.find_spec(m)
    for m in ("pypdf", "pypdfium2", "PIL", "reportlab")), "optional tag fixture tools unavailable")
class ActualTagTextReceiptTests(unittest.TestCase):
    def test_tag_only_change_fails_and_untagged_is_unverified(self):
        from pdf_tag_order_replay import tagged_pair
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            approved, changed = tagged_pair(directory)
            untagged = directory / "raw.pdf"
            inputs = {p: p.read_bytes() for p in (approved, changed, untagged)}
            def call(a, b):
                return subprocess.run([sys.executable, str(Path(__file__).with_name("pdf_tag_text_receipt.py")),
                                       str(a), str(b)], capture_output=True, text=True)
            for reference, candidate, expected in [
                (approved, approved, 0), (approved, changed, 1),
                (approved, untagged, 2), (untagged, untagged, 2)
            ]:
                with self.subTest(expected=expected):
                    result = call(reference, candidate)
                    self.assertEqual(result.returncode, expected, result.stderr)
                    self.assertNotIn("LEFT-01", result.stdout + result.stderr)
                    if expected != 2:
                        self.assertEqual(json.loads(result.stdout), {"matched": expected == 0})
            self.assertEqual(inputs, {p: p.read_bytes() for p in inputs})
            with patch("pdf_tag_text_receipt.pdfinfo", side_effect=["Tagged: yes\n", "Document\n  P\n"]):
                with self.assertRaisesRegex(ValueError, "no nonempty"):
                    inspect_structure(approved)
