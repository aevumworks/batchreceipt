import unittest
from examples.pandoc_paragraph_receipt import review
def doc(*rows):
    return {'blocks':[{'t':'Para','c':[{'t':'Str','c':t} for t in row]} for row in rows]}
class TestParagraphs(unittest.TestCase):
    def test_same_text_two_paragraphs(self):
        r=review(['First second.'],doc(['First'],['second.']))
        self.assertTrue(r['text_matches']);self.assertFalse(r['matched']);self.assertEqual(r['observed_boundaries'],[5])
    def test_soft_break(self):
        a={'blocks':[{'t':'Para','c':[{'t':'Str','c':'a'},{'t':'SoftBreak'},{'t':'Str','c':'b'}]}]}
        self.assertTrue(review(['a b'],a)['matched'])
    def test_literal_unicode(self):
        self.assertFalse(review(['a\u00a0b'],doc(['a b']))['text_matches'])
        self.assertTrue(review(['é'],doc(['é']))['matched'])
    def test_nonplain_unavailable(self):
        with self.assertRaises(ValueError):review(['a'],{'blocks':[{'t':'Header','c':[]}]})
        with self.assertRaises(ValueError):review(['a'],{'blocks':[{'t':'Para','c':[{'t':'LineBreak'}]}]})
if __name__=='__main__':unittest.main()
