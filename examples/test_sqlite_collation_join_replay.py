import unittest
from sqlite_collation_join_replay import replay


class SQLiteCollationJoinReplay(unittest.TestCase):
    def test_native_same_count_lookup_can_attach_wrong_payload(self):
        result=replay()
        self.assertTrue(result["approved_unchanged"])
        self.assertEqual(result["producer_exit"],0)
        self.assertEqual(result["structural_exit"],0)
        rows=result["rows"]
        self.assertEqual([r["structural_status"] for r in rows],["ok"]*3)
        self.assertEqual([r["source_records"] for r in rows],[16]*3)
        self.assertEqual([r["output_records"] for r in rows],[16]*3)
        self.assertEqual([r["semantic_exit"] for r in rows],[0,1,1])
        self.assertEqual([r["review_records"] for r in rows],[0,3,2])
        self.assertEqual([[d["source_record"] for d in r["differences"]] for r in rows],
                         [[],[2,3,4],[6,7]])
        self.assertTrue(all(d["fields"]==["payload"] for r in rows for d in r["differences"]))
