"""Read-only acceptance of one direct, unrotated straight-line PPTX freeform."""
import argparse
from fractions import Fraction
import hashlib
from io import BytesIO
import json
import re
from pathlib import Path
from zipfile import ZipFile,BadZipFile
from xml.etree.ElementTree import ParseError
from examples.pptx_slide_sequence_receipt import P,A,tag,part,read

def one(node,ns,name):
    items=node.findall(tag(ns,name))
    if len(items)!=1:raise ValueError("exactly one "+name+" required")
    return items[0]

def integer(text):
    if not isinstance(text,str) or not re.fullmatch(r"-?[0-9]{1,16}",text):
        raise ValueError("explicit integer EMU/grid coordinate required")
    return int(text)

def project(raw,slide_part,shape_id):
    if type(raw) is not bytes or len(raw)>32*1024*1024:
        raise ValueError("bounded PPTX required")
    if not isinstance(slide_part,str) or not re.fullmatch(r"ppt/slides/slide[1-9][0-9]{0,5}\.xml",slide_part):
        raise ValueError("explicit numbered slide part required")
    if type(shape_id) is not int or not 1<=shape_id<=2**31-1:
        raise ValueError("explicit shape ID required")
    with ZipFile(BytesIO(raw)) as z:
        names=z.namelist()
        if len(names)>10000 or len(names)!=len(set(names)):
            raise ValueError("ambiguous package inventory")
        root,_=part(z,slide_part)
    if root.tag!=tag(P,"sld"):raise ValueError("slide required")
    tree=one(one(root,P,"cSld"),P,"spTree")
    candidates=[]
    for shape in tree.findall(tag(P,"sp")):
        ident=one(one(shape,P,"nvSpPr"),P,"cNvPr")
        if integer(ident.get("id"))==shape_id:candidates.append(shape)
    if len(candidates)!=1:raise ValueError("exactly one direct shape required")
    props=one(candidates[0],P,"spPr");xfrm=one(props,A,"xfrm")
    if xfrm.get("rot","0")!="0" or any(xfrm.get(k,"0") not in ("0","false") for k in ("flipH","flipV")):
        raise ValueError("rotation and flips unsupported")
    off=one(xfrm,A,"off");ext=one(xfrm,A,"ext")
    ox,oy=integer(off.get("x")),integer(off.get("y"))
    cx,cy=integer(ext.get("cx")),integer(ext.get("cy"))
    geom=one(props,A,"custGeom");path=one(one(geom,A,"pathLst"),A,"path")
    w,h=integer(path.get("w")),integer(path.get("h"))
    if min(cx,cy,w,h)<=0:raise ValueError("nondegenerate geometry required")
    if not 2<=len(path)<=4097:raise ValueError("bounded straight path required")
    points=[];closed=False
    for i,cmd in enumerate(path):
        if cmd.tag==tag(A,"close") and i==len(path)-1 and len(cmd)==0:
            closed=True;continue
        if cmd.tag!=tag(A,"moveTo" if i==0 else "lnTo"):
            raise ValueError("single straight contour required")
        pt=one(cmd,A,"pt")
        if len(cmd)!=1:raise ValueError("one point per command required")
        x,y=integer(pt.get("x")),integer(pt.get("y"))
        points.append([str(Fraction(ox)+Fraction(x*cx,w)),str(Fraction(oy)+Fraction(y*cy,h))])
    if len(points)<2:raise ValueError("two or more vertices required")
    return {"vertices":points,"closed":closed}

def review(raw,plan):
    if type(plan) is not dict or set(plan)!={"slide_part","shape_id","vertices","closed"} or type(plan["closed"]) is not bool:
        raise ValueError("explicit geometry plan required")
    vertices=plan["vertices"]
    if type(vertices) is not list or not 2<=len(vertices)<=4096:
        raise ValueError("bounded vertex roster required")
    if any(type(p) is not list or len(p)!=2 or any(type(n) is not int or abs(n)>=10**16 for n in p) for p in vertices):
        raise ValueError("approved integer slide EMU pairs required")
    actual=project(raw,plan["slide_part"],plan["shape_id"])
    expected={"vertices":[list(map(str,p)) for p in vertices],"closed":plan["closed"]}
    return {"matched":actual==expected,"expected":expected,"observed":actual}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("pptx");p.add_argument("plan");p.add_argument("--plan-sha256",required=True);a=p.parse_args()
    try:
        raw=read(Path(a.plan))
        if len(raw)>1024*1024 or hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError("approved plan pin")
        result=review(read(Path(a.pptx)),json.loads(raw.decode("utf8")))
    except (OSError,ValueError,TypeError,KeyError,ParseError,BadZipFile):p.exit(2,"freeform evidence unavailable\n")
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])
if __name__=="__main__":raise SystemExit(main())
