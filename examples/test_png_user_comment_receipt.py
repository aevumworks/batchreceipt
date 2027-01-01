import unittest
from examples.png_user_comment_receipt import decode_comment

class CommentTest(unittest.TestCase):
    def test_prefix(self):
        self.assertEqual(decode_comment(b"ASCII\0\0\0Screenshot"),"Screenshot")
        for value in (b"UNICODE\0\0x",b"ASCII\0\0\0a\0b"):
            with self.assertRaises(ValueError):decode_comment(value)
