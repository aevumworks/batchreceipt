import json
from pathlib import Path
import tempfile
import unittest
from examples.pdf_heading_stage import publish,sha
D=Path(__file__).with_name("pdf-heading-demo")
class StageTest(unittest.TestCase):
    def test_pinned_output(self):
        spec=json.loads((D/"approved.json").read_bytes())
        self.assertEqual(spec["source_sha256"],sha((D/"source.pdf").read_bytes()))
        actual=(D/"delivered.json").read_bytes()
        product=json.loads(actual)
        self.assertEqual(product["plan_sha256"],sha((D/"approved.json").read_bytes()))
        self.assertEqual(product["pages"],spec["pages"])
        for tag in ("6214","742"):
            d=json.loads(Path(__file__).with_name(f"pdf-heading-stage-{tag}-observed.json").read_text())
            rows=d["observations"]
            self.assertEqual(len(rows),7)
            self.assertEqual([r["case"] for r in rows if r["accepted"]],["compact"])
            self.assertEqual(rows[0]["sha256"],sha(actual))
            self.assertTrue(rows[-1]["preserved"])
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"done.json"
            publish(dest,b"data")
            with self.assertRaises(FileExistsError):publish(dest,b"other")
            self.assertEqual(dest.read_bytes(),b"data")
            self.assertEqual(list(Path(tmp).iterdir()),[dest])
