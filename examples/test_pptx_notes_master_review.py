import importlib.util
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import xml.etree.ElementTree as ET

from examples.pptx_notes_master_review import inspect
from examples.pptx_slide_sequence_receipt import compare,sha,R

def rewrite(raw,path,fn):
    b=io.BytesIO()
    with ZipFile(io.BytesIO(raw)) as a,ZipFile(b,"w") as z:
        for i in a.infolist():z.writestr(i,fn(a.read(i)) if i.filename==path else a.read(i))
    return b.getvalue()

@unittest.skipUnless(importlib.util.find_spec("pptx"),"optional native python-pptx")
class NotesMasterTests(unittest.TestCase):
    def test_native_missing_registration_is_independent_of_slide_and_note_bytes(self):
        from pptx import Presentation
        p=Presentation()
        for _ in range(3):p.slides.add_slide(p.slide_layouts[6])
        b=io.BytesIO();p.save(b);absent=b.getvalue()
        for i,s in enumerate(p.slides):s.notes_slide.notes_text_frame.text=f"Fictional note {i+1}"
        b=io.BytesIO();p.save(b);missing=b.getvalue()
        with ZipFile(io.BytesIO(missing)) as z:
            rels=ET.fromstring(z.read("ppt/_rels/presentation.xml.rels"))
            rid=next(r.get("Id") for r in rels if r.get("Type")==R+"/notesMaster")
        path="ppt/presentation.xml"
        addition=f'<p:notesMasterIdLst><p:notesMasterId r:id="{rid}"/></p:notesMasterIdLst>'.encode()
        registered=rewrite(missing,path,lambda x:x.replace(b"</p:sldMasterIdLst>",b"</p:sldMasterIdLst>"+addition))
        with ZipFile(io.BytesIO(missing)) as a,ZipFile(io.BytesIO(registered)) as b:
            self.assertEqual([n for n in a.namelist() if a.read(n)!=b.read(n)],[path])
        self.assertTrue(compare(registered,missing,sha(registered),notes=True,links=True)["matched"])
        for raw in (missing,registered):
            self.assertEqual([s.notes_slide.notes_text_frame.text for s in Presentation(io.BytesIO(raw)).slides],
                             [f"Fictional note {i+1}" for i in range(3)])
        wrong=rewrite(registered,path,lambda x:x.replace(addition,addition.replace(rid.encode(),b"rId999")))
        external=rewrite(registered,"ppt/_rels/presentation.xml.rels",lambda x:x.replace(b'Target="notesMasters/notesMaster1.xml"',b'Target="https://example.invalid/master.xml" TargetMode="External"'))
        bad_note=rewrite(registered,"ppt/notesSlides/_rels/notesSlide1.xml.rels",lambda x:x.replace(b"../notesMasters/notesMaster1.xml",b"../notesMasters/notesMaster2.xml"))
        with TemporaryDirectory() as tmp:
            for i,(raw,expected,status) in enumerate([(absent,0,"absent"),(registered,0,"registered"),(missing,1,"missing_registration"),(wrong,2,None),(external,2,None),(bad_note,2,None)]):
                f=Path(tmp)/f"{i}.pptx";f.write_bytes(raw)
                proc=subprocess.run([sys.executable,"-S","-B","-m","examples.pptx_notes_master_review",str(f)],capture_output=True,timeout=10)
                self.assertEqual(proc.returncode,expected,proc.stderr)
                if status:self.assertEqual(json.loads(proc.stdout)["status"],status)
                else:self.assertEqual(proc.stdout,b"")
                self.assertEqual(f.read_bytes(),raw)
