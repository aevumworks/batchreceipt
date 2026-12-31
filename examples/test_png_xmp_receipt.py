import unittest
from examples.png_xmp_receipt import metadata,check_plan,raw_xmp
from examples.png_xmp_replay import packet

class Tests(unittest.TestCase):
    def test_order_independent_but_multiplicity_exact(self):
        a=metadata(packet(["a","b","a"],[("en","Hello"),("zh","你好")]))
        b=metadata(packet(["b","a","a"],[("zh","你好"),("en","Hello")]))
        self.assertEqual(a,b)
        self.assertNotEqual(a,metadata(packet(["a","b"],[("en","Hello"),("zh","你好")])))
    def test_absent_empty_and_literal(self):
        self.assertEqual(metadata(packet(None,None)),{"tags":None,"captions":None})
        self.assertEqual(metadata(packet([],[])),{"tags":[],"captions":{}})
        self.assertEqual(metadata(packet([], [("en","")])),{"tags":[],"captions":{"en":""}})
    def test_duplicate_language_refused(self):
        with self.assertRaises(ValueError):metadata(packet([], [("en","a"),("en","b")]))
    def test_document_type_refused(self):
        with self.assertRaises(ValueError):metadata('<!DOCTYPE x><x/>')
    def test_bounds_and_empty_language(self):
        with self.assertRaises(ValueError):check_plan({"source_sha256":"x","tags":[],"captions":{"":"a"}})
        with self.assertRaises(ValueError):raw_xmp(b"not PNG")
