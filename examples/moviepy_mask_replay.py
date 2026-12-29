"""Actual pinned MoviePy rotation and solid-color compositing controls."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from examples.solid_composite_receipt import review

COMMIT="211e4b15f6ce4f34a6a9efbfff40590e43a68f77"
ROTATE_SHA256="076b5991717da1269b137c31918f984f97626cc2c2612b4a1463555917295ffd"


def run(upstream):
    if hashlib.sha256((upstream/"moviepy/video/fx/Rotate.py").read_bytes()).hexdigest()!=ROTATE_SHA256:
        raise ValueError("unexpected upstream Rotate source")
    sys.path.insert(0,str(upstream.resolve()))
    import moviepy
    from moviepy import ColorClip,CompositeVideoClip,vfx
    import cv2
    import numpy as np
    if Path(moviepy.__file__).resolve().parent!=upstream.resolve()/"moviepy":
        raise ValueError("not executing pinned source")
    plan={"width":200,"height":200,"foreground":[240]*3,"background":[250]*3}
    rows=[]
    for angle in (15,30,45,60):
        bg=ColorClip((200,200),color=(250,250,250),duration=1)
        gray=ColorClip((60,60),color=(240,240,240),duration=1).with_mask()
        for variant in ("nearest","bilinear","bicubic","clamp_only","solid_color_control"):
            resample=variant if variant in ("nearest","bilinear","bicubic") else "bicubic"
            rot=gray.with_effects([vfx.Rotate(angle,resample=resample)])
            if variant in ("clamp_only","solid_color_control"):
                mask=rot.mask.transform(lambda gf,t:np.clip(gf(t),0,1))
                rot=(rot.with_mask(mask) if variant=="clamp_only" else
                     ColorClip(rot.size,color=(240,240,240),duration=1).with_mask(mask))
            frame=CompositeVideoClip([bg,rot.with_position("center")]).get_frame(0)
            mask=rot.mask.get_frame(0)
            if frame.shape!=(200,200,3) or frame.dtype!=np.uint8:
                raise ValueError("unexpected frame declaration")
            hh,ww=mask.shape
            x,y=int((200-ww)/2),int((200-hh)/2)
            canvas=np.zeros((200,200),dtype=np.float64)
            canvas[y:y+hh,x:x+ww]=mask
            checked=review(plan,canvas.ravel().tolist(),frame.tobytes())
            rows.append({"angle":angle,"variant":variant,
                         "mask_min":round(float(mask.min()),6),"mask_max":round(float(mask.max()),6),
                         "dark_pixels_below_100":int((frame.min(axis=2)<100).sum()),**checked})
    if len(rows)!=20:
        raise ValueError("case roster")
    for r in rows:
        v=r["variant"]
        if v in ("nearest","solid_color_control"):
            if not r["matched"]:raise ValueError("valid solid composite rejected")
        elif v=="bicubic":
            if not r["invalid_alpha_pixels"] or not r["dark_pixels_below_100"] or r["matched"]:
                raise ValueError("overshoot contrast was not reproduced")
        elif r["invalid_alpha_pixels"] or r["dark_pixels_below_100"] or not r["outside_convex_rgb_pixels"] or r["matched"]:
            raise ValueError("dark halo contrast was not reproduced")
    return {"source_commit":COMMIT,"rotate_sha256":ROTATE_SHA256,
            "opencv":cv2.__version__,"numpy":np.__version__,"rows":rows}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("upstream",type=Path)
    print(json.dumps(run(p.parse_args().upstream),sort_keys=True,indent=2))
