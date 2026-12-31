import unittest
from examples.html_fragment_receipt import fragment,observe,review

class Tests(unittest.TestCase):
    def test_utf8_and_exact_case(self):
        self.assertEqual(fragment("#%E5%BB%BA%E7%AD%91"),"建筑")
        r=observe('<h1 id="A-B">Target</h1><a href="#a-b">Go</a>')
        self.assertEqual(r[0]["target_count"],0)
    def test_duplicate_and_wrong_destination(self):
        r=observe('<h1 id="a">First</h1><h2 id="a">Second</h2><a href="#a">Go</a>')
        self.assertEqual(r[0]["target_count"],2)
        plan=[{"label":"Go","target":"a","target_text":"First"}]
        self.assertFalse(review(plan,r)["matched"])
        self.assertFalse(review(plan,observe('<h1 id="a">First</h1><h2 id="b">Second</h2><a href="#b">Go</a>'))["matched"])
    def test_nested_content_and_whitespace(self):
        r=observe('<h1 id="a">Hello <em>world</em></h1><a href="#a"> <b>Go</b> </a>')
        self.assertTrue(review([{"label":"Go","target":"a","target_text":"Hello world"}],r)["matched"])
    def test_unsupported_html_and_url(self):
        for s in ('<base href="x">','<script></script>','<div><b></div>','<a href="#bad%zz">x</a>','<a href="#:~:text=foo">x</a>','<a href="#">x</a>','<div/>'):
            with self.assertRaises(ValueError):observe(s)
    def test_repeated_link_order_and_count(self):
        r=observe('<h1 id="a">A</h1><h1 id="b">B</h1><a href="#a">X</a><a href="#b">X</a>')
        p=[{"label":"X","target":"a","target_text":"A"},{"label":"X","target":"b","target_text":"B"}]
        self.assertTrue(review(p,r)["matched"]);self.assertFalse(review(p[::-1],r)["matched"]);self.assertFalse(review(p[:1],r)["matched"])
