import hashlib
import importlib.util
from io import BytesIO
import unittest
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from examples.pdf_widget_occurrence_receipt import review,inspect
from examples.test_pdf_annotation_occurrence_receipt import result

HAVE=all(importlib.util.find_spec(x) for x in ("pypdf","pymupdf","reportlab"))


def source():
    from reportlab.pdfgen import canvas
    f=BytesIO();c=canvas.Canvas(f,pagesize=(240,180))
    for i in range(2):
        c.drawString(30,130,f"Fixture {i}")
        c.acroForm.textfield(name=f"field{i}",value=f"value{i}",x=30,y=60,width=130,height=24)
        c.showPage()
    c.save();return f.getvalue()


def independent(raw):
    import pymupdf
    with pymupdf.open(stream=raw,filetype="pdf") as doc:
        return [(hashlib.sha256(p.get_pixmap(annots=False).samples).hexdigest(),
                 tuple((w.field_name,w.field_value,w.xref) for w in (p.widgets() or ()))) for p in doc]


def independently_named(raw,positions):
    from pypdf import PdfReader,PdfWriter
    from pypdf.generic import NameObject,TextStringObject
    w=PdfWriter()
    for pos,i in enumerate(positions,1):
        r=PdfReader(BytesIO(raw));f=r.pages[i]["/Annots"][0].get_object()
        f[NameObject("/T")]=TextStringObject(f"{f['/T']}__page_{pos}")
        w.append(r,pages=[i])
    b=BytesIO();w.write(b);return b.getvalue()


@unittest.skipUnless(HAVE,"requires native PDF libraries")
class WidgetOccurrenceTests(unittest.TestCase):
    def test_actual_ownership_and_presence(self):
        raw=source();pin=hashlib.sha256(raw).hexdigest();original=independent(raw)
        for mode in ("append","merge","separate","add"):
            for idx in ([0,0],[0,1,0],[1,0,1],[1,0]):
                candidate=result(raw,mode,idx);observed=independent(candidate)
                self.assertEqual([x[0] for x in observed],[original[i][0] for i in idx])
                r=review(raw,candidate,pin,",".join(str(i+1) for i in idx))
                self.assertEqual(r["actual_widgets_per_page"],[len(x[1]) for x in observed])
                repeated=len(set(idx))!=len(idx)
                if mode in ("append","merge"):
                    self.assertEqual(r["matched"],not repeated)
                    self.assertEqual(bool(r["different_widget_positions"]),repeated)
                elif mode=="separate":
                    self.assertFalse(r["different_widget_positions"])
                    self.assertEqual(bool(r["shared_widget_objects"]),repeated)
                    self.assertEqual(r["matched"],not repeated)
                else:
                    self.assertFalse(r["matched"])
                    self.assertTrue(r["unregistered_widget_occurrences"])

    def test_cli_and_literal_value_negative(self):
        from pypdf import PdfReader,PdfWriter
        from pypdf.generic import NameObject,TextStringObject
        raw=source();pin=hashlib.sha256(raw).hexdigest()
        w=PdfWriter();w.append(PdfReader(BytesIO(raw)))
        w.pages[0]["/Annots"][0].get_object()[NameObject("/V")]=TextStringObject("wrong")
        f=BytesIO();w.write(f)
        r=review(raw,f.getvalue(),pin,"1,2")
        self.assertEqual(r["different_widget_positions"],[1])
        self.assertEqual(r["actual_widgets_per_page"],[1,1])
        with TemporaryDirectory() as td:
            src,out=Path(td)/"source.pdf",Path(td)/"candidate.pdf"
            src.write_bytes(raw);candidate=independently_named(raw,[0,0]);out.write_bytes(candidate)
            cmd=[sys.executable,"-B","-m","examples.pdf_widget_occurrence_receipt",str(src),str(out),"--source-sha256",pin,"--reference-pages","1,1"]
            for extra,code in ((["--suffix-position"],0),([],1)):
                p=subprocess.run(cmd+extra,capture_output=True,text=True)
                self.assertEqual(p.returncode,code,p.stderr)
            self.assertEqual(src.read_bytes(),raw);self.assertEqual(out.read_bytes(),candidate)

    def test_explicit_position_names_and_wrong_plan(self):
        raw=source();pin=hashlib.sha256(raw).hexdigest()
        for idx in ([0,0],[0,1,0],[1,0,1],[1,0]):
            candidate=independently_named(raw,idx)
            selection=",".join(str(i+1) for i in idx)
            r=review(raw,candidate,pin,selection,suffix_position=True)
            self.assertTrue(r["matched"],r)
            obs=independent(candidate); xrefs=[w[2] for _,widgets in obs for w in widgets]
            self.assertEqual(len(set(xrefs)),len(xrefs))
            self.assertFalse(review(raw,candidate,pin,selection)["matched"])
        with self.assertRaises(ValueError):review(raw,raw,"0"*64,"1,2")

if __name__=="__main__":unittest.main()
