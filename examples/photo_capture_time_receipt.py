"""Read the three explicitly selected EXIF capture-time declarations."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re

TAG = {"datetime_original":36867,"offset_time_original":36881,"subsec_time_original":37521}
EPOCH=datetime(1970,1,1,tzinfo=timezone.utc)

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out: raise ValueError("duplicate key")
        out[k]=v
    return out

def instant(fields):
    date,offset,subsec=(fields.get(k) for k in TAG)
    if date is None or offset is None: return None
    if not isinstance(date,str) or not re.fullmatch(r"[0-9]{4}:[0-9]{2}:[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}",date):
        raise ValueError("unsupported capture date")
    if not isinstance(offset,str) or not re.fullmatch(r"[+-][0-9]{2}:[0-9]{2}",offset) or offset=="-00:00":
        raise ValueError("unsupported explicit offset")
    h,m=int(offset[1:3]),int(offset[4:6])
    if m>=60 or h>14 or (h==14 and m): raise ValueError("offset outside supported range")
    shift=(h*60+m)*(1 if offset[0]=="+" else -1)
    dt=datetime.strptime(date,"%Y:%m:%d %H:%M:%S").replace(tzinfo=timezone(timedelta(minutes=shift)))
    diff=dt-EPOCH
    if subsec is not None and (not isinstance(subsec,str) or not re.fullmatch(r"[0-9]{1,9}",subsec)):
        raise ValueError("unsupported fractional declaration")
    frac=int((subsec or "0").ljust(9,"0"))
    return {"epoch_ns":(diff.days*86400+diff.seconds)*1000000000+frac,
            "declared_fraction_digits":len(subsec or "")}

def read_fields(path):
    from PIL import Image
    with Image.open(path) as img:
        if img.format not in ("JPEG","PNG","TIFF","WEBP") or getattr(img,"n_frames",1)!=1:
            raise ValueError("supported single-image JPEG/PNG/TIFF/WebP only")
        exif=img.getexif()
        if any(v in exif for v in TAG.values()): raise ValueError("ambiguous nonstandard root timestamp tag")
        nested=exif.get_ifd(34665)
        return {k:nested.get(v) for k,v in TAG.items()}

def read_container_fields(path):
    """Read selected nested ASCII declarations from static PNG or classic TIFF."""
    from examples.exif_transform_labels import png_exif_payload
    from examples.tiff_page_metadata_receipt import TIFF, read
    raw=read(path)
    empty={k:None for k in TAG}
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raw=png_exif_payload(raw)
        if raw is None: return empty
    elif raw[:2] not in (b"II",b"MM"):
        raise ValueError("container reader supports static PNG/classic TIFF")
    t=TIFF(raw)
    root,following=t.ifd(t.root)
    if following or any(tag in root for tag in TAG.values()):
        raise ValueError("unsupported page chain or root timestamp")
    if 34665 not in root: return empty
    typ,count,offset,_=root[34665]
    if (typ,count)!=(4,1): raise ValueError("invalid EXIF IFD")
    nested,following=t.ifd(offset)
    if following: raise ValueError("unsupported EXIF page chain")
    for key,tag in TAG.items():
        status,_=t.text(nested,tag)
        if status=="present":
            _,n,value,inline=nested[tag]
            pos=inline if n<=4 else value
            empty[key]=t.data[pos:pos+n-1].decode("ascii")
    return empty


def review(plan,observed):
    if not isinstance(plan,dict) or set(plan)!=set(TAG) or plan["datetime_original"] is None or plan["offset_time_original"] is None:
        raise ValueError("explicit approved date, offset and fraction (or null) required")
    expected=instant(plan)
    actual=instant(observed)
    differences=[k for k in TAG if plan[k]!=observed.get(k)]
    return {"match":not differences,"different_fields":differences,
            "approved_instant":expected,"observed_instant":actual,
            "same_declared_instant":None if actual is None else expected["epoch_ns"]==actual["epoch_ns"]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("image",type=Path);p.add_argument("plan",type=Path)
    p.add_argument("--require-plan-sha256",required=True)
    p.add_argument("--reader",choices=("pillow","container"),default="pillow")
    a=p.parse_args()
    try:
        with a.plan.open("rb") as f: raw=f.read(4097)
        if len(raw)>4096 or hashlib.sha256(raw).hexdigest()!=a.require_plan_sha256: raise ValueError("plan mismatch")
        reader=read_container_fields if a.reader=="container" else read_fields
        result=review(json.loads(raw,object_pairs_hook=unique),reader(a.image))
    except (OSError,ValueError,TypeError,OverflowError,ImportError):
        p.exit(2,"capture-time evidence unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["match"])

if __name__=="__main__":
    raise SystemExit(main())
