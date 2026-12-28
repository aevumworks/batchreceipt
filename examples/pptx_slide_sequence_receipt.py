"""Review ordered slide identity and slideshow visibility in small PPTX revisions."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile,BadZipFile

P="http://schemas.openxmlformats.org/presentationml/2006/main"
R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL="http://schemas.openxmlformats.org/package/2006/relationships"
MAX_BYTES=32*1024*1024
MAX_EXPANDED=128*1024*1024
MAX_SLIDES=1000
MAX_XML=8*1024*1024
def tag(ns,n):return "{"+ns+"}"+n
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(path):
    with path.open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("package byte budget")
    return raw
def part(z,n):
    info=z.getinfo(n)
    if info.file_size>MAX_XML:raise ValueError("XML byte budget")
    raw=z.read(info);s=raw.decode("utf-8-sig")
    if "<!DOCTYPE" in s.upper() or "<!ENTITY" in s.upper():raise ValueError("unsupported XML")
    return ET.fromstring(s),sha(raw)
def parse(raw):
    if len(raw)>MAX_BYTES:raise ValueError("package byte budget")
    with ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(names)>10000 or len({n.casefold() for n in names})!=len(names) or sum(i.file_size for i in infos)>MAX_EXPANDED:raise ValueError("package inventory budget/duplicates")
        ppt,_=part(z,"ppt/presentation.xml");rels,_=part(z,"ppt/_rels/presentation.xml.rels")
        if ppt.tag!=tag(P,"presentation") or rels.tag!=tag(REL,"Relationships"):raise ValueError("unsupported presentation namespace")
        rel_by_id={}
        for r in rels:
            if r.tag!=tag(REL,"Relationship") or not r.get("Id") or r.get("Id") in rel_by_id:raise ValueError("ambiguous relationship")
            rel_by_id[r.get("Id")]=r
        lists=ppt.findall(tag(P,"sldIdLst"))
        if len(lists)!=1 or not 1<=len(lists[0])<=MAX_SLIDES:raise ValueError("bounded nonempty slide sequence")
        rows=[];ids=set();targets=set()
        for s in lists[0]:
            sid=s.get("id","");rid=s.get(tag(R,"id"))
            if s.tag!=tag(P,"sldId") or not re.fullmatch("[1-9][0-9]{0,9}",sid) or not 256<=int(sid)<=2147483647 or sid in ids or rid not in rel_by_id:raise ValueError("slide identity")
            r=rel_by_id[rid]
            if r.get("Type")!=R+"/slide" or r.get("TargetMode","Internal")!="Internal":raise ValueError("unsupported slide relationship")
            target=r.get("Target","")
            if target.startswith("/ppt/"):name=target[1:]
            elif target.startswith("slides/"):name="ppt/"+target
            else:raise ValueError("unsupported slide target")
            if not re.fullmatch(r"ppt/slides/[A-Za-z0-9_-]+\.xml",name) or name in targets:raise ValueError("ambiguous slide part")
            page,digest=part(z,name)
            if page.tag!=tag(P,"sld"):raise ValueError("unsupported slide root")
            show=page.get("show","true")
            if show not in ("true","false","1","0"):raise ValueError("unsupported show declaration")
            rows.append({"id":sid,"visible":show in ("true","1"),"slide_xml_sha256":digest})
            ids.add(sid);targets.add(name)
        return rows
def compare(a,b,pin):
    if not re.fullmatch("[0-9a-f]{64}",pin) or sha(a)!=pin:raise ValueError("approved pin mismatch")
    source=parse(a);received=parse(b);x={r["id"]:r for r in source};y={r["id"]:r for r in received}
    order=[r["id"] for r in source]==[r["id"] for r in received]
    missing=[];changed=[]
    for i,r in enumerate(source):
        q=y.get(r["id"])
        if q is None:missing.append(i)
        else:
            fields=[k for k in ("visible","slide_xml_sha256") if r[k]!=q[k]]
            if fields:changed.append({"approved_slide_ordinal":i,"fields":fields})
    extra=len(y.keys()-x.keys())
    return {"matched":order and not(missing or changed or extra),"approved_sha256":sha(a),"received_sha256":sha(b),
            "approved_slides":len(source),"received_slides":len(received),"same_order":order,
            "missing_ordinals":missing,"changed_slides":changed,"unexpected_slides":extra,
            "scope":"presentation slide IDs in relationship order, explicit slideshow visibility, raw referenced slide XML; not visual/semantic equivalence or dependent assets"}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("received",type=Path);p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=compare(read(a.approved),read(a.received),a.require_approved_sha256)
    except (ValueError,OSError,KeyError,TypeError,BadZipFile,ET.ParseError,RecursionError,RuntimeError):p.exit(2,"slide sequence evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
