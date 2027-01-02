"""Set explicit video-volume declarations from a pinned plan in a new PPTX."""
import argparse
from copy import copy
import io
import json
import os
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET
from xml.parsers import expat
from zipfile import ZipFile, BadZipFile
from examples.pptx_video_receipt import capture,review,relations,target,one,P,R,tag,part,sha,read

# Only the numeric token of an existing, ordinary unqualified vol attribute
# is edited. Do not serialize slide XML: namespace prefixes may be meaningful
# to markup-compatibility attributes.
ATTR=re.compile(rb"""\s+([A-Za-z_][A-Za-z0-9_.:-]*)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
NAME=re.compile(rb"<(?:[A-Za-z_][A-Za-z0-9_.-]*:)?cMediaNode(?=[\s/>])")


def volume_span(xml,start):
    chunk=xml[start:start+8192]
    head=NAME.match(chunk)
    if not head:raise ValueError("unsupported media start tag")
    pos=head.end();found=[]
    while True:
        m=ATTR.match(chunk,pos)
        if m is None:
            if not re.match(rb"\s*/?>",chunk[pos:]):
                raise ValueError("unsupported attribute layout")
            break
        if m.group(1)==b"vol":
            idx=2 if m.group(2) is not None else 3
            if not re.fullmatch(rb"[0-9]{1,6}",m.group(idx)):
                raise ValueError("unsupported volume token")
            found.append((start+m.start(idx),start+m.end(idx)))
        pos=m.end()
    return one(found)


def patch(xml,desired):
    parser=expat.ParserCreate(namespace_separator=" ")
    path=[];active=None;spans={}
    video=P+" video";media=P+" cMediaNode";tgt=P+" tgtEl";sp=P+" spTgt"
    def begin(name,attrs):
        nonlocal active
        path.append(name)
        if path[-2:]==[video,media]:
            if active is not None:raise ValueError("nested media")
            active=(volume_span(xml,parser.CurrentByteIndex),attrs.get("vol"))
        elif path[-3:]==[media,tgt,sp] and active is not None:
            sid=attrs.get("spid")
            if not sid or sid in spans:raise ValueError("ambiguous shape target")
            span,value=active
            if value is None or xml[span[0]:span[1]].decode()!=value:
                raise ValueError("lexical volume mismatch")
            spans[sid]=span
    def end(name):
        nonlocal active
        if path[-2:]==[video,media]:
            active=None
        path.pop()
    parser.StartElementHandler=begin;parser.EndElementHandler=end
    parser.Parse(xml,True)
    if not desired.keys()<=spans.keys():raise ValueError("missing approved shape target")
    out=xml
    for sid,value in sorted(desired.items(),key=lambda pair:spans[pair[0]][0],reverse=True):
        l,r=spans[sid]
        out=out[:l]+str(value).encode("ascii")+out[r:]
    return out


def except_volume(rows):
    return [dict(slide_id=s["slide_id"],videos=[{k:v for k,v in m.items() if k!="volume"} for m in s["videos"]]) for s in rows]


def rewrite(raw,source_pin,plan,plan_pin):
    if sha(raw)!=source_pin:raise ValueError("source pin mismatch")
    review(raw,plan,plan_pin) # validates plan schema and supported source
    before=capture(raw);approved=json.loads(plan)
    if except_volume(before)!=except_volume(approved):
        raise ValueError("only approved volumes may change")
    changes={};counts=0
    with ZipFile(io.BytesIO(raw)) as z:
        if any(n.lower().startswith("_xmlsignatures/") for n in z.namelist()):
            raise ValueError("signed deck not supported")
        root,_=part(z,"ppt/presentation.xml")
        rels=relations(z,"ppt/presentation.xml")
        for s,after,node in zip(before,approved,one(root.findall(tag(P,"sldIdLst")))):
            delta={a["name"]:a["volume"] for b,a in zip(s["videos"],after["videos"]) if a["volume"]!=b["volume"]}
            if not delta:continue
            name=target(rels,node.get(tag(R,"id")),R+"/slide","ppt",r"ppt/slides/[A-Za-z0-9_-]+\.xml")
            page,_=part(z,name)
            ids={};seen=set()
            # Refuse ambiguous IDs across all shape types, not just videos.
            for props in page.iter(tag(P,"cNvPr")):
                sid=props.get("id");label=props.get("name")
                if not sid or sid in seen:raise ValueError("ambiguous shape id")
                seen.add(sid)
            tree=one(page.findall(tag(P,"cSld")+"/"+tag(P,"spTree")))
            for pic in tree.findall(tag(P,"pic")):
                props=one(pic.findall(tag(P,"nvPicPr")+"/"+tag(P,"cNvPr")))
                label=props.get("name")
                if label in delta:
                    if label in ids:raise ValueError("ambiguous shape name")
                    ids[label]=props.get("id")
            if set(ids)!=set(delta):raise ValueError("missing shape")
            changes[name]=patch(z.read(name),{ids[k]:v for k,v in delta.items()})
            counts+=len(delta)
        if not changes:
            return raw,dict(changed_slides=0,changed_videos=0)
        buf=io.BytesIO()
        with ZipFile(buf,"w") as out:
            out.comment=z.comment
            for info in z.infolist():
                out.writestr(copy(info),changes.get(info.filename,z.read(info)))
        received=buf.getvalue()
        with ZipFile(io.BytesIO(received)) as after:
            if after.namelist()!=z.namelist() or any(after.read(n)!=changes.get(n,z.read(n)) for n in z.namelist()):
                raise ValueError("package member readback changed")
    if not review(received,plan,plan_pin)["matched"]:
        raise ValueError("final volume/asset receipt did not match")
    return received,dict(changed_slides=len(changes),changed_videos=counts)


def output_new(path,raw):
    fd,name=tempfile.mkstemp(dir=path.parent,prefix=".pptx-volume-")
    temp=Path(name)
    try:
        with os.fdopen(fd,"wb") as f:f.write(raw)
        if temp.read_bytes()!=raw:raise ValueError("staged readback failed")
        os.link(temp,path)  # no replacement of an existing destination
    finally:temp.unlink(missing_ok=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("plan",type=Path)
    p.add_argument("--require-source-sha256",required=True);p.add_argument("--require-plan-sha256",required=True)
    p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    try:
        with a.plan.open("rb") as f:plan=f.read(1024*1024+1)
        raw=read(a.source);result,summary=rewrite(raw,a.require_source_sha256,plan,a.require_plan_sha256)
        output_new(a.out,result)
    except (OSError,KeyError,ValueError,TypeError,BadZipFile,ET.ParseError,expat.ExpatError,RecursionError,RuntimeError):
        p.exit(2,"volume delivery unavailable; no output replaced\n")
    print(json.dumps(dict(**summary,source_sha256=sha(raw),output_sha256=sha(result)),sort_keys=True))
    return 0
if __name__=="__main__":raise SystemExit(main())
