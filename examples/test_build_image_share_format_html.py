import unittest
from pathlib import Path
from examples.build_image_share_format_html import render
class BuildTest(unittest.TestCase):
    def test_exact_generated_file(self):
        html=render()
        self.assertEqual(html.encode("utf-8"),Path(__file__).with_name("image-share-format-offline.html").read_bytes())
        self.assertIn("connect-src 'none'",html);self.assertNotIn("<script src=",html);self.assertNotIn("<link rel=",html)
if __name__=="__main__":unittest.main()
