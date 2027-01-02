import unittest
from sqlite_wal_backup_replay import run


class WalBackupReplay(unittest.TestCase):
    def test_native_copy_vs_logical_backup(self):
        rows=run()
        self.assertEqual(len(rows),24)
        self.assertTrue(all(r["raw_integrity"] and r["backup_integrity"] for r in rows))
        self.assertTrue(all(r["backup_rows_match"] for r in rows))
        self.assertFalse(any(r["raw_rows_match"] for r in rows))
        self.assertEqual(sum(r["raw_count_match"] for r in rows),12)

        self.assertFalse(any(r["raw_receipt"] for r in rows))
        self.assertTrue(all(r["backup_receipt"] for r in rows))
