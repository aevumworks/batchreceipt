import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from scripts.office_kit_input_receipt import verify

ROOT=Path(__file__).resolve().parents[1]

class InputReceiptTests(unittest.TestCase):
    def test_actual_inputs(self):
        manifest=json.loads((ROOT/"examples/office-kit-inputs.json").read_bytes())
        self.assertTrue(verify(ROOT,manifest)["matched"])
        with tempfile.TemporaryDirectory() as tmp:
            clone=Path(tmp)
            for r in manifest["files"]:
                path=clone/r["path"];path.parent.mkdir(parents=True,exist_ok=True)
                raw=(ROOT/r["path"]).read_bytes()
                if r["mode"]=="crlf-to-lf":raw=raw.replace(b"\r\n",b"\n").replace(b"\n",b"\r\n")
                path.write_bytes(raw)
            self.assertTrue(verify(clone,manifest)["matched"])
            file=clone/"examples/docx_batch_review_core.py"
            file.write_bytes(file.read_bytes()+b"\n# changed\n")
            r=verify(clone,manifest)
            self.assertEqual([x["path"] for x in r["rows"] if x["status"]=="changed"],["examples/docx_batch_review_core.py"])
            file.unlink()
            self.assertEqual([x["path"] for x in verify(clone,manifest)["rows"] if x["status"]=="missing"],["examples/docx_batch_review_core.py"])

if __name__=="__main__":unittest.main()
