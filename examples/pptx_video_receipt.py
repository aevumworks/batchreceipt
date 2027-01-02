"""Check named direct PPTX video/poster bindings and declared volume, not playback."""
import argparse
import io
import json
import posixpath
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile, BadZipFile
from examples.pptx_slide_sequence_receipt import P,A,R,REL,tag,part,sha,read,parse

P14="http://schemas.microsoft.com/office/powerpoint/2010/main"
MEDIA="http://schemas.microsoft.com/office/2007/relationships/media"


def one(nodes):
    if len(nodes)!=1:
        raise ValueError("expected one selected declaration")
    return nodes[0]


def relations(z,name):
    folder,base=name.rsplit("/",1)
    root,_=part(z,folder+"/_rels/"+base+".rels")
    if root.tag!=tag(REL,"Relationships"):
        raise ValueError("unsupported relationships")
    out={}
    for r in root:
        rid=r.get("Id")
        if r.tag!=tag(REL,"Relationship") or not rid or rid in out:
            raise ValueError("duplicate relationship")
        out[rid]=r
    return out


def target(rels,rid,kind,base,pattern):
    r=rels[rid]
    s=r.get("Target","")
    if r.get("Type")!=kind or r.get("TargetMode","Internal")!="Internal":
        raise ValueError("unsupported relationship type or mode")
    dest=s[1:] if s.startswith("/") else posixpath.normpath(posixpath.join(base,s))
    if not re.fullmatch(pattern,dest):
        raise ValueError("unsupported relationship target")
    return dest


def capture(raw):
    # Independently validate bounded package and presentation order with existing parser.
    slides=parse(raw)
    with ZipFile(io.BytesIO(raw)) as z:
        root,_=part(z,"ppt/presentation.xml")
        rels=relations(z,"ppt/presentation.xml")
        result=[]
        for row,node in zip(slides,one(root.findall(tag(P,"sldIdLst")))):
            name=target(rels,node.get(tag(R,"id")),R+"/slide","ppt",r"ppt/slides/[A-Za-z0-9_-]+\.xml")
            page,_=part(z,name)
            rel=relations(z,name)
            timing={}
            for video in page.iter(tag(P,"video")):
                media=one(video.findall(tag(P,"cMediaNode")))
                tgt=one(media.findall(tag(P,"tgtEl")+"/"+tag(P,"spTgt"))).get("spid")
                value=media.get("vol","")
                if not tgt or tgt in timing or not re.fullmatch(r"[0-9]{1,6}",value) or not 0<=int(value)<=100000:
                    raise ValueError("ambiguous or missing explicit volume")
                timing[tgt]=int(value)
            roster=[];seen=set();matched=set()
            tree=one(page.findall(tag(P,"cSld")+"/"+tag(P,"spTree")))
            for pic in tree.findall(tag(P,"pic")):
                v=list(pic.iter(tag(A,"videoFile")))
                if not v:continue
                props=one(pic.findall(tag(P,"nvPicPr")+"/"+tag(P,"cNvPr")))
                sid=props.get("id");label=props.get("name")
                if not label or label in seen or sid in matched or sid not in timing:
                    raise ValueError("ambiguous named video or timing")
                m=one(list(pic.iter(tag(P14,"media"))))
                mp4=r"ppt/media/[A-Za-z0-9_-]+\.mp4"
                a=target(rel,one(v).get(tag(R,"link")),R+"/video","ppt/slides",mp4)
                b=target(rel,m.get(tag(R,"embed")),MEDIA,"ppt/slides",mp4)
                if a!=b:raise ValueError("video and p14 media target disagree")
                poster=one(pic.findall(tag(P,"blipFill")+"/"+tag(A,"blip")))
                p=target(rel,poster.get(tag(R,"embed")),R+"/image","ppt/slides",r"ppt/media/[A-Za-z0-9_-]+\.(png|jpg|jpeg)")
                roster.append(dict(name=label,media_sha256=sha(z.read(a)),poster_sha256=sha(z.read(p)),volume=timing[sid]))
                seen.add(label);matched.add(sid)
            if len(roster)!=len(list(page.iter(tag(A,"videoFile")))) or matched!=set(timing):
                raise ValueError("unsupported grouped or unmatched video/timing")
            result.append(dict(slide_id=row["id"],videos=roster))
    return result


def review(raw,plan,pin):
    if sha(plan)!=pin or len(plan)>1024*1024:
        raise ValueError("approved plan pin or size mismatch")
    approved=json.loads(plan)
    if not isinstance(approved,list) or not approved:
        raise ValueError("nonempty approved slide roster required")
    for row in approved:
        if not isinstance(row,dict) or set(row)!={"slide_id","videos"} or not isinstance(row["slide_id"],str) or not isinstance(row["videos"],list):
            raise ValueError("invalid approved slide row")
        for video in row["videos"]:
            if not isinstance(video,dict) or set(video)!={"name","media_sha256","poster_sha256","volume"} or not isinstance(video["name"],str) or not video["name"] or type(video["volume"]) is not int or not 0<=video["volume"]<=100000 or any(not isinstance(video[k],str) or not re.fullmatch("[0-9a-f]{64}",video[k]) for k in ("media_sha256","poster_sha256")):
                raise ValueError("invalid approved video")
    result=capture(raw)
    # No names or source data in output. Each index is declared slide order.
    differences=[i for i in range(max(len(approved),len(result))) if i>=len(approved) or i>=len(result) or approved[i]!=result[i]]
    return dict(matched=not differences,changed_slide_ordinals=differences,approved_sha256=pin,received_sha256=sha(raw),slides=len(result),videos=sum(len(s["videos"]) for s in result))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path);p.add_argument("pptx",type=Path)
    p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:
        with a.plan.open("rb") as f:plan=f.read(1024*1024+1)
        result=review(read(a.pptx),plan,a.require_plan_sha256)
    except (OSError,KeyError,ValueError,TypeError,BadZipFile,ET.ParseError,RecursionError,RuntimeError):
        p.exit(2,"unsupported or unavailable video evidence\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])
if __name__=="__main__":raise SystemExit(main())
