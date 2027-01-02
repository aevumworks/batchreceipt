import hashlib
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from examples.docx_selected_delivery import compare

@unittest.skipUnless(find_spec("docx"),"native python-docx optional")
class NativeSelectedDeliveryTests(unittest.TestCase):
    def test_native_isolated_differences(self):
        from docx import Document
        from docx.opc.constants import RELATIONSHIP_TYPE as RT
        from docx.oxml import OxmlElement
        from docx.oxml.ns import nsdecls,qn
        from docx.oxml.parser import parse_xml
        w=nsdecls("w")
        def make(path,case):
            d=Document()
            p=d.add_paragraph();e=OxmlElement("w:hyperlink")
            e.set(qn("r:id"),p.part.relate_to("https://example.invalid/"+("wrong" if case=="link" else "approved"),RT.HYPERLINK,is_external=True))
            e.append(parse_xml(f'<w:r {w}><w:t>Read policy</w:t></w:r>'));p._p.append(e)
            p=d.add_paragraph();p._p.append(parse_xml(f'<w:hyperlink {w} w:anchor="Target"><w:r><w:t>Read target</w:t></w:r></w:hyperlink>'))
            p=d.add_paragraph("target text")
            if case!="bookmark":
                p._p.insert(0,parse_xml(f'<w:bookmarkStart {w} w:id="1" w:name="Target"/>'))
                p._p.append(parse_xml(f'<w:bookmarkEnd {w} w:id="1"/>'))
            p=d.add_paragraph()
            if case!="control":
                node=f'<w:sdt {w}><w:sdtPr><w:id w:val="17"/><w:tag w:val="fixture"/><w:alias w:val="plain"/><w:text/></w:sdtPr><w:sdtContent><w:r><w:t>CONTROL</w:t></w:r></w:sdtContent></w:sdt>'
                p._p.append(parse_xml(node))
                if case=="duplicate":p._p.append(parse_xml(node))
            else:p.add_run("CONTROL")
            p=d.add_paragraph("Approved statement")
            p._p.append(parse_xml(f'<w:del {w} w:id="5" w:author="Fixture"><w:r><w:delText>{"DRAFT-B" if case in ("revision","duplicate") else "DRAFT-A"}</w:delText></w:r></w:del>'))
            d.save(path)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/"approved.docx";b=root/"delivered.docx"
            make(a,"approved");raw=a.read_bytes();pin=hashlib.sha256(raw).hexdigest()
            expected={"approved":[],"link":["hyperlink"],"bookmark":["bookmark"],"control":["control"],"revision":["revision"]}
            for case,changed in expected.items():
                make(b,case);candidate=b.read_bytes()
                old=Document(a)._element.xpath(".//w:t/text()")
                new=Document(b)._element.xpath(".//w:t/text()")
                self.assertEqual(old,new)
                r=compare(raw,candidate,pin)
                self.assertFalse(r["unavailable"])
                self.assertEqual([k for k,v in r["gates"].items() if v=="difference"],changed)
                self.assertEqual(r["matched"],not changed)
                q=subprocess.run([sys.executable,"-S","-B","-m","examples.docx_selected_delivery",str(a),str(b),"--require-approved-sha256",pin],capture_output=True,text=True)
                self.assertEqual(q.returncode,int(bool(changed)),q.stderr)
                self.assertEqual(json.loads(q.stdout),r)
                self.assertNotIn("DRAFT",q.stdout)
                self.assertEqual(a.read_bytes(),raw);self.assertEqual(b.read_bytes(),candidate)
            make(b,"duplicate")
            r=compare(raw,b.read_bytes(),pin)
            self.assertTrue(r["unavailable"])
            self.assertEqual(r["gates"]["control"],"unavailable")
            self.assertEqual(r["gates"]["revision"],"difference")
            q=subprocess.run([sys.executable,"-S","-B","-m","examples.docx_selected_delivery",str(a),str(b),"--require-approved-sha256",pin],capture_output=True)
            self.assertEqual(q.returncode,2)

class InvalidSelectedDeliveryTests(unittest.TestCase):
    def test_bad_pin(self):
        self.assertTrue(compare(b"bad",b"bad","0"*64)["unavailable"])

if __name__=="__main__":unittest.main()
