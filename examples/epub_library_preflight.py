"""Batch read-only EPUB navigation preflight, using a single snapshot per book."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import BadZipFile
from examples.epub_anchor_nesting import inspect_epub
from examples.epub_spine_fallback import inspect as inspect_spine

LIMIT=64*1024*1024
UNAVAILABLE=(OSError,ValueError,KeyError,ET.ParseError,BadZipFile,RuntimeError)

def read_book(path):
    with path.open("rb") as f:raw=f.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError("book snapshot budget")
    return raw

def book(path):
    row={"file":str(path),"sha256":None,"status":"unavailable","checks":{},"findings":[]}
    try:raw=read_book(path)
    except UNAVAILABLE:
        row["findings"].append("file_unavailable");return row
    row["sha256"]=hashlib.sha256(raw).hexdigest()
    for name,check in (("spine",inspect_spine),("anchors",inspect_epub)):
        try:row["checks"][name]=check(BytesIO(raw))
        except UNAVAILABLE:row["checks"][name]=None;row["findings"].append(name+"_unavailable")
    spine=row["checks"]["spine"];anchors=row["checks"]["anchors"]
    if spine is not None:
        if not spine["matched"]:row["findings"].append("unresolved_xhtml_spine")
        if any(r["selected"] is not None and len(r["chain"])>1 for r in spine["spine"]):
            row["findings"].append("fallback_required")
    if anchors is not None and not anchors["matched"]:row["findings"].append("nested_anchors")
    if None in row["checks"].values():return row
    row["status"]="review" if row["findings"] else "pass"
    return row

def inspect_books(paths):
    if not 1<=len(paths)<=32:raise ValueError("provide 1–32 explicit EPUB files")
    rows=[book(p) for p in paths]
    counts={k:sum(r["status"]==k for r in rows) for k in ("pass","review","unavailable")}
    return {"scope":"XHTML-only spine alternatives and literal nested anchors",
            "counts":counts,"books":rows}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("books",type=Path,nargs="+");a=p.parse_args()
    try:r=inspect_books(a.books)
    except ValueError:p.exit(2,"EPUB batch evidence unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return 2 if r["counts"]["unavailable"] else int(bool(r["counts"]["review"]))
if __name__=="__main__":raise SystemExit(main())
