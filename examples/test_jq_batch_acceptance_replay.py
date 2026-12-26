import shutil
import unittest

from jq_batch_acceptance_replay import replay


@unittest.skipUnless(shutil.which("jq"), "optional jq executable unavailable")
class JqBatchAcceptanceReplayTest(unittest.TestCase):
    def test_real_jq_last_and_all_vs_receipt(self):
        cases = replay()["cases"]
        self.assertEqual(list(cases), ["complete", "failed_first", "failed_last", "empty",
                                       "missing", "duplicate", "unexpected", "incomplete_body"])
        self.assertEqual([x["last_exit"] for x in cases.values()], [0, 0, 1, 4, 0, 0, 0, 0])
        self.assertEqual([x["all_exit"] for x in cases.values()], [0, 1, 1, 0, 0, 0, 0, 0])
        self.assertEqual([x["receipt_exit"] for x in cases.values()], [0, 1, 1, 1, 1, 1, 1, 1])
        self.assertEqual(cases["missing"]["unobserved"], ["a"])
        self.assertEqual(cases["duplicate"]["duplicates"], ["a"])
        self.assertEqual(cases["unexpected"]["unexpected"], ["c"])
        self.assertEqual(cases["incomplete_body"]["not_completed"], ["a"])
