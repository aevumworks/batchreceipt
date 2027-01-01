import unittest
from pathlib import Path
from examples.build_linkwarden_backup_html import render

class OfflineBuildTest(unittest.TestCase):
    def test_exact_source_generated_page(self):
        path=Path(__file__).with_name("linkwarden-backup-offline.html")
        generated=render()
        self.assertEqual(generated.encode("utf-8"),path.read_bytes())
        self.assertIn("connect-src 'none'",generated)
        self.assertNotIn('<script src=',generated)
        self.assertNotIn('<link rel=',generated)
        self.assertIn("3c062018e0fa428070491c0b31c2d5ef7e5b4e41674efb8870d0722c769cfbfa",generated)

if __name__=="__main__":unittest.main()
