from copy import deepcopy
import hashlib
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from examples.docx_hyperlink_receipt import compare


@unittest.skipUnless(find_spec("docx"),"native python-docx optional")
class DocxLinkTests(unittest.TestCase):
    def test_native_paragraph_copy_changes_link_binding(self):
        from docx import Document
        from docx.opc.constants import RELATIONSHIP_TYPE as RT
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        def link(p,target):
            e=OxmlElement("w:hyperlink")
            e.set(qn("r:id"),p.part.relate_to(target,RT.HYPERLINK,is_external=True))
            r=OxmlElement("w:r");t=OxmlElement("w:t");t.text="Read policy";r.append(t);e.append(r);p._p.append(e)
            return e
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            source=Document();link(source.add_paragraph(),"https://example.invalid/approved")
            source.save(root/"source.docx")
            other=Document();old=other.add_paragraph();link(old,"https://example.invalid/unrelated")
            # Copying XML from another package without rewriting its local
            # relationship binding is not a complete paragraph transfer.
            old._p.getparent().remove(old._p)
            other._element.body.insert(0,deepcopy(source.paragraphs[0]._p))
            other.save(root/"copied.docx")
            fixed=Document();link(fixed.add_paragraph(),"https://example.invalid/approved");fixed.save(root/"fixed.docx")
            absent=Document();absent.add_paragraph("Read policy");absent.save(root/"absent.docx")
            paths=[root/f"{name}.docx" for name in ("source","copied","fixed","absent")]
            for path in paths:
                self.assertEqual(Document(path).paragraphs[0].text,"Read policy")
            self.assertEqual(Document(paths[1]).paragraphs[0].hyperlinks[0].url,"https://example.invalid/unrelated")
            with ZipFile(paths[0]) as a, ZipFile(paths[1]) as b:
                self.assertEqual(a.read("word/document.xml"),b.read("word/document.xml"))
            pin=hashlib.sha256(paths[0].read_bytes()).hexdigest()
            for path,status,changes,missing in ((paths[0],0,0,0),(paths[1],1,1,0),(paths[2],0,0,0),(paths[3],1,0,1)):
                report=compare(paths[0].read_bytes(),path.read_bytes(),pin)
                self.assertEqual(report["changed_bindings"],changes)
                self.assertEqual(report["missing_locations"],missing)
                p=subprocess.run([sys.executable,"-S","-O","-m","examples.docx_hyperlink_receipt",
                     str(paths[0]),str(path),"--require-approved-sha256",pin],capture_output=True,text=True)
                self.assertEqual(p.returncode,status,p.stderr)
                self.assertEqual(json.loads(p.stdout),report)
                self.assertNotIn("example.invalid",p.stdout)
            with self.assertRaises(ValueError):
                compare(paths[0].read_bytes(),paths[1].read_bytes(),"0"*64)


class DocxLinkStructureTests(unittest.TestCase):
    def test_anchor_and_unresolved_id(self):
        import io
        from examples.docx_hyperlink_receipt import W,R
        def package(attr):
            f=io.BytesIO()
            with ZipFile(f,"w") as z:
                z.writestr("word/document.xml",f'<w:document xmlns:w="{W}" xmlns:r="{R}"><w:body><w:p><w:hyperlink {attr}><w:r><w:t>Label</w:t></w:r></w:hyperlink></w:p></w:body></w:document>')
            return f.getvalue()
        a=package('w:anchor="first"');b=package('w:anchor="second"')
        pin=hashlib.sha256(a).hexdigest()
        self.assertTrue(compare(a,a,pin)["matched"])
        self.assertEqual(compare(a,b,pin)["changed_bindings"],1)
        with self.assertRaises(ValueError):
            compare(a,package('r:id="rId99"'),pin)
