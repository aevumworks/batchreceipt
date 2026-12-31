import unittest
from examples.m4b_chapter_receipt import review

class ChapterTests(unittest.TestCase):
    def test_exact_times_not_decimal_display(self):
        a=[{"title":"章","start_us":1000,"end_us":2000}]
        b={"chapters":[{"start":1,"end":2,"time_base":"1/1000","start_time":"bogus","tags":{"title":"章"}}]}
        self.assertTrue(review(a,b)["matched"])
        b["chapters"][0]["time_base"]="1/2000"
        self.assertEqual(review(a,b)["different"],[{"index":0,"fields":["start","end"]}])
    def test_missing_wrong_title(self):
        a=[{"title":"one","start_us":0,"end_us":1000}]
        self.assertFalse(review(a,{"chapters":[]})["matched"])
        b={"chapters":[{"start":0,"end":1,"time_base":"1/1000"}]}
        self.assertEqual(review(a,b)["different"],[{"index":0,"fields":["title"]}])
    def test_bad_plan(self):
        with self.assertRaises(ValueError):review([{"title":"x","start_us":0,"end_us":0}],{"chapters":[]})
        with self.assertRaises(ValueError):review([],{"chapters":[{"start":0,"end":1,"time_base":"1/0"}]})
