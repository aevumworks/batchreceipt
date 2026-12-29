"""Compare main-document named bookmark text ranges and direct internal links."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile,BadZipFile
from examples.pptx_slide_sequence_receipt import read,part,MAX_BYTES,MAX_EXPANDED

W="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
def tag(name):return "{"+W+"}"+name
def digest(text):return hashlib.sha256(text.encode("utf-8")).hexdigest()

def walk_with_continuation(doc):
    """Iterate in XML order; flag any containing vertical continuation cell."""
    stack=[(doc,False)]
    while stack:
        node,continuation=stack.pop()
        if node.tag==tag("tc"):
            markers=node.findall(tag("tcPr")+"/"+tag("vMerge"))
            if len(markers)>1:raise ValueError("ambiguous vertical merge")
            if markers:
                value=markers[0].get(tag("val"),"continue")
                if value not in ("continue","restart"):raise ValueError("unsupported vertical merge")
                continuation=continuation or value=="continue"
        yield node,continuation
        stack.extend((child,continuation) for child in reversed(node))

def inventory(raw):
    if not 0<len(raw)<=MAX_BYTES:raise ValueError("package size")
    with ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(names)>10000 or len({n.casefold() for n in names})!=len(names) or sum(i.file_size for i in infos)>MAX_EXPANDED:
            raise ValueError("package inventory")
        doc,_=part(z,"word/document.xml")
    if doc.tag!=tag("document"):raise ValueError("standard main document required")
    active={};used=set();seen_names=set();bookmarks={};texts=[];length=0;work=0
    for node,continuation in walk_with_continuation(doc):
        if node.tag==tag("t"):
            value=node.text or "";texts.append(value);length+=len(value)
        elif node.tag==tag("bookmarkStart"):
            marker=node.get(tag("id"));name=node.get(tag("name"))
            if not marker or not name or len(name)>4096 or marker in used or name in seen_names:
                raise ValueError("ambiguous bookmark marker")
            if node.get(tag("colFirst")) is not None or node.get(tag("colLast")) is not None:
                raise ValueError("column bookmark unsupported")
            if len(used)>=10000:raise ValueError("bookmark budget")
            active[marker]=(name,len(texts),length,continuation);used.add(marker);seen_names.add(name)
        elif node.tag==tag("bookmarkEnd"):
            marker=node.get(tag("id"))
            if marker not in active:raise ValueError("unpaired bookmark end")
            name,start,begin,start_continuation=active.pop(marker);work+=length-begin+len(texts)-start
            if work>16*1024*1024:raise ValueError("range work budget")
            bookmarks[name]=(digest("".join(texts[start:])),start_continuation,continuation)
    if active:raise ValueError("unpaired bookmark start")
    links=[]
    for para in doc.iter(tag("p")):
        for node in para.findall(tag("hyperlink")):
            anchor=node.get(tag("anchor"))
            if not anchor or node.get("{"+R+"}id"):continue
            if len(anchor)>4096 or len(links)>=20000:raise ValueError("link budget")
            label="".join(t.text or "" for t in node.iter(tag("t")))
            links.append((digest(label),digest(anchor),bookmarks.get(anchor)))
    if sum(1 for node in doc.iter(tag("hyperlink")) if node.get(tag("anchor")) and not node.get("{"+R+"}id"))!=len(links):
        raise ValueError("nested internal hyperlink unsupported")
    return {digest(k):v for k,v in bookmarks.items()},links

def compare(approved,delivered,pin):
    if not re.fullmatch("[0-9a-f]{64}",pin) or hashlib.sha256(approved).hexdigest()!=pin:
        raise ValueError("approved digest mismatch")
    a,al=inventory(approved);b,bl=inventory(delivered)
    if any(x[2] is None for x in al):raise ValueError("approved unresolved internal link")
    return {"matched":a==b and al==bl,"approved_bookmarks":len(a),"delivered_bookmarks":len(b),
            "missing_bookmarks":len(a.keys()-b.keys()),"extra_bookmarks":len(b.keys()-a.keys()),
            "changed_text_ranges":sum(a[k][0]!=b[k][0] for k in a.keys()&b.keys()),
            "changed_continuation_contexts":sum(a[k][1:]!=b[k][1:] for k in a.keys()&b.keys()),
            "approved_continuation_bookmarks":sum(any(v[1:]) for v in a.values()),
            "delivered_continuation_bookmarks":sum(any(v[1:]) for v in b.values()),
            "approved_internal_links":len(al),"delivered_internal_links":len(bl),
            "unresolved_delivered_links":sum(x[2] is None for x in bl),
            "ordered_resolved_links_match":al==bl}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=compare(read(a.approved),read(a.delivered),a.require_approved_sha256)
    except (ValueError,OSError,KeyError,TypeError,ET.ParseError,BadZipFile,RuntimeError,RecursionError):
        p.exit(2,"selected bookmark evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
