"""Install-free synthetic PPTX declaration trial; not office-renderable fixtures."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from zipfile import ZipFile
from examples.pptx_slide_sequence_receipt import P,R,REL,A,tag

ROOT=Path(__file__).resolve().parents[1]
def fixture(order=(1,2,3),hidden=False,note="cue",jump="slide2.xml",external="https://example.invalid/a",reciprocal=1,omit_note=False):
    f=io.BytesIO()
    with ZipFile(f,"w") as z:
        ppt=ET.Element(tag(P,"presentation"));ids=ET.SubElement(ppt,tag(P,"sldIdLst"));rels=ET.Element(tag(REL,"Relationships"))
        for i in order:ET.SubElement(ids,tag(P,"sldId"),{"id":str(255+i),tag(R,"id"):f"rId{i}"})
        for i in range(1,4):
            ET.SubElement(rels,tag(REL,"Relationship"),Id=f"rId{i}",Type=R+"/slide",Target=f"slides/slide{i}.xml")
            page=ET.Element(tag(P,"sld"))
            if hidden and i==2:page.set("show","0")
            sr=ET.Element(tag(REL,"Relationships"))
            if i==1:
                ET.SubElement(page,tag(A,"hlinkClick"),{tag(R,"id"):"jump","action":"ppaction://hlinksldjump"})
                ET.SubElement(page,tag(A,"hlinkClick"),{tag(R,"id"):"url"})
                ET.SubElement(sr,tag(REL,"Relationship"),Id="jump",Type=R+"/slide",Target=jump)
                ET.SubElement(sr,tag(REL,"Relationship"),Id="url",Type=R+"/hyperlink",Target=external,TargetMode="External")
                if not omit_note:ET.SubElement(sr,tag(REL,"Relationship"),Id="note",Type=R+"/notesSlide",Target="../notesSlides/notesSlide1.xml")
            z.writestr(f"ppt/slides/slide{i}.xml",ET.tostring(page))
            z.writestr(f"ppt/slides/_rels/slide{i}.xml.rels",ET.tostring(sr))
        if not omit_note:
            n=ET.Element(tag(P,"notes"));ET.SubElement(n,tag(A,"t")).text=note
            nr=ET.Element(tag(REL,"Relationships"));ET.SubElement(nr,tag(REL,"Relationship"),Id="slide",Type=R+"/slide",Target=f"../slides/slide{reciprocal}.xml")
            z.writestr("ppt/notesSlides/notesSlide1.xml",ET.tostring(n))
            z.writestr("ppt/notesSlides/_rels/notesSlide1.xml.rels",ET.tostring(nr))
        z.writestr("ppt/presentation.xml",ET.tostring(ppt))
        z.writestr("ppt/_rels/presentation.xml.rels",ET.tostring(rels))
    return f.getvalue()

def trial():
    approved=fixture();pin=hashlib.sha256(approved).hexdigest()
    out={}
    with TemporaryDirectory() as tmp:
        root=Path(tmp);a=root/"approved.pptx";b=root/"received.pptx";a.write_bytes(approved)
        def check(name,raw,flags,code,p=pin):
            b.write_bytes(raw);before=b.read_bytes()
            q=subprocess.run([sys.executable,"-S","-B",str(ROOT/"examples/pptx_slide_sequence_receipt.py"),str(a),str(b),"--require-approved-sha256",p,*flags],capture_output=True,timeout=15)
            assert q.returncode==code,(name,q.returncode,q.stderr)
            assert a.read_bytes()==approved and b.read_bytes()==before
            r=json.loads(q.stdout) if q.stdout else None
            out[name]={"exit":code,"matched":r["matched"] if r else None,"changed":len(r["changed_slides"]) if r else None}
            return r
        both=["--require-notes","--require-links"]
        check("exact",approved,both,0)
        r=check("reordered",fixture(order=(2,3,1)),both,1);assert not r["same_order"] and not r["changed_slides"]
        r=check("hidden",fixture(hidden=True),both,1);assert r["changed_slides"][0]["fields"]==["visible","slide_xml_sha256"]
        for name,raw in (("note",fixture(note="different cue")),("missing_note",fixture(omit_note=True))):
            check(name+"_slide_only",raw,[],0)
            r=check(name+"_required",raw,both,1);assert r["changed_slides"][0]["fields"]==["notes_xml_sha256"]
        for name,raw in (("internal",fixture(jump="slide3.xml")),("external",fixture(external="https://example.invalid/b"))):
            check(name+"_without_link_review",raw,["--require-notes"],0)
            r=check(name+"_required",raw,both,1);assert r["changed_slides"][0]["fields"]==["hyperlink_binding_sha256"]
        check("equivalent_internal_target_spelling",fixture(jump="/ppt/slides/slide2.xml"),both,0)
        check("bad_note_reciprocal",fixture(reciprocal=2),both,2)
        check("missing_jump",fixture(jump="missing.xml"),both,2)
        check("duplicate_slide",fixture(order=(1,1,2)),both,2)
        check("wrong_approval_pin",approved,both,2,"0"*64)
    return {"checks":len(out),"originals_unchanged":True,"synthetic_declaration_fixtures_only":True,"cases":out}

if __name__=="__main__":print(json.dumps(trial(),sort_keys=True,indent=2))
