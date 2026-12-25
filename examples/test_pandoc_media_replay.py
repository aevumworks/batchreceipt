import importlib.util
import shutil
import unittest

from pandoc_media_replay import replay


@unittest.skipUnless(shutil.which("pandoc") and importlib.util.find_spec("docx")
                     and importlib.util.find_spec("PIL"), "requires Pandoc, python-docx and Pillow")
class PandocMediaReplayTest(unittest.TestCase):
    def test_actual_conversion_and_delivery(self):
        rows = replay()["rows"]
        self.assertEqual([r["producer_exit"] for r in rows], [0, 0, 0])
        self.assertEqual([r["receipt_exit"] for r in rows], [1, 0, 0])
        self.assertEqual([r["ordered_source_match"] for r in rows], [False, True, True])
