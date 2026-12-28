"""Inspect explicit notes-master registration in a bounded PPTX package."""
import argparse
import io
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile,BadZipFile
from examples.pptx_slide_sequence_receipt import P,R,tag,sha,read,part,parse,relation

def master_target(r,base):
    if r.get("Type")!=R+"/notesMaster" or r.get("TargetMode","Internal")!="Internal":
        raise ValueError("not an internal notes master")
    target=r.get("Target","")
    if target.startswith("/ppt/"):name=target[1:]
    elif base=="../" and target.startswith("../"):name="ppt/"+target[3:]
    elif base=="notesMasters/" and target.startswith(base):name="ppt/"+target
    else:raise ValueError("unsupported master target")
    if not re.fullmatch(r"ppt/notesMasters/[A-Za-z0-9_-]+\.xml",name):
        raise ValueError("unsupported master path")
    return name

def inspect(raw):
    rows=parse(raw,notes=True)
    with ZipFile(io.BytesIO(raw)) as z:
        ppt,_=part(z,"ppt/presentation.xml")
        rels,_=part(z,"ppt/_rels/presentation.xml.rels")
        by_id={r.get("Id"):r for r in rels}
        masters=[r for r in rels if r.get("Type")==R+"/notesMaster"]
        lists=ppt.findall(tag(P,"notesMasterIdLst"))
        notes_count=sum(r["notes_xml_sha256"] is not None for r in rows)
        result={"package_sha256":sha(raw),"slides_with_notes":notes_count,
                "master_sha256":None,"status":"absent"}
        if not lists:
            if masters or notes_count:result["status"]="missing_registration"
            return result
        if len(lists)!=1 or len(lists[0])!=1 or len(masters)!=1:
            raise ValueError("unsupported notes master multiplicity")
        entry=lists[0][0]
        rid=entry.get(tag(R,"id"))
        if entry.tag!=tag(P,"notesMasterId") or rid not in by_id or by_id[rid] is not masters[0]:
            raise ValueError("wrong notes master registration")
        name=master_target(masters[0],"notesMasters/")
        root,digest=part(z,name)
        if root.tag!=tag(P,"notesMaster"):raise ValueError("wrong notes master root")
        for s in ppt.find(tag(P,"sldIdLst")):
            r=by_id[s.get(tag(R,"id"))]
            target=r.get("Target")
            slide=target[1:] if target.startswith("/ppt/") else "ppt/"+target
            note=relation(z,slide,"notesSlide")
            if note is None:continue
            directory,base=note.rsplit("/",1)
            nr,_=part(z,directory+"/_rels/"+base+".rels")
            matches=[r for r in nr if r.get("Type")==R+"/notesMaster"]
            if len(matches)!=1 or master_target(matches[0],"../")!=name:
                raise ValueError("notes master relationship mismatch")
        result.update(status="registered",master_sha256=digest)
        return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pptx",type=Path)
    a=p.parse_args()
    try:r=inspect(read(a.pptx))
    except (ValueError,OSError,KeyError,TypeError,BadZipFile,ET.ParseError,RecursionError,RuntimeError):
        p.exit(2,"notes master evidence unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return int(r["status"]=="missing_registration")
if __name__=="__main__":raise SystemExit(main())
