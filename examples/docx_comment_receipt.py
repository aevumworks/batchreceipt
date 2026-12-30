"""Compare literal classic Word review comments and their direct paragraph anchors."""
import argparse,hashlib,io,json,re
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZipFile,BadZipFile
from examples.pptx_slide_sequence_receipt import read,part,MAX_BYTES,MAX_EXPANDED
from examples.docx_hyperlink_receipt import W

R="http://schemas.openxmlformats.org/package/2006/relationships"
REL="http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments"

def q(n):return f"{{{W}}}{n}"

def identifier(n):
    id=n.get(q("id"))
    if id is None or not re.fullmatch(r"[0-9]{1,10}",id):raise ValueError("unsupported comment ID")
    return int(id)

def run_text(node,ignored=()):
    values=[]
    for index,t in enumerate(node):
        if index==0 and t.tag==q("rPr"):continue
        if t.tag in ignored:continue
        if t.tag!=q("t") or list(t):raise ValueError("literal run required")
        values.append(t.text or "")
    return "".join(values)

def inventory(raw):
    if not 0<len(raw)<=MAX_BYTES:raise ValueError("package size")
    with ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(names)>10000 or len({n.casefold() for n in names})!=len(names) or sum(i.file_size for i in infos)>MAX_EXPANDED:
            raise ValueError("package inventory")
        if any(n.startswith("word/comments") and n!="word/comments.xml" for n in names):
            raise ValueError("extended or alternative comments unsupported")
        doc,_=part(z,"word/document.xml")
        if doc.tag!=q("document"):raise ValueError("ordinary document required")
        bodies=doc.findall(q("body"))
        if len(bodies)!=1:raise ValueError("one main body required")
        body=bodies[0];records={};starts={};ends={};refs={};texts={};seen=0
        rels,_=part(z,"word/_rels/document.xml.rels")
        if rels.tag!=f"{{{R}}}Relationships":raise ValueError("ordinary relationships required")
        links=[n for n in rels if n.tag==f"{{{R}}}Relationship" and n.get("Type")==REL]
        if len(links)>1:raise ValueError("ambiguous comments relationship")
        if links:
            if links[0].get("Target")!="comments.xml" or links[0].get("TargetMode") not in (None,"Internal"):
                raise ValueError("standard internal comments target required")
            comments,_=part(z,"word/comments.xml")
            if comments.tag!=q("comments"):raise ValueError("comments root")
            for n in comments:
                if n.tag!=q("comment"):raise ValueError("unsupported comment content")
                i=identifier(n)
                if i in records or len(records)>=10000:raise ValueError("invalid comment roster")
                paragraphs=[]
                for p in n:
                    if p.tag!=q("p"):raise ValueError("literal comment paragraph required")
                    pieces=[]
                    for index,r in enumerate(p):
                        if index==0 and r.tag==q("pPr"):continue
                        if r.tag!=q("r"):raise ValueError("literal comment run required")
                        pieces.append(run_text(r,(q("annotationRef"),)))
                    paragraphs.append("".join(pieces))
                records[i]=(n.get(q("author")),n.get(q("initials")),tuple(paragraphs))
        elif "word/comments.xml" in names:raise ValueError("unbound comments part")
        tags={q("commentRangeStart"):starts,q("commentRangeEnd"):ends,q("commentReference"):refs}
        for ordinal,p in enumerate(body.findall(q("p"))):
            if not any(t.tag in tags for t in p.iter()):continue
            offset=0;pieces=[]
            for at,n in enumerate(p):
                if at==0 and n.tag==q("pPr"):continue
                if n.tag in (q("commentRangeStart"),q("commentRangeEnd")):
                    i=identifier(n);table=tags[n.tag]
                    if i in table:raise ValueError("duplicate comment marker")
                    table[i]=(ordinal,offset);seen+=1;continue
                if n.tag!=q("r"):raise ValueError("literal anchored paragraph required")
                rr=n.findall(q("commentReference"))
                if rr:
                    if len(rr)!=1 or run_text(n,(q("commentReference"),)):
                        raise ValueError("unsupported comment reference run")
                    i=identifier(rr[0])
                    if i in refs:raise ValueError("duplicate reference")
                    refs[i]=(ordinal,offset);seen+=1
                else:
                    text=run_text(n);offset+=len(text);pieces.append(text)
                    if offset>100000:raise ValueError('paragraph text budget')
            texts[ordinal]=''.join(pieces)
        if seen!=sum(t.tag in tags for t in doc.iter()):raise ValueError("nested comment anchors unsupported")
        # Other story parts are deliberately outside this receipt; refuse their
        # comment references instead of claiming a complete classic roster.
        for name in names:
            if re.fullmatch(r"word/(?:header[0-9]+|footer[0-9]+|footnotes|endnotes)\.xml",name):
                tree,_=part(z,name)
                if any(t.tag in tags for t in tree.iter()):raise ValueError("non-main-story comments unsupported")
        ids=records.keys()|starts.keys()|ends.keys()|refs.keys()
        result={}
        for i in ids:
            s,e,r=starts.get(i),ends.get(i),refs.get(i)
            if s and e and (s[0]!=e[0] or s[1]>=e[1]):raise ValueError("nonliteral or cross-paragraph anchor")
            if r and e and r!=e:raise ValueError("reference not at range end")
            anchor=texts[s[0]][s[1]:e[1]] if s and e else None
            result[i]=(records.get(i),s,e,r,anchor)
        return result

def compare(approved,delivered,pin):
    if not isinstance(pin,str) or not re.fullmatch("[0-9a-f]{64}",pin) or hashlib.sha256(approved).hexdigest()!=pin:
        raise ValueError("approved digest mismatch")
    a,b=inventory(approved),inventory(delivered)
    complete=lambda row:all(x is not None for x in row)
    if not a or any(not complete(v) for v in a.values()):raise ValueError("complete approved classic comments required")
    fields=("literal_comment","range_start","range_end","reference","anchored_text")
    changes=[{"id":i,"fields":[k for j,k in enumerate(fields) if a.get(i,(None,)*5)[j]!=b.get(i,(None,)*5)[j]]}
             for i in sorted(a.keys()|b.keys()) if a.get(i)!=b.get(i)]
    return {"matches":not changes,"approved_comments":len(a),"delivered_comments":sum(v[0] is not None for v in b.values()),
            "delivered_incomplete":sum(not complete(v) for v in b.values()),"changes":changes,
            "scope":"classic_literal_comment_ids_main_direct_paragraph_offsets","viewer_checked":False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path);p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=compare(read(a.approved),read(a.delivered),a.require_approved_sha256)
    except (OSError,ValueError,TypeError,KeyError,ET.ParseError,BadZipFile,RuntimeError,RecursionError):p.exit(2,"classic comment evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])
if __name__=="__main__":raise SystemExit(main())
