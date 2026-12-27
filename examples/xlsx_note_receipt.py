"""Compare plain legacy XLSX cell notes in an explicitly selected range."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile
import warnings

MAX_FILE = 8 * 1024 * 1024
MAX_EXPANDED = 64 * 1024 * 1024


def read(path):
    with path.open("rb") as f:
        raw = f.read(MAX_FILE + 1)
    if len(raw) > MAX_FILE:
        raise ValueError("workbook byte budget")
    return raw


def notes(raw, sheet, area):
    from openpyxl import load_workbook
    from openpyxl.utils.cell import range_boundaries
    if len(raw)>MAX_FILE or not re.fullmatch(r"[A-Z]{1,3}[1-9][0-9]{0,6}(?::[A-Z]{1,3}[1-9][0-9]{0,6})?",area):
        raise ValueError("expected small workbook and finite cell range")
    a,b,c,d=range_boundaries(area)
    if not (1<=a<=c<=16384 and 1<=b<=d<=1048576) or (c-a+1)*(d-b+1)>20000:
        raise ValueError("range exceeds review budget")
    with ZipFile(io.BytesIO(raw)) as archive:
        infos=archive.infolist()
        names=[info.filename.casefold() for info in infos]
        if len(infos)>1000 or sum(info.file_size for info in infos)>MAX_EXPANDED or len(names)!=len(set(names)):
            raise ValueError("workbook archive budget or ambiguous members")
        if any("threadedcomment" in name or name.startswith("xl/persons/") for name in names):
            raise ValueError("threaded comments outside supported scope")
        # Also reject content-type declarations independently of part paths.
        content=archive.read("[Content_Types].xml").lower()
        if b"threadedcomment" in content or b"person+xml" in content:
            raise ValueError("threaded comments outside supported scope")
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        book=load_workbook(io.BytesIO(raw),read_only=False,data_only=False,keep_links=False)
    try:
        page=book[sheet]
        result={}
        for row in page.iter_rows(min_row=b,max_row=d,min_col=a,max_col=c):
            for cell in row:
                if cell.comment is not None:
                    text,author=cell.comment.text,cell.comment.author
                    if not isinstance(text,str) or not isinstance(author,str) or len(text)>32767 or len(author)>1024:
                        raise ValueError("unsupported legacy note")
                    result[cell.coordinate]=(text,author)
        return result
    finally:
        book.close()


def compare(approved, delivered, sheet, area, pin):
    digest=hashlib.sha256(approved).hexdigest()
    if not re.fullmatch("[0-9a-f]{64}",pin) or digest!=pin:
        raise ValueError("reference pin mismatch")
    a,b=notes(approved,sheet,area),notes(delivered,sheet,area)
    if not a:
        raise ValueError("approved range has no legacy notes")
    missing=sorted(a.keys()-b.keys())
    extra=sorted(b.keys()-a.keys())
    changed=[]
    for cell in sorted(a.keys()&b.keys()):
        fields=[name for name,x,y in zip(("text","author"),a[cell],b[cell]) if x!=y]
        if fields:
            changed.append({"cell":cell,"fields":fields})
    return {"matches":not (missing or extra or changed), "approved_sha256":digest,
            "delivered_sha256":hashlib.sha256(delivered).hexdigest(),
            "approved_notes":len(a),"delivered_notes":len(b),
            "missing_cells":missing,"unexpected_cells":extra,"changed":changed,
            "scope":"plain legacy note text/author at cell address; no layout, rich formatting or visibility proof"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--sheet",required=True);p.add_argument("--range",dest="area",required=True)
    p.add_argument("--require-approved-sha256",required=True)
    x=p.parse_args()
    try:
        r=compare(read(x.approved),read(x.delivered),x.sheet,x.area,x.require_approved_sha256)
    except Exception:
        p.exit(2,"legacy worksheet note evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
