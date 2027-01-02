"""Stage or independently verify a full single-row DOCX merge."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET
import zipfile

W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
LIMIT=16*1024*1024
EXPANDED=64*1024*1024
def digest(raw):return hashlib.sha256(raw).hexdigest()

def read(path):
    p=Path(path)
    if p.is_symlink() or not p.is_file():raise ValueError("regular file required")
    with p.open("rb") as f:raw=f.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError("package budget exceeded")
    return raw

def root(raw):
    if len(raw)>LIMIT:raise ValueError("package budget exceeded")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members=z.infolist()
        if len(members)>4096 or len({m.filename for m in members})!=len(members) or sum(m.file_size for m in members)>EXPANDED:
            raise ValueError("package inventory or expansion budget")
        data=z.read("word/document.xml")
    text=data.decode("utf-8-sig")
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():raise ValueError("DTD unsupported")
    parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True,insert_pis=True))
    xml=ET.fromstring(text,parser=parser)
    if xml.tag!=W+"document":raise ValueError("not a Word document")
    return xml

def node(e,depth=0):
    if depth>64 or not isinstance(e.tag,str):raise ValueError("unsupported XML node")
    return (e.tag,tuple(sorted(e.attrib.items())),e.text or "",tuple((node(c,depth+1),c.tail or "") for c in e))

def extract(raw,index,merged):
    body=root(raw).find(W+"body")
    if body is None:raise ValueError("missing body")
    tables=body.findall(W+"tbl")
    if type(index) is not int or not 0<=index<len(tables):raise ValueError("invalid top-level table index")
    table=tables[index];grid=table.find(W+"tblGrid");rows=table.findall(W+"tr")
    if grid is None or len(rows)!=1 or any(e.tag not in {W+"tblPr",W+"tblGrid",W+"tr"} for e in table):
        raise ValueError("one direct row required")
    cols=len(grid.findall(W+"gridCol"));row=rows[0];cells=row.findall(W+"tc")
    if not 2<=cols<=128 or len(cells)!=(1 if merged else cols) or any(e.tag not in {W+"trPr",W+"tc"} for e in row):
        raise ValueError("unambiguous full row required")
    props=row.find(W+"trPr")
    if props is not None and any(props.find(W+t) is not None for t in ("gridBefore","gridAfter")):raise ValueError("partial row unsupported")
    result=[]
    for cell in cells:
        if any(e.tag not in {W+"tcPr",W+"p"} for e in cell):raise ValueError("direct paragraph blocks required")
        props=cell.find(W+"tcPr");span=None if props is None else props.find(W+"gridSpan")
        if props is not None and any(props.find(W+t) is not None for t in ("vMerge","hMerge")):raise ValueError("unsupported merge declaration")
        if merged:
            if span is None or span.get(W+"val")!=str(cols):raise ValueError("wrong merged span")
        elif span is not None:raise ValueError("already merged")
        paragraphs=cell.findall(W+"p")
        if not paragraphs:raise ValueError("missing paragraph")
        for p in paragraphs:
            if len(p) or p.attrib or p.text:result.append(node(p))
    return cols,tuple(result)

def verify(source,output,index,pin):
    if digest(source)!=pin:raise ValueError("source pin mismatch")
    expected=extract(source,index,False);actual=extract(output,index,True)
    if expected!=actual:raise ValueError("ordered paragraph or grid mismatch")
    return dict(accepted=True,columns=expected[0],meaningful_paragraphs=len(expected[1]))

def produce(source_path,out,index,pin):
    from docx_merge_paragraph_native import retained_merge
    source=read(source_path)
    if digest(source)!=pin:raise ValueError("source pin mismatch")
    extract(source,index,False)
    out=Path(out)
    if out.exists() or out.is_symlink():raise FileExistsError(out)
    candidate=retained_merge(source,index)
    result=verify(source,candidate,index,pin)
    with tempfile.TemporaryDirectory(dir=out.parent) as d:
        stage=Path(d)/"candidate.docx";stage.write_bytes(candidate)
        verify(source,read(stage),index,pin)
        if read(source_path)!=source:raise ValueError("source changed")
        os.link(stage,out)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("mode",choices=["produce","verify"])
    p.add_argument("source");p.add_argument("output");p.add_argument("--table-index",type=int,required=True);p.add_argument("--source-sha256",required=True)
    a=p.parse_args()
    try:
        if a.mode=="produce":r=produce(a.source,a.output,a.table_index,a.source_sha256)
        else:
            source=read(a.source);out=read(a.output);r=verify(source,out,a.table_index,a.source_sha256)
            if read(a.source)!=source or read(a.output)!=out:raise ValueError("input changed")
        print(json.dumps(r));return 0
    except (ValueError,OSError,KeyError,IndexError,ET.ParseError,zipfile.BadZipFile,RuntimeError) as e:
        print(json.dumps({"accepted":False,"error":str(e)}));return 2
if __name__=="__main__":raise SystemExit(main())
