"""Read-only acceptance of one explicitly approved rectangular frame edit."""
import argparse
import hashlib
import json
from io import BytesIO
from pathlib import Path

def read(path):
    with path.open("rb") as f:
        data=f.read(16*1024*1024+1)
    if len(data)>16*1024*1024:raise ValueError("file budget")
    return data

def sha(path):
    return hashlib.sha256(read(path)).hexdigest()

def review(source, delivered, pin, frame, rectangle, rgba):
    from PIL import Image
    approved=read(source);output=read(delivered)
    if hashlib.sha256(approved).hexdigest()!=pin or type(frame) is not int or frame<0 or frame>1024:
        raise ValueError("approved source pin and frame required")
    if len(rectangle)!=4 or any(type(v) is not int for v in rectangle) or len(rgba)!=4 or any(type(v) is not int or not 0<=v<=255 for v in rgba):
        raise ValueError("explicit half-open rectangle and RGBA required")
    with Image.open(BytesIO(approved)) as im:
        if im.width*im.height>1_000_000:raise ValueError("pixel budget")
        im.seek(frame)
        if im.width*im.height>1_000_000:raise ValueError("selected frame pixel budget")
        w,h=im.size;x0,y0,x1,y1=rectangle
        if not (0<=x0<x1<=w and 0<=y0<y1<=h):raise ValueError("rectangle outside frame")
        expected=bytearray(im.convert("RGBA").tobytes())
        for y in range(y0,y1):
            expected[4*(y*w+x0):4*(y*w+x1)]=bytes(rgba)*(x1-x0)
    with Image.open(BytesIO(output)) as im:
        if im.format!="PNG" or im.size!=(w,h) or getattr(im,"n_frames",1)!=1:
            raise ValueError("one same-sized PNG required")
        actual=im.convert("RGBA").tobytes()
    differs=sum(expected[i:i+4]!=actual[i:i+4] for i in range(0,len(expected),4))
    return {"matched":differs==0,"different_pixels":differs,"frame":frame,"size":[w,h],
            "expected_rgba_sha256":hashlib.sha256(expected).hexdigest(),
            "delivered_rgba_sha256":hashlib.sha256(actual).hexdigest()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--require-source-sha256",required=True);p.add_argument("--frame",type=int,required=True)
    p.add_argument("--rect",nargs=4,type=int,required=True);p.add_argument("--rgba",nargs=4,type=int,required=True)
    a=p.parse_args()
    try:
        if max(a.source.stat().st_size,a.delivered.stat().st_size)>16*1024*1024:raise ValueError("file budget")
        result=review(a.source,a.delivered,a.require_source_sha256,a.frame,a.rect,a.rgba)
    except (ValueError,OSError,EOFError,ImportError):
        p.exit(2,"Frame edit evidence unavailable\n")
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])

if __name__=="__main__":raise SystemExit(main())
