import hashlib
import importlib.util
import unittest
from examples.pdf_annotation_occurrence_receipt import review
from examples.pdf_vertex_occurrence_replay import run,pdf,FIXTURES

@unittest.skipUnless(importlib.util.find_spec("pypdf"),"requires pypdf")
class VertexTests(unittest.TestCase):
    def test_native_rounding_and_independent_controls(self):
        r=run()
        self.assertEqual(len(r["rows"]),24)
        self.assertTrue(all(x["equal_rect"] and x["equal_counts"] for x in r["rows"]))
        if r["pypdf"] in ("6.21.4","7.4.2"):
            self.assertEqual(sum(x["matched"] for x in r["rows"]),4)

    def test_reordered_vertices_and_unsupported(self):
        from pypdf.generic import NameObject,NumberObject
        for kind in ("/Polygon","/PolyLine"):
            p=FIXTURES[2];source=pdf(kind,p,exact=True);pin=hashlib.sha256(source).hexdigest()
            reordered=pdf(kind,p[::-1],exact=True)
            self.assertEqual(review(source,reordered,pin,"1")["different_annotation_positions"],[1])
            for change in (
                lambda a:a[NameObject("/Vertices")].pop(),
                lambda a:a.__setitem__(NameObject("/CA"),NumberObject(1)),
                lambda a:a[NameObject("/Vertices")].__setitem__(0,NameObject("/bad")),
            ):
                with self.assertRaises(ValueError):
                    review(source,pdf(kind,p,exact=True,alter=change),pin,"1")
