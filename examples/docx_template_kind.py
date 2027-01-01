"""Convert an ordinary macro-free DOTX package to DOCX by one declared type change."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

CT="[Content_Types].xml"
NS="{http://schemas.openxmlformats.org/package/2006/content-types}"
REL="{http://schemas.openxmlformats.org/package/2006/relationships}"
DOTX="application/vnd.openxmlformats-officedocument.wordprocessingml.template.main+xml"
DOCX="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
MAX=32*1024*1024


def xml(raw):
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("unsupported XML declaration")
    return ET.fromstring(raw)


def read_package(path):
    with Path(path).open("rb") as f:raw=f.read(MAX+1)
    if not 0<len(raw)<=MAX:raise ValueError("bounded package")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if len(infos)>1024 or sum(i.file_size for i in infos)>MAX:
            raise ValueError("package size budget")
        parts={}
        names=set()
        for i in infos:
            name=i.filename
            low=name.lower()
            if (i.is_dir() or low in names or any(p in ("",".","..") for p in name.split("/"))
                or "\\" in name or ":" in name or
                any(x in low for x in ("vbaproject","activex","embeddings/","_xmlsignatures/"))):
                raise ValueError("unsupported or ambiguous package part")
            names.add(low)
            parts[name]=z.read(i)
        if CT not in parts or "_rels/.rels" not in parts or "word/document.xml" not in parts:
            raise ValueError("ordinary Word package required")
        root=xml(parts[CT])
        if root.tag != NS+"Types":raise ValueError("content-types root")
        values=[e.get("ContentType","") for e in root]
        if any(any(x in v.lower() for x in ("macroenabled","vba","activex","signature")) for v in values):
            raise ValueError("unsupported active or signed package")
        doc=[e.get("ContentType") for e in root.findall(NS+"Override") if e.get("PartName")=="/word/document.xml"]
        if len(doc)!=1 or doc[0] not in (DOTX,DOCX):raise ValueError("unsupported document kind")
        rels=xml(parts["_rels/.rels"])
        main=[e for e in rels.findall(REL+"Relationship") if e.get("Type","").endswith("/officeDocument")]
        if len(main)!=1 or main[0].get("Target") not in ("word/document.xml","/word/document.xml"):
            raise ValueError("unsupported main relationship")
        for name,data in parts.items():
            if name.endswith(".rels") and any(e.get("TargetMode")=="External" for e in xml(data)):
                raise ValueError("external relationship outside this contract")
        return raw,infos,parts,doc[0]


def converted_parts(parts):
    raw=parts[CT]
    old=DOTX.encode("ascii")
    if raw.count(old)!=1:raise ValueError("ambiguous serialized template type")
    return dict(parts,**{CT:raw.replace(old,DOCX.encode("ascii"))})


def review(source,target,pin):
    raw,_,a,kind=read_package(source)
    if hashlib.sha256(raw).hexdigest()!=pin or kind!=DOTX:raise ValueError("approved DOTX source")
    _,_,b,outkind=read_package(target)
    want=converted_parts(a)
    return {"matched":outkind==DOCX and want==b,
            "missing":sorted(want.keys()-b.keys()),"unexpected":sorted(b.keys()-want.keys()),
            "changed":sorted(k for k in want.keys()&b.keys() if want[k]!=b[k])}


def convert(source,target,pin):
    raw,infos,parts,kind=read_package(source)
    if hashlib.sha256(raw).hexdigest()!=pin or kind!=DOTX:raise ValueError("approved DOTX source")
    want=converted_parts(parts)
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,"w") as z:
        for i in infos:z.writestr(i,want[i.filename])
    data=buffer.getvalue()
    if len(data)>MAX:raise ValueError("output budget")
    with Path(target).open("xb") as f:
        if f.write(data)!=len(data):raise OSError("short write")
    result=review(source,target,pin)
    if not result["matched"]:raise ValueError("delivered package differs")
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("convert","review"))
    p.add_argument("source",type=Path)
    p.add_argument("target",type=Path)
    p.add_argument("--source-sha256",required=True)
    a=p.parse_args()
    try:
        result=(convert if a.mode=="convert" else review)(a.source,a.target,a.source_sha256)
    except (ValueError,OSError,ET.ParseError,zipfile.BadZipFile,RuntimeError):
        p.exit(2,"invalid or unsupported template evidence; do not use incomplete output\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])


if __name__=="__main__":
    raise SystemExit(main())
