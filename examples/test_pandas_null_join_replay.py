import importlib.util
import unittest

from pandas_null_join_replay import replay


@unittest.skipUnless(importlib.util.find_spec("pandas"), "pandas unavailable")
class PandasNullJoinReplay(unittest.TestCase):
    def test_same_grain_and_one_to_one_do_not_establish_null_policy(self):
        report = replay()
        self.assertTrue(report["approved_unchanged"])
        self.assertEqual((report["producer_exit"], report["structural_exit"]), (0, 0))
        rows = report["rows"]
        self.assertEqual([row["policy"] for row in rows], [
            "sqlite_equal", "sqlite_null_safe", "pandas_default", "pandas_no_null_lookup"
        ])
        self.assertTrue(all(row["source_records"] == row["output_records"] == 5 for row in rows))
        self.assertTrue(all(row["structural_status"] == "ok" and row["grain_exit"] == 0 for row in rows))
        self.assertEqual([row["semantic_exit"] for row in rows], [0, 1, 1, 0])
        self.assertEqual([row["review_records"] for row in rows], [0, 1, 1, 0])
        for row in (rows[1], rows[2]):
            self.assertEqual(row["differences"], [{
                "source_record": 2, "output_record": 2, "status": "changed_text",
                "fields": ["payload", "matched"]
            }])
