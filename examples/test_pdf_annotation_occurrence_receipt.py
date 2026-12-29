"""Actual pypdf append/merge repeated pages with independent PyMuPDF evidence."""
import hashlib
import importlib.util
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from examples.pdf_annotation_occurrence_receipt import review

HAVE=all(importlib.util.find_spec(x) for x in ("pypdf","pymupdf","reportlab"))


def source(note_prefix="note",uri_prefix="fixture"):
    from pypdf import PdfReader,PdfWriter
    from pypdf.annotations import Text,Link
    from reportlab.pdfgen import canvas
    f=BytesIO();c=canvas.Canvas(f,pagesize=(200,200))
    for i in range(2):
        c.drawString(42,135,"Fixture page "+str(i+1));c.showPage()
    c.save();w=PdfWriter();w.append(PdfReader(f))
    for i in range(2):
        w.add_annotation(i,Text(text=f"{note_prefix}-{i}",rect=(10,10,30,30)))
        w.add_annotation(i,Link(rect=(40,20,80,40),url=f"https://example.invalid/{uri_prefix}-{i}"))
    f=BytesIO();w.write(f);return f.getvalue()


def result(raw,mode,indices):
    from pypdf import PdfReader,PdfWriter
    r=PdfReader(BytesIO(raw));w=PdfWriter()
    if mode=="append":w.append(r,pages=indices)
    elif mode=="merge":w.merge(0,r,pages=indices)
    elif mode=="separate":
        for i in indices:w.append(r,pages=[i])
    else:
        for i in indices:w.add_page(r.pages[i])
    b=BytesIO();w.write(b);return b.getvalue()


def independent(raw):
    import pymupdf
    with pymupdf.open(stream=raw,filetype="pdf") as doc:
        return [(hashlib.sha256(p.get_pixmap(annots=False).samples).hexdigest(),
                 tuple(a.info["content"] for a in (p.annots() or ())),
                 tuple(link["uri"] for link in p.get_links())) for p in doc]


@unittest.skipUnless(HAVE,"requires native PDF libraries")
class AnnotationOccurrenceTests(unittest.TestCase):
    def test_actual_repeated_pages(self):
        raw=source();pin=hashlib.sha256(raw).hexdigest();base=independent(raw)
        for mode in ("append","merge","separate","add"):
            for idx in ([0,0],[0,1,0],[1,0,1],[1,0]):
                candidate=result(raw,mode,idx)
                observed=independent(candidate)
                expected=[base[i] for i in idx]
                self.assertEqual([x[0] for x in expected],[x[0] for x in observed])
                r=review(raw,candidate,pin,",".join(str(i+1) for i in idx))
                wrong=[i for i,(a,b) in enumerate(zip(expected,observed),1) if a[1:]!=b[1:]]
                self.assertEqual(r["different_annotation_positions"],wrong,(mode,idx,r))
                self.assertEqual(r["matched"],not (mode in ("append","merge") and len(set(idx))<len(idx)))
    def test_cli_and_unsupported_annotation(self):
        from pypdf import PdfReader,PdfWriter
        from pypdf.annotations import FreeText
        raw=source();pin=hashlib.sha256(raw).hexdigest()
        with TemporaryDirectory() as d:
            src,out=Path(d)/"source.pdf",Path(d)/"candidate.pdf"
            src.write_bytes(raw)
            cmd=[sys.executable,"-B","-m","examples.pdf_annotation_occurrence_receipt",str(src),str(out),"--source-sha256",pin,"--reference-pages","1,1"]
            for mode,code in (("append",1),("separate",0)):
                data=result(raw,mode,[0,0]);out.write_bytes(data)
                p=subprocess.run(cmd,capture_output=True,text=True)
                self.assertEqual(p.returncode,code,p.stderr)
                self.assertEqual(src.read_bytes(),raw)
                self.assertEqual(out.read_bytes(),data)
            self.assertEqual(subprocess.run(cmd[:7]+["0"*64,"--reference-pages","1,1"],capture_output=True).returncode,2)
        w=PdfWriter();w.append(PdfReader(BytesIO(raw)))
        w.add_annotation(0,FreeText(text="other type",rect=(10,50,90,70)))
        f=BytesIO();w.write(f)
        with self.assertRaises(ValueError):review(raw,f.getvalue(),pin,"1,2")

    def test_counts_equal_but_text_or_target_changes(self):
        raw=source();pin=hashlib.sha256(raw).hexdigest()
        for bad in (source(note_prefix="other"),source(uri_prefix="other")):
            self.assertEqual([x[0] for x in independent(raw)],[x[0] for x in independent(bad)])
            r=review(raw,bad,pin,"1,2")
            self.assertEqual(r["actual_annotations_per_page"],[2,2])
            self.assertEqual(r["different_annotation_positions"],[1,2])
        self.assertTrue(review(raw,raw,pin,"1,2")["matched"])
        with self.assertRaises(ValueError):review(raw,raw,"0"*64,"1,2")
        with self.assertRaises(ValueError):review(raw,raw,pin,"3")

if __name__=="__main__":unittest.main()
