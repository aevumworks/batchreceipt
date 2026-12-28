"""Compare explicit main-document DOCX hyperlink bindings without visiting URLs."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile,BadZipFile

from examples.pptx_slide_sequence_receipt import read, part, MAX_BYTES, MAX_EXPANDED

W="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
P="http://schemas.openxmlformats.org/package/2006/relationships"


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def inventory(raw):
    if not 0<len(raw)<=MAX_BYTES:
        raise ValueError("package size")
    with ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(names)>10000 or len({n.casefold() for n in names})!=len(names) or sum(i.file_size for i in infos)>MAX_EXPANDED:
            raise ValueError("package inventory")
        doc,_=part(z,"word/document.xml")
        if doc.tag!=f"{{{W}}}document":
            raise ValueError("standard main document required")
        rels={}
        if "word/_rels/document.xml.rels" in names:
            root,_=part(z,"word/_rels/document.xml.rels")
            if root.tag!=f"{{{P}}}Relationships":
                raise ValueError("unsupported relationships")
            for rel in root:
                rid=rel.get("Id")
                if rel.tag!=f"{{{P}}}Relationship" or not rid or rid in rels:
                    raise ValueError("ambiguous relationship")
                rels[rid]=rel
        rows=[]
        for index,p in enumerate(doc.iter(f"{{{W}}}p"),1):
            for ordinal,node in enumerate(p.findall(f"{{{W}}}hyperlink"),1):
                rid=node.get(f"{{{R}}}id")
                anchor=node.get(f"{{{W}}}anchor","")
                if rid:
                    rel=rels.get(rid)
                    if rel is None or rel.get("Type")!=R+"/hyperlink" or rel.get("TargetMode")!="External" or not rel.get("Target"):
                        raise ValueError("unresolved or unsupported external hyperlink")
                    target=rel.get("Target")
                    kind="external"
                elif anchor:
                    target=""
                    kind="internal-anchor"
                else:
                    raise ValueError("unsupported hyperlink")
                if len(target)>4096 or len(anchor)>4096:
                    raise ValueError("hyperlink target budget")
                # Direct paragraph hyperlinks only; field codes/drawing hyperlinks
                # and nested revision/structured controls are outside this scope.
                label="".join(t.text or "" for t in node.iter(f"{{{W}}}t"))
                rows.append((index,ordinal,kind,digest(label),digest(target),digest(anchor)))
                if len(rows)>20000:
                    raise ValueError("link budget")
        if len(rows)!=sum(1 for _ in doc.iter(f"{{{W}}}hyperlink")):
            raise ValueError("unsupported nested hyperlink")
    return rows


def compare(approved, delivered, pin):
    if not re.fullmatch("[0-9a-f]{64}",pin) or hashlib.sha256(approved).hexdigest()!=pin:
        raise ValueError("approved digest mismatch")
    a,b=inventory(approved),inventory(delivered)
    locations_a={row[:2]:row[2:] for row in a}
    locations_b={row[:2]:row[2:] for row in b}
    both=locations_a.keys()&locations_b.keys()
    return {"matched":a==b,"approved_links":len(a),"delivered_links":len(b),
            "missing_locations":len(locations_a.keys()-locations_b.keys()),
            "extra_locations":len(locations_b.keys()-locations_a.keys()),
            "changed_labels":sum(locations_a[k][1]!=locations_b[k][1] for k in both),
            "changed_bindings":sum(locations_a[k][0:1]+locations_a[k][2:]!=locations_b[k][0:1]+locations_b[k][2:] for k in both),
            "approved_sha256":pin,"delivered_sha256":hashlib.sha256(delivered).hexdigest()}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--require-approved-sha256",required=True);args=p.parse_args()
    try:r=compare(read(args.approved),read(args.delivered),args.require_approved_sha256)
    except (OSError,ValueError,KeyError,TypeError,ET.ParseError,BadZipFile,RuntimeError,RecursionError):
        p.exit(2,"selected DOCX hyperlink evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])


if __name__=="__main__":raise SystemExit(main())
