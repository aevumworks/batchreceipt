import hashlib,importlib.util,io,json
from pathlib import Path
import subprocess,sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
import xml.etree.ElementTree as ET
from examples.pptx_slide_sequence_receipt import compare,R

@unittest.skipUnless(importlib.util.find_spec("pptx"),"optional native python-pptx")
class LinkReceiptTests(unittest.TestCase):
    def test_native_slide_and_external_links_change_with_same_slide_xml(self):
        from pptx import Presentation
        from pptx.util import Inches
        with TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/"approved.pptx";jump=root/"wrong-jump.pptx";url=root/"wrong-url.pptx"
            p=Presentation()
            for title in ("Home","Topic A","Topic B"):
                s=p.slides.add_slide(p.slide_layouts[5]);s.shapes.title.text=title
            sh=p.slides[0].shapes.add_textbox(Inches(1),Inches(1),Inches(2),Inches(1));sh.text="Jump"
            sh.click_action.target_slide=p.slides[1]
            sh2=p.slides[0].shapes.add_textbox(Inches(1),Inches(3),Inches(2),Inches(1));run=sh2.text_frame.paragraphs[0].add_run();run.text="External";run.hyperlink.address="https://example.invalid/approved"
            p.save(a)
            q=Presentation(a);q.slides[0].shapes[1].click_action.target_slide=q.slides[2];q.save(jump)
            self.assertEqual(Presentation(jump).slides[0].shapes[1].click_action.target_slide.slide_id,p.slides[2].slide_id)
            q=Presentation(a);q.slides[0].shapes[2].text_frame.paragraphs[0].runs[0].hyperlink.address="https://example.invalid/changed";q.save(url)
            self.assertEqual(Presentation(url).slides[0].shapes[2].text_frame.paragraphs[0].runs[0].hyperlink.address,"https://example.invalid/changed")
            raw=a.read_bytes();pin=hashlib.sha256(raw).hexdigest()
            for f in (jump,url):
                with ZipFile(a) as x,ZipFile(f) as y:
                    for n in ("ppt/slides/slide1.xml","ppt/slides/slide2.xml","ppt/slides/slide3.xml"):self.assertEqual(x.read(n),y.read(n))
                self.assertTrue(compare(raw,f.read_bytes(),pin,notes=True)["matched"])
                r=compare(raw,f.read_bytes(),pin,notes=True,links=True)
                self.assertEqual(r["changed_slides"],[{"approved_slide_ordinal":0,"fields":["hyperlink_binding_sha256"]}]);self.assertFalse(r["matched"])
                job=subprocess.run([sys.executable,"-S","-B",str(Path(__file__).with_name("pptx_slide_sequence_receipt.py")),str(a),str(f),"--require-approved-sha256",pin,"--require-links"],capture_output=True,timeout=10)
                self.assertEqual(job.returncode,1,job.stderr);self.assertNotIn(b"example.invalid",job.stdout)
            self.assertTrue(compare(raw,raw,pin,notes=True,links=True)["matched"])

    def test_missing_slide_target_refused(self):
        from pptx import Presentation
        from pptx.util import Inches
        p=Presentation();a=p.slides.add_slide(p.slide_layouts[5]);b=p.slides.add_slide(p.slide_layouts[5])
        s=a.shapes.add_textbox(Inches(1),Inches(1),Inches(1),Inches(1));s.click_action.target_slide=b
        buf=io.BytesIO();p.save(buf);raw=buf.getvalue();pin=hashlib.sha256(raw).hexdigest()
        changed=io.BytesIO()
        with ZipFile(io.BytesIO(raw)) as z,ZipFile(changed,"w") as out:
            for info in z.infolist():
                data=z.read(info)
                if info.filename=="ppt/slides/_rels/slide1.xml.rels":
                    tree=ET.fromstring(data);next(e for e in tree if e.get("Type")==R+"/slide").set("Target","missing.xml");data=ET.tostring(tree)
                out.writestr(info.filename,data)
        self.assertTrue(compare(raw,changed.getvalue(),pin)["matched"])
        with self.assertRaises(ValueError):compare(raw,changed.getvalue(),pin,links=True)
