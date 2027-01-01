"""Read-only classic TIFF selected resolution/exposure rational receipt."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
from .tiff_page_metadata_receipt import TIFF, read, sha

FIELDS = {"x_resolution": (282,5), "y_resolution": (283,5), "exposure_bias": (37380,10)}


def inspect(data, expected):
    if not expected or set(expected)-set(FIELDS):
        raise ValueError("explicit selected fields required")
    t = TIFF(data)
    tags, next_ifd = t.ifd(t.root)
    if next_ifd:
        raise ValueError("single main page only")
    out = {}
    for field, declared in expected.items():
        wanted = Fraction(declared)
        tag, typ = FIELDS[field]
        entries = tags
        if field == "exposure_bias" and 34665 in tags:
            kind, count, offset, _ = tags[34665]
            if kind != 4 or count != 1:
                raise ValueError("EXIF pointer type")
            child, following = t.ifd(offset)
            if following or tag in tags and tag in child:
                raise ValueError("ambiguous exposure storage")
            if tag in child:
                entries = child
        if tag not in entries:
            out[field] = {"status":"absent"}
            continue
        kind, count, offset, _ = entries[tag]
        if kind != typ or count != 1 or offset < 8:
            out[field] = {"status":"unsupported"}
            continue
        n,d = t.unpack("II" if kind == 5 else "ii", offset)
        status = "nonfinite" if d == 0 else "match" if Fraction(n,d)==wanted else "different"
        out[field] = {"status":status,"numerator":n,"denominator":d}
    return {"sha256":sha(data),"fields":out,"matched":all(v["status"]=="match" for v in out.values())}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file",type=Path)
    p.add_argument("--expect",action="append",required=True,metavar="FIELD=RATIONAL")
    a=p.parse_args()
    try:
        expected={}
        for arg in a.expect:
            key,val=arg.split("=",1)
            if key in expected or len(val)>100:
                raise ValueError("invalid declaration")
            expected[key]=val
        result=inspect(read(a.file),expected)
    except (ValueError,ZeroDivisionError,OSError,OverflowError):
        p.exit(2,"TIFF rational evidence unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])

if __name__=="__main__":
    raise SystemExit(main())
