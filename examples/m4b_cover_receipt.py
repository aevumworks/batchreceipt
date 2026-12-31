"""Check the single attached cover of a trusted local MP4 audiobook against an approved PNG."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

MAX_FILE=512*1024*1024
MAX_PIXELS=16*1024*1024

def run(args):
    return subprocess.run(args,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20).stdout

def inspect(path,media):
    if not path.is_file() or path.stat().st_size>MAX_FILE:
        raise ValueError("bounded local file required")
    fmt="mov" if media else "png_pipe"
    probe_raw=run(["ffprobe","-v","error","-protocol_whitelist","file","-f",fmt,
        "-show_entries","stream=index,codec_type,width,height:stream_disposition=attached_pic","-of","json","-i",str(path)])
    if len(probe_raw)>4*1024*1024:raise ValueError("probe output cap")
    probe=json.loads(probe_raw)
    streams=[s for s in probe["streams"] if s.get("codec_type")=="video"]
    if media:
        streams=[s for s in streams if s.get("disposition",{}).get("attached_pic")==1]
    if len(streams)!=1:
        return {"count":len(streams)}
    s=streams[0];w,h=s["width"],s["height"]
    if type(w) is not int or type(h) is not int or not 0<w*h<=MAX_PIXELS or w<=0 or h<=0:
        raise ValueError("pixel budget")
    raw=run(["ffmpeg","-nostdin","-v","error","-protocol_whitelist","file","-f",fmt,"-noautorotate","-i",str(path),"-map",f"0:{s['index']}",
             "-frames:v","1","-pix_fmt","rgba","-f","rawvideo","-"])
    if len(raw)!=w*h*4:raise ValueError("decoded dimensions mismatch")
    return {"count":1,"width":w,"height":h,"rgba_sha256":hashlib.sha256(raw).hexdigest()}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("media",type=Path)
    p.add_argument("--require-approved-sha256",required=True)
    a=p.parse_args(argv)
    try:
        ref=a.approved.resolve(strict=True);media=a.media.resolve(strict=True)
        if ref.suffix.lower()!=".png" or media.suffix.lower() not in (".mp4",".m4b",".m4a"):
            raise ValueError("expected PNG and MPEG4")
        if not ref.is_file() or ref.stat().st_size>32*1024*1024:raise ValueError("approval size")
        if hashlib.sha256(ref.read_bytes()).hexdigest()!=a.require_approved_sha256:raise ValueError("approval pin")
        expected=inspect(ref,False);actual=inspect(media,True)
        if expected.get("count")!=1:raise ValueError("invalid approved PNG")
        result={"expected":expected,"actual":actual,"matched":expected==actual}
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        print(json.dumps({"status":"unavailable","reason":type(exc).__name__}))
        return 2
    print(json.dumps(result,sort_keys=True));return 0 if result["matched"] else 1

if __name__=="__main__":raise SystemExit(main())
