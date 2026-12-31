"""Simple Square declaration delivery, not a visual rendering check."""
import hashlib
import importlib.util
from io import BytesIO
import unittest

from examples.pdf_annotation_occurrence_receipt import review

HAVE=all(importlib.util.find_spec(x) for x in ("pypdf","pymupdf"))

def source(fill):
    from pypdf import PdfWriter
    from pypdf.annotations import Rectangle,Text
    w=PdfWriter()
    for n in (200,210):
        w.add_blank_page(n,200)
    w.add_annotation(0,Rectangle(rect=(10,10,40,40),interior_color=fill))
    w.add_annotation(0,Text(text="note",rect=(60,10,80,30)))
    w.add_annotation(1,Rectangle(rect=(20,20,50,60)))
    out=BytesIO();w.write(out);return out.getvalue()

def independent(raw):
    import pymupdf
    with pymupdf.open(stream=raw,filetype="pdf") as doc:
        return [tuple((a.type[1],tuple(a.colors["fill"] or ()),a.info["content"])
                      for a in (p.annots() or ())) for p in doc]

@unittest.skipUnless(HAVE,"requires native PDF libraries")
class SquareOccurrenceTests(unittest.TestCase):
    def test_repeated_page_receipts(self):
        from pypdf import PdfReader,PdfWriter
        raw=source("FF0000");pin=hashlib.sha256(raw).hexdigest();expected=independent(raw)
        for roster in ([0,0],[1,0,1],[0,1,0,1],[1,0]):
            for separate in (False,True):
                w=PdfWriter()
                if separate:
                    for i in roster:w.append(PdfReader(BytesIO(raw)),pages=[i],import_outline=False)
                else:w.append(PdfReader(BytesIO(raw)),pages=roster,import_outline=False)
                out=BytesIO();w.write(out);candidate=out.getvalue()
                observed=independent(candidate)
                wanted=[expected[i] for i in roster]
                bad=[i for i,(a,b) in enumerate(zip(wanted,observed),1) if a!=b]
                result=review(raw,candidate,pin,",".join(str(i+1) for i in roster))
                self.assertEqual(result["different_annotation_positions"],bad)
                self.assertEqual(result["matched"],separate or len(set(roster))==len(roster))
    def test_equal_counts_different_fill_and_unsupported(self):
        from pypdf import PdfReader,PdfWriter
        from pypdf.generic import NameObject,NumberObject
        raw=source("FF0000");pin=hashlib.sha256(raw).hexdigest()
        result=review(raw,source("00FF00"),pin,"1,2")
        self.assertEqual(result["actual_annotations_per_page"],[2,1])
        self.assertEqual(result["different_annotation_positions"],[1])
        self.assertTrue(review(raw,raw,pin,"1,2")["matched"])
        absent=source(None)
        self.assertEqual(review(absent,source("000000"),hashlib.sha256(absent).hexdigest(),"1,2")["different_annotation_positions"],[1])
        w=PdfWriter();w.append(PdfReader(BytesIO(raw)))
        w.pages[0]["/Annots"][0].get_object()[NameObject("/CA")]=NumberObject(1)
        out=BytesIO();w.write(out)
        with self.assertRaises(ValueError):
            review(raw,out.getvalue(),pin,"1,2")

if __name__=="__main__":unittest.main()
