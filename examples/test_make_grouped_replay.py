import unittest

from examples.make_grouped_replay import make_available, run


@unittest.skipUnless(make_available(), "requires POSIX and GNU Make >= 4.3")
class GroupedMakeReplayTests(unittest.TestCase):
    def test_freshness_and_identity_are_distinct(self):
        rows = run()
        self.assertEqual([(r["make_exit"], r["make_question_exit"],
                           r["receipt_producer_exit"], r["receipt_exit"], r["retry"])
                          for r in rows], [
            (0, 0, 0, 0, []),
            (0, 1, 0, 1, ["b"]),
            (0, 0, 0, 1, ["a", "b"]),
        ])
