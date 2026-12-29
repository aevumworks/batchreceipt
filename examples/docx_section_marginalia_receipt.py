"""Compare literal DOCX section header/footer declarations and inheritance."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile, BadZipFile

from examples.pptx_slide_sequence_receipt import read,part,MAX_BYTES,MAX_EXPANDED
from examples.docx_hyperlink_receipt import W,R,P

def tag(ns,name):
    return "{"+ns+"}"+name

def flag(parent,name):
    items=parent.findall(tag(W,name))
    if len(items)>1:raise ValueError("ambiguous flag")
    if not items:return False
    v=items[0].get(tag(W,"val"),"true")
    if v not in ("0","1","true","false","on","off"):raise ValueError("unsupported flag")
    return v in ("1","true","on")

def literal_digest(root,kind):
    if root.tag!=tag(W,{"header":"hdr","footer":"ftr"}[kind]):
        raise ValueError("unexpected header/footer part")
    paragraphs=[]
    for paragraph in root:
        if paragraph.tag!=tag(W,"p"):raise ValueError("plain paragraphs required")
        text=[]
        for run in paragraph:
            if run.tag==tag(W,"pPr"):
                continue
            if run.tag!=tag(W,"r"):raise ValueError("unsupported paragraph content")
            for child in run:
                if child.tag==tag(W,"rPr"):
                    continue
                if child.tag!=tag(W,"t") or list(child):raise ValueError("literal text run required")
                text.append(child.text or "")
        paragraphs.append("".join(text))
    if len(paragraphs)>1024:raise ValueError("paragraph budget")
    # Paragraph boundaries are significant; adjacent literal text runs are not.
    return hashlib.sha256(json.dumps(paragraphs,ensure_ascii=True,separators=(",",":")).encode()).hexdigest()

def inventory(raw):
    if not 0<len(raw)<=MAX_BYTES:raise ValueError("package bytes")
    with ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(names)>10000 or len(set(n.casefold() for n in names))!=len(names) or sum(i.file_size for i in infos)>MAX_EXPANDED:
            raise ValueError("package inventory")
        doc,_=part(z,"word/document.xml")
        body=doc.findall(tag(W,"body"))
        if doc.tag!=tag(W,"document") or len(body)!=1:raise ValueError("ordinary main document required")
        body=body[0]
        final=body.findall(tag(W,"sectPr"))
        if len(final)!=1 or list(body)[-1] is not final[0]:raise ValueError("final section unavailable")
        sections=body.findall(f"{tag(W,'p')}/{tag(W,'pPr')}/{tag(W,'sectPr')}")+final
        if len(sections)>256 or len(sections)!=sum(1 for _ in doc.iter(tag(W,"sectPr"))):
            raise ValueError("unsupported nested section declarations")
        if any(sec.find(tag(W,"sectPrChange")) is not None for sec in sections):
            raise ValueError("tracked section changes unsupported")
        relroot,_=part(z,"word/_rels/document.xml.rels")
        if relroot.tag!=tag(P,"Relationships"):raise ValueError("relationships unavailable")
        rels={}
        for rel in relroot:
            rid=rel.get("Id")
            if rel.tag!=tag(P,"Relationship") or not rid or rid in rels:raise ValueError("ambiguous relationship")
            rels[rid]=rel
        def partname(rel,kind):
            if rel is None or rel.get("Type")!=R+"/"+kind or rel.get("TargetMode","Internal")!="Internal":
                raise ValueError("unsupported related part")
            target=rel.get("Target","")
            if target.startswith("/word/"):name=target[1:]
            elif "/" not in target:name="word/"+target
            else:raise ValueError("unsupported part target")
            pattern=r"word/"+kind+r"[0-9]+\.xml" if kind in ("header","footer") else r"word/settings\.xml"
            if not re.fullmatch(pattern,name):raise ValueError("unsupported part name")
            return name
        settings=[r for r in rels.values() if r.get("Type")==R+"/settings"]
        if len(settings)!=1:raise ValueError("one settings declaration required")
        setting,_=part(z,partname(settings[0],"settings"))
        if setting.tag!=tag(W,"settings"):raise ValueError("settings unavailable")
        even=flag(setting,"evenAndOddHeaders")
        keys=[(kind,role) for kind in ("header","footer") for role in ("default","first","even")]
        current={k:(None,None) for k in keys};rows=[];digest_cache={}
        for i,sec in enumerate(sections):
            seen=set()
            for kind in ("header","footer"):
                for ref in sec.findall(tag(W,kind+"Reference")):
                    role=ref.get(tag(W,"type"));key=(kind,role)
                    if key not in current or key in seen:raise ValueError("ambiguous section role")
                    seen.add(key);rid=ref.get(tag(R,"id"))
                    name=partname(rels.get(rid),kind)
                    if (kind,name) not in digest_cache:
                        node,_=part(z,name);digest_cache[kind,name]=literal_digest(node,kind)
                    current[key]=(i,digest_cache[kind,name])
            rows.append({"different_first_page":flag(sec,"titlePg"),
                         "roles":{kind+"_"+role:{"source_section":current[kind,role][0],
                                                  "literal_digest":current[kind,role][1]}
                                  for kind,role in keys}})
    return {"even_and_odd":even,"sections":rows}

def compare(approved,delivered,pin):
    if not re.fullmatch("[0-9a-f]{64}",pin) or hashlib.sha256(approved).hexdigest()!=pin:raise ValueError("approved digest mismatch")
    a,b=inventory(approved),inventory(delivered);changed=[]
    for i,(x,y) in enumerate(zip(a["sections"],b["sections"])):
        fields=[]
        if x["different_first_page"]!=y["different_first_page"]:fields.append("different_first_page")
        for key in x["roles"]:
            for field in ("source_section","literal_digest"):
                if x["roles"][key][field]!=y["roles"][key][field]:fields.append(key+"."+field)
        if fields:changed.append({"section_ordinal":i,"fields":fields})
    return {"scope":"section_header_footer_literal_content_and_inheritance_declarations",
            "matches":a==b,"approved_sections":len(a["sections"]),"delivered_sections":len(b["sections"]),
            "even_odd_changed":a["even_and_odd"]!=b["even_and_odd"],"changed":changed,
            "approved_sha256":pin,"delivered_sha256":hashlib.sha256(delivered).hexdigest()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=compare(read(a.approved),read(a.delivered),a.require_approved_sha256)
    except (OSError,ValueError,KeyError,TypeError,ET.ParseError,BadZipFile,RuntimeError,RecursionError):
        p.exit(2,"DOCX section header/footer evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])

if __name__=="__main__":raise SystemExit(main())
