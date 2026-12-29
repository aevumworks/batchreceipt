"""Verify a declared solid foreground over a solid background and captured mask."""
import argparse
import hashlib
import json
import math
from pathlib import Path

MAX_PIXELS=1000000
MAX_BYTES=32*1024*1024


def color(value):
    if type(value) is not list or len(value)!=3 or any(type(v) is not int or not 0<=v<=255 for v in value):
        raise ValueError("literal RGB8 color required")
    return value


def review(plan,mask,rgb):
    if type(plan) is not dict or set(plan)!={"width","height","foreground","background"}:
        raise ValueError("solid composite plan required")
    w,h=plan["width"],plan["height"]
    if type(w) is not int or type(h) is not int or min(w,h)<1 or w*h>MAX_PIXELS:
        raise ValueError("bounded frame dimensions")
    fg,bg=color(plan["foreground"]),color(plan["background"])
    if type(mask) is not list or len(mask)!=w*h or type(rgb) is not bytes or len(rgb)!=w*h*3:
        raise ValueError("mask or RGB8 byte extent")
    invalid=outside=mismatches=0
    max_error=0.0
    # Sample-space arithmetic; allow one quantization unit for compositing.
    for i,a in enumerate(mask):
        px=rgb[3*i:3*i+3]
        if any(not min(f,b)<=v<=max(f,b) for v,f,b in zip(px,fg,bg)):
            outside+=1
        if type(a) not in (int,float) or not math.isfinite(a) or not 0<=a<=1:
            invalid+=1
            continue
        error=max(abs(v-(f*a+b*(1-a))) for v,f,b in zip(px,fg,bg))
        max_error=max(max_error,error)
        mismatches+=int(error>1.00000001)
    return {"matched":invalid==outside==mismatches==0,"pixels":w*h,
            "invalid_alpha_pixels":invalid,"outside_convex_rgb_pixels":outside,
            "formula_mismatch_valid_alpha_pixels":mismatches,
            "max_formula_error_valid_alpha":round(max_error,6),
            "minimum_rgb_sample":min(rgb),"maximum_rgb_sample":max(rgb)}


def read(path):
    with path.open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("input byte limit")
    return raw


def decode(raw):
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate key")
            out[k]=v
        return out
    def invalid(_):raise ValueError("non-JSON number")
    return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path);p.add_argument("mask",type=Path);p.add_argument("rgb",type=Path)
    p.add_argument("--require-plan-sha256",required=True)
    p.add_argument("--require-mask-sha256",required=True)
    a=p.parse_args()
    try:
        plan,mask,rgb=read(a.plan),read(a.mask),read(a.rgb)
        if hashlib.sha256(plan).hexdigest()!=a.require_plan_sha256 or hashlib.sha256(mask).hexdigest()!=a.require_mask_sha256:
            raise ValueError("plan or mask pin")
        result=review(decode(plan),decode(mask),rgb)
        result["plan_sha256"]=a.require_plan_sha256
        result["mask_sha256"]=a.require_mask_sha256
        result["rgb_sha256"]=hashlib.sha256(rgb).hexdigest()
    except (ValueError,TypeError,OSError,OverflowError,RecursionError):
        p.exit(2,"solid-composite evidence unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])


if __name__=="__main__":
    raise SystemExit(main())
