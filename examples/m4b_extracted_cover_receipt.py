"""Compare a unique embedded cover and a separately extracted JPEG/PNG."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
from examples.m4b_cover_receipt import inspect,run,MAX_PIXELS

def image_pixels(path):
    suffix=path.suffix.lower()
    fmt={".png":"png_pipe",".jpg":"jpeg_pipe",".jpeg":"jpeg_pipe"}.get(suffix)
    if fmt is None or not path.is_file() or path.stat().st_size>32*1024*1024:
        raise ValueError("bounded local PNG or JPEG required")
    p=run(["ffprobe","-v","error","-protocol_whitelist","file","-f",fmt,
           "-show_entries","stream=index,width,height,codec_type","-of","json","-i",str(path)])
    if len(p)>4*1024*1024:raise ValueError("probe output cap")
    streams=[s for s in json.loads(p)["streams"] if s.get("codec_type")=="video"]
    if len(streams)!=1:raise ValueError("one image stream required")
    s=streams[0];w,h=s["width"],s["height"]
    if type(w) is not int or type(h) is not int or w<=0 or h<=0 or w*h>MAX_PIXELS:
        raise ValueError("image dimensions unavailable or exceed pixel budget")
    raw=run(["ffmpeg","-nostdin","-v","error","-protocol_whitelist","file","-f",fmt,
             "-noautorotate","-i",str(path),"-map",f"0:{s['index']}","-frames:v","1",
             "-pix_fmt","rgba","-f","rawvideo","-"])
    if len(raw)!=w*h*4:raise ValueError("decoded extent mismatch")
    return (w,h,raw)

def compare(expected,actual,mean_limit,max_limit):
    if type(mean_limit) is not Fraction or not 0<=mean_limit<=255 or type(max_limit) is not int or not 0<=max_limit<=255:
        raise ValueError("explicit valid channel error limits required")
    for w,h,raw in (expected,actual):
        if type(w) is not int or type(h) is not int or w<=0 or h<=0 or w*h>MAX_PIXELS or type(raw) is not bytes or len(raw)!=w*h*4:
            raise ValueError("invalid decoded extent")
    ex=expected[:2];ac=actual[:2]
    if ex!=ac:
        return {"expected_dimensions":list(ex),"actual_dimensions":list(ac),"matches":False,"mean_abs_channel_error":None,"max_abs_channel_error":None}
    total=largest=0
    for x,y in zip(expected[2],actual[2]):
        error=abs(x-y);total+=error;largest=max(largest,error)
    mean=Fraction(total,len(expected[2]))
    return {"expected_dimensions":list(ex),"actual_dimensions":list(ac),"matches":mean<=mean_limit and largest<=max_limit,
            "mean_abs_channel_error":str(mean),"max_abs_channel_error":largest}

def review(reference,media,extracted,pin,mean_limit,max_limit):
    reference=Path(reference);media=Path(media);extracted=Path(extracted)
    if reference.suffix.lower()!=".png" or media.suffix.lower() not in (".m4a",".m4b",".mp4"):
        raise ValueError("expected PNG reference and MPEG4 media")
    with reference.open("rb") as f:approved=f.read(32*1024*1024+1)
    if len(approved)>32*1024*1024 or hashlib.sha256(approved).hexdigest()!=pin:
        raise ValueError("approved PNG digest mismatch")
    expected=image_pixels(reference)
    attachment=inspect(media,True)
    strict_expected={"count":1,"width":expected[0],"height":expected[1],"rgba_sha256":hashlib.sha256(expected[2]).hexdigest()}
    embedded=attachment==strict_expected
    selected=compare(expected,image_pixels(extracted),mean_limit,max_limit)
    return {"matched":embedded and selected["matches"],"embedded_matches":embedded,"embedded":attachment,
            "extracted":selected,"max_mean_error":str(mean_limit),"max_channel_error":max_limit}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("media",type=Path);p.add_argument("extracted",type=Path)
    p.add_argument("--require-approved-sha256",required=True)
    p.add_argument("--max-mean-error",default="0");p.add_argument("--max-channel-error",type=int,default=0)
    a=p.parse_args()
    try:
        if len(a.max_mean_error)>32:raise ValueError("bounded threshold")
        r=review(a.approved,a.media,a.extracted,a.require_approved_sha256,Fraction(a.max_mean_error),a.max_channel_error)
    except (OSError,ValueError,ZeroDivisionError,TypeError,KeyError,subprocess.SubprocessError,OverflowError):
        print(json.dumps({"status":"unavailable"}));return 2
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
