import json,unittest
from pathlib import Path
from examples.pdf_heading_receipt import accepted
class HeadingTest(unittest.TestCase):
    def test_observed(self):
        for tag in ("6214","742"):
            rows=json.loads(Path(__file__).with_name(f"pdf-heading-{tag}-observed.json").read_text())["rows"]
            self.assertEqual(len(rows),32)
            expected=["HEADING","body text"]
            self.assertEqual(sum(not accepted(expected,r["plain"]) for r in rows),8)
            self.assertEqual(sum(not accepted(expected,r["layout"]) for r in rows),8)
            self.assertTrue(all(accepted(expected,r["layout_compact"]) for r in rows))
    def test_structure(self):
        self.assertTrue(accepted(["A","B"],"A\nB\n"))
        for text in ("AB","A B","B\nA","A\n\nB"):
            self.assertFalse(accepted(["A","B"],text))
