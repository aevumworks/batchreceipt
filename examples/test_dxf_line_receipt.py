import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from dxf_line_receipt import compare, inspect


class UnitMathTests(unittest.TestCase):
    def test_units_and_explicit_tolerance(self):
        self.assertTrue(compare(1.2, 6, 1200, 0.001)["matched"])
        self.assertTrue(compare(1, 1, 25.4, 0.001)["matched"])
        self.assertTrue(compare(1, 2, 304.8, 0.001)["matched"])
        self.assertTrue(compare(120, 5, 1200, 0.001)["matched"])
        self.assertFalse(compare(1200, 6, 1200, 0.001)["matched"])
        self.assertFalse(compare(1201, 4, 1200, 0.001)["matched"])
        self.assertTrue(compare(1201, 4, 1200, 1)["matched"])
        for args in ((1200, 0, 1200, 1), (1200, None, 1200, 1),
                     (1200, 99, 1200, 1), (0, 4, 0, 1),
                     (float("inf"), 4, 1, 1), (1, 4, 1, -1)):
            with self.assertRaises(ValueError):
                compare(*args)


@unittest.skipUnless(importlib.util.find_spec("ezdxf"), "optional ezdxf unavailable")
class DXFIntegrationTests(unittest.TestCase):
    def test_saved_dxf_header_and_coordinates_are_independent(self):
        import ezdxf
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for label, units, length, expected_exit in (
                ("default", None, 1200, 1), ("mm", 4, 1200, 0),
                ("m", 6, 1.2, 0), ("unitless", 0, 1200, 2),
            ):
                doc = ezdxf.new("R2010") if units is None else ezdxf.new("R2010", units=units)
                line = doc.modelspace().add_line((0, 0), (length, 0))
                path = root / f"{label}.dxf"
                doc.saveas(path)
                source_digest = hashlib.sha256(path.read_bytes()).digest()
                cmd = [sys.executable, str(Path(__file__).with_name("dxf_line_receipt.py")),
                       str(path), "--handle", line.dxf.handle,
                       "--expected-mm", "1200", "--tolerance-mm", "0.001"]
                proc = subprocess.run(cmd, text=True, capture_output=True)
                self.assertEqual(proc.returncode, expected_exit, proc.stderr)
                if expected_exit != 2:
                    self.assertEqual(json.loads(proc.stdout)["matched"], expected_exit == 0)
                self.assertEqual(hashlib.sha256(path.read_bytes()).digest(), source_digest)

    def test_missing_units_and_block_member_abstain(self):
        import ezdxf
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "model.dxf"
            doc = ezdxf.new("R2010", units=4)
            line = doc.modelspace().add_line((0, 0), (1200, 0))
            block_line = doc.blocks.new("fictional").add_line((0, 0), (1200, 0))
            doc.saveas(path)
            with self.assertRaises(ValueError):
                inspect(path, block_line.dxf.handle, 1200, 1)
            text = path.read_text().splitlines(keepends=True)
            i = next(i for i, s in enumerate(text) if s.strip() == "$INSUNITS")
            del text[i-1:i+3]
            path.write_text("".join(text))
            with self.assertRaises(ValueError):
                inspect(path, line.dxf.handle, 1200, 1)


if __name__ == "__main__":
    unittest.main()
