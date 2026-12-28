import hashlib
from importlib.util import find_spec
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from examples.docx_revision_receipt import compare,inventory,W

class DocxRevisionTests(unittest.TestCase):
    def test_literal_markers_and_refuse_unsupported_source(self):
        import io
        from zipfile import ZipFile
        def package(xml):
            stream=io.BytesIO()
            with ZipFile(stream,"w") as z:z.writestr("word/document.xml",xml)
            return stream.getvalue()
        raw=package(f'<w:document xmlns:w="{W}"><w:body><w:p><w:ins><w:r><w:t>new</w:t></w:r></w:ins></w:p></w:body></w:document>')
        self.assertEqual(len(inventory(raw)["word/document.xml"]),1)
        self.assertTrue(compare(raw,raw,hashlib.sha256(raw).hexdigest())["matched"])
        with self.assertRaises(ValueError):compare(raw,raw,"0"*64)
        with self.assertRaises(ValueError):inventory(package(f'<w:other xmlns:w="{W}"/>'))
        with self.assertRaises(ValueError):inventory(package(f'<!DOCTYPE x><w:document xmlns:w="{W}"/>'))
    @unittest.skipUnless(find_spec("docx"),"native python-docx optional")
    def test_native_equal_paragraphs_different_revision_history(self):
        from docx import Document
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);files={}
            for name,history,header in (("clean",None,False),("history-a","DRAFT-A",False),
                                       ("history-b","DRAFT-B",False),("header-history","DRAFT-A",True)):
                d=Document();p=d.add_paragraph("Approved statement")
                if history:
                    if header:p=d.sections[0].header.paragraphs[0]
                    e=OxmlElement("w:del");e.set(qn("w:id"),"1");e.set(qn("w:author"),"Fixture")
                    r=OxmlElement("w:r");t=OxmlElement("w:delText");t.text=history;r.append(t);e.append(r);p._p.append(e)
                path=root/(name+".docx");d.save(path);files[name]=path
                self.assertEqual([p.text for p in Document(path).paragraphs],["Approved statement"])
            original=files["clean"].read_bytes();pin=hashlib.sha256(original).hexdigest()
            for name,path in files.items():
                raw=path.read_bytes();report=compare(original,raw,pin)
                self.assertEqual(report["matched"],name=="clean")
                self.assertEqual(report["delivered_revision_markers"],int(name!="clean"))
                self.assertFalse(report["sanitization_verified"])
                cli=subprocess.run([sys.executable,"-S","-B","-m","examples.docx_revision_receipt",str(files["clean"]),str(path),
                                    "--require-approved-sha256",pin],capture_output=True,text=True,timeout=15)
                self.assertEqual(cli.returncode,int(name!="clean"),cli.stderr)
                self.assertNotIn("DRAFT",cli.stdout)
                self.assertEqual(path.read_bytes(),raw)
            a=files["history-a"].read_bytes();b=files["history-b"].read_bytes()
            self.assertFalse(compare(a,b,hashlib.sha256(a).hexdigest())["matched"])
            self.assertTrue(compare(a,a,hashlib.sha256(a).hexdigest())["matched"])
