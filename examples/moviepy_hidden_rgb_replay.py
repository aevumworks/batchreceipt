"""A two-source metamorphic test, actual MoviePy and OpenCV premultiplied control."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from examples.alpha_resample_receipt import review
from examples.moviepy_mask_replay import COMMIT,ROTATE_SHA256


def run(upstream):
    if hashlib.sha256((upstream/"moviepy/video/fx/Rotate.py").read_bytes()).hexdigest()!=ROTATE_SHA256:
        raise ValueError("unexpected Rotate source")
    sys.path.insert(0,str(upstream.resolve()))
    import moviepy
    from moviepy import ImageClip,ColorClip,CompositeVideoClip,vfx
    import cv2
    import numpy as np
    if Path(moviepy.__file__).resolve().parent!=upstream.resolve()/"moviepy":
        raise ValueError("wrong source import")
    h=w=64;y,x=np.mgrid[:h,:w]
    a8=np.rint(np.clip((25-np.hypot(x-31.5,y-31.5))/4,0,1)*255).astype(np.uint8)
    alpha=a8.astype(np.float32)/255
    rgb=np.stack([100+x*2,50+y*3,200-x],axis=2).astype(np.uint8)
    a=rgb.copy();b=rgb.copy();a[a8==0]=[0,0,0];b[a8==0]=[255,0,255]
    sa,sb=[np.dstack([img,a8]).tobytes() for img in (a,b)]
    rows=[]
    backgrounds=((40,40,40),(240,240,240))
    for angle in (15,30,45,60):
        straight=[];premul=[]
        for img in (a,b):
            clip=ImageClip(img).with_duration(1).with_mask(ImageClip(alpha,is_mask=True).with_duration(1))
            rot=clip.with_effects([vfx.Rotate(angle,resample="bilinear",expand=False)])
            for bg in backgrounds:
                straight.append(CompositeVideoClip([ColorClip((w,h),color=bg,duration=1),rot]).get_frame(0).tobytes())
            warp=lambda v:vfx.Rotate(angle).rotate_frame(v,angle,cv2.INTER_LINEAR,False,None,None,None)
            ma=warp(alpha)
            weighted=warp(img.astype(np.float32)*alpha[...,None])
            if np.any((ma<0)|(ma>1)) or np.any(weighted<0) or np.any(weighted>255*ma[...,None]+1e-4):
                raise ValueError("linear interpolation left premultiplied range")
            for bg in backgrounds:
                frame=np.rint(weighted+np.array(bg,dtype=np.float32)*(1-ma[...,None]))
                if np.any((frame<0)|(frame>255)):raise ValueError("output outside RGB8")
                premul.append(frame.astype(np.uint8).tobytes())
        for i,bg in enumerate(backgrounds):
            plan={"source_size":[w,h],"output_size":[w,h],"background":list(bg)}
            for mode,frames in (("straight_moviepy",straight),("premultiplied_linear_control",premul)):
                r=review(plan,sa,sb,frames[i],frames[i+2])
                if r["matched"]!=(mode=="premultiplied_linear_control"):
                    raise ValueError("invariance result changed")
                rows.append({"angle":angle,"background":bg[0],"mode":mode,**r})
    # Independent half-pixel interpolation: one opaque RGB200 and one
    # transparent pixel, background RGB100 -> midpoint 150.
    mat=np.array([[1,0,.5],[0,1,0]],dtype=np.float32)
    ma=cv2.warpAffine(np.array([[1.,0.]],dtype=np.float32),mat,(2,1),flags=cv2.INTER_LINEAR)
    pm=cv2.warpAffine(np.array([[200.,0.]],dtype=np.float32),mat,(2,1),flags=cv2.INTER_LINEAR)
    midpoint=float(pm[0,1]+100*(1-ma[0,1]))
    if midpoint!=150:raise ValueError("independent half-pixel control")
    return {"source_commit":COMMIT,"opencv":cv2.__version__,"numpy":np.__version__,
            "half_pixel_analytic_value":150,"half_pixel_actual_value":midpoint,"rows":rows}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("upstream",type=Path)
    print(json.dumps(run(p.parse_args().upstream),sort_keys=True,indent=2))
