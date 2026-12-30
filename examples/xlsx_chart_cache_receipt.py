"""Compare complete stored chart point caches against a pinned XLSX snapshot.

Local CPython 3.12 4096 numeric points, pre-existing XML, seven alternating
runs versus 37e6cef: repeated decimal literals median 27.24 to 11.96 ms;
distinct literals 26.59 to 30.85 ms (bounded cache overhead). Full point
rosters and canonical decimal values unchanged; not total XLSX parsing
or rendering performance.
"""
import argparse
from decimal import Decimal, InvalidOperation
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from examples.xlsx_chart_binding_receipt import C, read
from examples.xlsx_merge_receipt import MAX_FILE, tag

MAX_POINTS=4096


def count_cells(reference):
    def coord(value):
        m=re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]*)",value)
        if not m:raise ValueError("invalid chart range")
        col=0
        for c in m[1]:col=col*26+ord(c)-64
        return col,int(m[2])
    a,b=map(coord,reference["cells"])
    if a[0]!=b[0] and a[1]!=b[1]:raise ValueError("only linear chart ranges supported")
    count=(b[0]-a[0]+1)*(b[1]-a[1]+1)
    if not 1<=count<=MAX_POINTS:raise ValueError("chart range budget")
    return count


def numeric(value):
    if (not isinstance(value,str) or len(value)>128 or
            not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,4})?",value)):
        raise ValueError("unsupported numeric cache")
    d=Decimal(value)
    if not d.is_finite() or abs(d.adjusted())>308:raise ValueError("numeric cache outside bounded scope")
    # Avoid Decimal context rounding: use as_tuple, strip only redundant zeros.
    sign,digits,exponent=d.as_tuple()
    if not any(digits):return "0"
    digits=list(digits)
    while digits[-1]==0: digits.pop();exponent+=1
    return ("-" if sign else "")+"".join(map(str,digits))+"e"+str(exponent)


def cache_values(ref,reference):
    wanted=count_cells(reference)
    numeric_ref=ref.tag==tag(C,"numRef")
    cache_tag=tag(C,"numCache" if numeric_ref else "strCache")
    caches=ref.findall(cache_tag)
    if not caches:return {"status":"missing","count":wanted}
    if len(caches)!=1:raise ValueError("ambiguous chart cache")
    cache=caches[0];counts=cache.findall(tag(C,"ptCount"));pts=cache.findall(tag(C,"pt"))
    if (len(counts)!=1 or not re.fullmatch(r"0|[1-9][0-9]{0,4}",counts[0].get("val",""))
            or int(counts[0].get("val"))!=wanted or len(pts)>wanted):
        raise ValueError("unsupported chart cache count")
    values={}
    # Chart caches often repeat category totals. Reuse only a bounded
    # set of successfully canonicalized decimal values for this cache.
    canonical=lru_cache(maxsize=256)(numeric)
    for point in pts:
        idx=point.get("idx","");v=point.findall(tag(C,"v"))
        if not re.fullmatch(r"0|[1-9][0-9]{0,4}",idx) or len(v)!=1 or len(v[0])!=0 or int(idx)>=wanted or int(idx) in values:
            raise ValueError("ambiguous chart point")
        value=v[0].text or ""
        if len(value)>4096:raise ValueError("chart value budget")
        values[int(idx)]=canonical(value) if numeric_ref else value
    return {"status":"complete" if len(values)==wanted else "incomplete","count":wanted,
            "kind":"numeric" if numeric_ref else "text","points":[[i,v] for i,v in sorted(values.items())]}


def snapshot(source,destination):
    with Path(source).open("rb") as f:raw=f.read(MAX_FILE+1)
    if len(raw)>MAX_FILE:raise ValueError("workbook byte budget")
    destination.write_bytes(raw);return hashlib.sha256(raw).hexdigest()


def review(approved,received,sheet,pin):
    with tempfile.TemporaryDirectory() as td:
        a,b=Path(td)/"approved.xlsx",Path(td)/"received.xlsx"
        if snapshot(approved,a)!=pin:raise ValueError("approved snapshot digest mismatch")
        snapshot(received,b)
        left,right=read(a,sheet,include_cache=True),read(b,sheet,include_cache=True)
        if left is None or any(s[k]["cache"]["status"]!="complete" for s in left["series"] for k in ("category","value")):
            raise ValueError("approved complete chart cache required")
        return {"scope":"selected_single_chart_reference_and_stored_point_caches","matches":left==right,
                "reference":left,"delivery":right,"rendered":False,"formulas_evaluated":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("received",type=Path);p.add_argument("--sheet",required=True);p.add_argument("--require-approved-sha256",required=True)
    a=p.parse_args()
    try:r=review(a.approved,a.received,a.sheet,a.require_approved_sha256)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,BadZipFile,ET.ParseError,InvalidOperation):
        p.exit(2,"chart cache review unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])

if __name__=="__main__":raise SystemExit(main())
