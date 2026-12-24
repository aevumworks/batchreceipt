import importlib.util
from pathlib import Path
import tempfile
import unittest

from m49_null_replay import read_codes, replay


@unittest.skipUnless(importlib.util.find_spec("pandas") and importlib.util.find_spec("lxml"),
                     "optional pandas and lxml replay dependencies")
class M49ReplayTests(unittest.TestCase):
    def test_schema_and_null_join(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "m49.html"
            path.write_text("""<table id="downloadTableEN">
            <tr><th>Country or Area</th><th>ISO-alpha2 Code</th><th>ISO-alpha3 Code</th></tr>
            <tr><td>Namibia</td><td>NA</td><td>NAM</td></tr>
            <tr><td>Japan</td><td>JP</td><td>JPN</td></tr>
            </table>""", encoding="utf-8")
            original = path.read_bytes()
            result = replay(read_codes(path))
            baseline = result["imports"]["default_string"]
            self.assertEqual((baseline["rows"], baseline["grain_review"], baseline["id_review"]),
                             (2, 0, 1))
            self.assertEqual(baseline["id_flags"][0]["key"], "NAM")
            self.assertEqual(result["imports"]["literal_string"]["id_review"], 0)
            joins = result["synthetic_transactions"]
            self.assertEqual(joins["default_pandas"], {"known": "NAM", "unknown": "NAM"})
            self.assertEqual(joins["explicit_pandas"], {"known": "NAM", "unknown": None})
            self.assertEqual(joins["sqlite_explicit_null"], joins["explicit_pandas"])
            self.assertEqual(path.read_bytes(), original)

    def test_missing_table_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "m49.html"
            path.write_text("<html><body>No table</body></html>", encoding="utf-8")
            with self.assertRaises(ValueError):
                read_codes(path)
