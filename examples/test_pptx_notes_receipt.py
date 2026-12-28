import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
import xml.etree.ElementTree as ET
from examples.pptx_slide_sequence_receipt import compare,read,REL,R,tag

@unittest.skipUnless(importlib.util.find_spec("pptx"),"optional native python-pptx")
class NotesReceiptTests(unittest.TestCase):
    def test_native_notes_change_invisible_to_slide_sequence(self):
        from pptx import Presentation
        with TemporaryDirectory() as tmp:
            root=Path(tmp);without=root/"without.pptx";a=root/"approved.pptx";b=root/"changed.pptx"
            p=Presentation()
            for title in ("Introduction","Summary"):
                p.slides.add_slide(p.slide_layouts[5]).shapes.title.text=title
            p.save(without)
            for s,text in zip(p.slides,("speaker cue A","speaker cue B")):s.notes_slide.notes_text_frame.text=text
            p.save(a)
            q=Presentation(a);q.slides[0].notes_slide.notes_text_frame.text="wrong speaker cue";q.save(b)
            self.assertEqual(Presentation(b).slides[0].notes_slide.notes_text_frame.text,"wrong speaker cue")
            raw=read(a);pin=hashlib.sha256(raw).hexdigest()
            self.assertTrue(compare(raw,read(b),pin)["matched"])
            self.assertTrue(compare(raw,read(without),pin)["matched"])
            r=compare(raw,read(b),pin,notes=True);self.assertEqual(r["changed_slides"],[{"approved_slide_ordinal":0,"fields":["notes_xml_sha256"]}]);self.assertFalse(r["matched"])
            r=compare(raw,read(without),pin,notes=True);self.assertEqual(len(r["changed_slides"]),2);self.assertFalse(r["matched"])
            self.assertTrue(compare(raw,raw,pin,notes=True)["matched"])
            for paths,code in (([a,a],0),([a,b],1),([a,without],1)):
                proc=subprocess.run([sys.executable,"-S","-B",str(Path(__file__).with_name("pptx_slide_sequence_receipt.py")),*map(str,paths),"--require-approved-sha256",pin,"--require-notes"],capture_output=True,timeout=10)
                self.assertEqual(proc.returncode,code,proc.stderr);self.assertIn("matched",json.loads(proc.stdout))

    def test_wrong_notes_binding_with_same_notes_and_slide_bytes_refused(self):
        from pptx import Presentation
        p=Presentation()
        for text in ("notes one","notes two"):
            p.slides.add_slide(p.slide_layouts[5]).notes_slide.notes_text_frame.text=text
        buf=io.BytesIO();p.save(buf);raw=buf.getvalue();pin=hashlib.sha256(raw).hexdigest()
        dst=io.BytesIO()
        with ZipFile(io.BytesIO(raw)) as z,ZipFile(dst,"w") as out:
            for info in z.infolist():
                data=z.read(info)
                if info.filename in ("ppt/slides/_rels/slide1.xml.rels","ppt/slides/_rels/slide2.xml.rels"):
                    tree=ET.fromstring(data);node=next(e for e in tree if e.get("Type")==R+"/notesSlide")
                    node.set("Target","../notesSlides/notesSlide2.xml" if "slide1." in info.filename else "../notesSlides/notesSlide1.xml")
                    data=ET.tostring(tree)
                out.writestr(info.filename,data)
        wrong=dst.getvalue()
        self.assertEqual(Presentation(io.BytesIO(wrong)).slides[0].notes_slide.notes_text_frame.text,"notes two")
        self.assertTrue(compare(raw,wrong,pin)["matched"])
        with self.assertRaises(ValueError):compare(raw,wrong,pin,notes=True)
        dst2=io.BytesIO()
        with ZipFile(io.BytesIO(wrong)) as z,ZipFile(dst2,"w") as out:
            for info in z.infolist():
                data=z.read(info)
                if info.filename in ("ppt/notesSlides/_rels/notesSlide1.xml.rels","ppt/notesSlides/_rels/notesSlide2.xml.rels"):
                    tree=ET.fromstring(data);node=next(e for e in tree if e.get("Type")==R+"/slide")
                    node.set("Target","../slides/slide2.xml" if "notesSlide1." in info.filename else "../slides/slide1.xml")
                    data=ET.tostring(tree)
                out.writestr(info.filename,data)
        reciprocal=dst2.getvalue()
        with ZipFile(io.BytesIO(raw)) as x,ZipFile(io.BytesIO(reciprocal)) as y:
            for name in x.namelist():
                if name.startswith(("ppt/slides/","ppt/notesSlides/")) and name.endswith(".xml") and "/_rels/" not in name:
                    self.assertEqual(x.read(name),y.read(name))
        self.assertTrue(compare(raw,reciprocal,pin)["matched"])
        r=compare(raw,reciprocal,pin,notes=True);self.assertFalse(r["matched"]);self.assertEqual(len(r["changed_slides"]),2)
