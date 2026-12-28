import hashlib
import importlib.util
import itertools
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
import xml.etree.ElementTree as ET
import subprocess,sys,json
from examples.pptx_slide_sequence_receipt import compare,parse,read,tag,P,R,REL

class SlideSequenceTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('pptx'), 'optional native python-pptx')
    def test_native_same_slide_parts_different_navigation(self):
        from pptx import Presentation
        with TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/"approved.pptx";b=root/"reordered.pptx";h=root/"hidden.pptx"
            prs=Presentation()
            for title in ("First","Second","Third"):
                page=prs.slides.add_slide(prs.slide_layouts[5]);page.shapes.title.text=title
            prs.save(a)
            q=Presentation(a);ids=q.slides._sldIdLst
            first=ids[0];ids.remove(first);ids.append(first);q.save(b)
            self.assertEqual([s.shapes.title.text for s in Presentation(b).slides],["Second","Third","First"])
            with ZipFile(a) as x,ZipFile(b) as y:
                names=[n for n in x.namelist() if n.startswith("ppt/slides/") and n.endswith(".xml") and "/_rels/" not in n]
                self.assertEqual(len(names),3);self.assertTrue(all(x.read(n)==y.read(n) for n in names))
            source=read(a);pin=hashlib.sha256(source).hexdigest();r=compare(source,read(b),pin)
            self.assertFalse(r["matched"]);self.assertFalse(r["same_order"]);self.assertEqual(r["changed_slides"],[])
            q=Presentation(a);q.slides[1]._element.set("show","0");q.save(h)
            self.assertEqual(Presentation(h).slides[1]._element.get("show"),"0")
            r=compare(source,read(h),pin)
            self.assertTrue(r["same_order"]);self.assertEqual(r["changed_slides"],[{"approved_slide_ordinal":1,"fields":["visible","slide_xml_sha256"]}])
            self.assertTrue(compare(source,source,pin)["matched"])
            for file,status in [(a,0),(b,1),(h,1)]:
                job=subprocess.run([sys.executable,"-S","-B",str(Path(__file__).with_name("pptx_slide_sequence_receipt.py")),str(a),str(file),"--require-approved-sha256",pin],capture_output=True,timeout=10)
                self.assertEqual(job.returncode,status,job.stderr);self.assertIn("matched",json.loads(job.stdout))
    def fixture(self,order):
        from io import BytesIO
        buf=BytesIO()
        with ZipFile(buf,"w") as z:
            presentation=ET.Element(tag(P,"presentation"));ids=ET.SubElement(presentation,tag(P,"sldIdLst"))
            rels=ET.Element(tag(REL,"Relationships"))
            for i in range(3):
                ET.SubElement(rels,tag(REL,"Relationship"),Id=f"rId{i}",Type=R+"/slide",Target=f"slides/slide{i}.xml")
                z.writestr(f"ppt/slides/slide{i}.xml",ET.tostring(ET.Element(tag(P,"sld"))))
            for i in order:ET.SubElement(ids,tag(P,"sldId"),{"id":str(256+i),tag(R,"id"):f"rId{i}"})
            z.writestr("ppt/presentation.xml",ET.tostring(presentation))
            z.writestr("ppt/_rels/presentation.xml.rels",ET.tostring(rels))
        return buf.getvalue()

    def test_refuse_duplicate_ids_and_wrong_pin(self):
        raw=self.fixture([0,1,2]);pin=hashlib.sha256(raw).hexdigest()
        with self.assertRaises(ValueError):compare(raw,raw,"0"*64)
        with self.assertRaises(ValueError):compare(raw,self.fixture([0,0,1]),pin)

    def test_all_six_order_permutations(self):
        raw=self.fixture([0,1,2]);pin=hashlib.sha256(raw).hexdigest()
        for order in itertools.permutations(range(3)):
            result=compare(raw,self.fixture(order),pin)
            self.assertEqual(result["matched"],order==(0,1,2))
            self.assertEqual(result["changed_slides"],[])
