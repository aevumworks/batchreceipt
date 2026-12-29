"""Hidden RGB invariance for equivalent straight-RGBA8 inputs and opaque RGB8 deliveries."""
import argparse
import hashlib
import json
from pathlib import Path
from examples.solid_composite_receipt import color,decode,read,MAX_PIXELS


def dimensions(shape):
    if type(shape) is not list or len(shape)!=2 or any(type(v) is not int or v<=0 for v in shape) or shape[0]*shape[1]>MAX_PIXELS:
        raise ValueError("bounded width/height required")
    return shape[0]*shape[1]


def review(plan,source_a,source_b,output_a,output_b):
    if type(plan) is not dict or set(plan)!={"source_size","output_size","background"}:
        raise ValueError("explicit paired-frame plan required")
    n=dimensions(plan["source_size"]);m=dimensions(plan["output_size"])
    bg=bytes(color(plan["background"]))
    if any(type(v) is not bytes or len(v)!=s for v,s in
        ((source_a,n*4),(source_b,n*4),(output_a,m*3),(output_b,m*3))):
        raise ValueError("raw frame extent")
    hidden=visible=0
    for i in range(n):
        a,b=source_a[4*i:4*i+4],source_b[4*i:4*i+4]
        if a[3]!=b[3] or (a[3]>0 and a!=b):
            raise ValueError("input pair not equivalent under source-over")
        if a[3]:visible+=1
        elif a[:3]!=b[:3]:hidden+=1
    if not hidden or not visible:
        raise ValueError("non-vacuous hidden-color contrast required")
    different=0;max_delta=0;non_bg_a=non_bg_b=0
    for i in range(m):
        a,b=output_a[3*i:3*i+3],output_b[3*i:3*i+3]
        different+=int(a!=b)
        non_bg_a+=int(a!=bg);non_bg_b+=int(b!=bg)
        max_delta=max(max_delta,max(abs(x-y) for x,y in zip(a,b)))
    return {"matched":different==0 and non_bg_a>0 and non_bg_b>0,"source_visible_pixels":visible,
            "different_hidden_rgb_pixels":hidden,"different_output_pixels":different,
            "max_channel_difference":max_delta,"nonbackground_output_a":non_bg_a,
            "nonbackground_output_b":non_bg_b,"output_pixels":m}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("plan","source_a","source_b","output_a","output_b"):
        p.add_argument(name,type=Path)
    for name in ("plan","source-a","source-b"):
        p.add_argument("--require-"+name+"-sha256",required=True)
    a=p.parse_args()
    try:
        plan,sa,sb,oa,ob=[read(getattr(a,k)) for k in ("plan","source_a","source_b","output_a","output_b")]
        for data,pin in ((plan,a.require_plan_sha256),(sa,a.require_source_a_sha256),(sb,a.require_source_b_sha256)):
            if hashlib.sha256(data).hexdigest()!=pin:raise ValueError("unapproved plan/source")
        r=review(decode(plan),sa,sb,oa,ob)
        r.update(output_a_sha256=hashlib.sha256(oa).hexdigest(),output_b_sha256=hashlib.sha256(ob).hexdigest())
    except (ValueError,TypeError,OSError,OverflowError,RecursionError):
        p.exit(2,"paired alpha evidence unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return int(not r["matched"])


if __name__=="__main__":
    raise SystemExit(main())
