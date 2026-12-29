import unittest
from examples.try_tiff_container import replay
class TryTiff(unittest.TestCase):
    def test_captured_writers_source_and_portable(self):
        r=replay()
        self.assertTrue(r["demo_ok"])
        self.assertTrue(r["source_portable_agree"])
        self.assertEqual([x["exit"] for x in r["cases"]],[1,0,0,1,1])
