"""Compare independently approved decoded video/audio stream identities."""
import hashlib, json, subprocess

from pathlib import Path
from threading import Event, Timer

CHUNK=65536
def bounded_output(command, limit, seconds, *, collect=False):
    """Hash an owned child's stdout without keeping the decoded stream.
    Read at most limit+1 bytes; refuse on timeout, nonzero or empty output.
    This bounds Python's capture, not the decoder's internal allocations.
    """
    if type(limit) is not int or not 1<=limit<=8*1024**3 or not 0<seconds<=300:
        raise ValueError("explicit byte/time budget")
    if collect and limit>1024*1024:raise ValueError("metadata collection budget")
    proc=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    timed_out=Event()
    def stop():
        if proc.poll() is None:
            timed_out.set()
            try:proc.kill()
            except ProcessLookupError:pass
    timer=Timer(seconds,stop);timer.daemon=True;timer.start()
    h=hashlib.sha256();count=0;ret=bytearray()
    try:
        while True:
            chunk=proc.stdout.read(min(CHUNK,limit-count+1))
            if not chunk:break
            count+=len(chunk)
            if count>limit:raise ValueError("decoded byte budget exceeded")
            h.update(chunk)
            if collect:ret.extend(chunk)
        status=proc.wait()
        if timed_out.is_set():raise ValueError("decoder deadline")
        if status or not count:raise ValueError("decoder output unavailable")
        return {"bytes":count,"sha256":h.hexdigest(),"data":bytes(ret) if collect else None}
    finally:
        timer.cancel()
        if proc.poll() is None:proc.kill()
        proc.wait()
        proc.stdout.close()


def capture(path, *, max_decoded_bytes=64*1024*1024, seconds=30):
    # Explicit existing local Matroska file, immutable for the duration.
    path=Path(path).resolve(strict=True)
    if not path.is_file() or path.suffix.lower()!=".mkv":raise ValueError("local Matroska fixture required")
    before=path.stat()
    if not 1<=before.st_size<=128*1024*1024:raise ValueError("input size budget")
    flags=["-protocol_whitelist","file,pipe","-f","matroska","-i",str(path)]
    raw=bounded_output(["ffprobe","-v","error",*flags,"-show_streams","-of","json"],1024*1024,seconds,collect=True)
    streams=json.loads(raw["data"])["streams"]
    if len(streams)!=2 or sorted(x["codec_type"] for x in streams)!=["audio","video"]:
        raise ValueError("exact one video and audio required")
    video=next(s for s in streams if s["codec_type"]=="video")
    audio=next(s for s in streams if s["codec_type"]=="audio")
    width,height=video["width"],video["height"]
    rate,channels=int(audio["sample_rate"]),audio["channels"]
    if not (1<=width<=4096 and 1<=height<=4096 and 1<=channels<=2 and 1<=rate<=48000):
        raise ValueError("unsupported media dimensions")
    # Retain exact geometry and bytes, no frame-rate or sample-rate conversion.
    def decode(selector,opts):
        return bounded_output(["ffmpeg","-v","error","-xerror","-nostdin",*flags,"-map",selector,*opts,"-"],max_decoded_bytes,seconds)
    v=decode("0:v:0",["-fps_mode","passthrough","-pix_fmt","rgb24","-f","rawvideo"])
    a=decode("0:a:0",["-c:a","pcm_s16le","-f","s16le"])
    if v["bytes"]%(width*height*3) or a["bytes"]%(2*channels):raise ValueError("incomplete decoded unit")
    after=path.stat()
    if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):
        raise ValueError("source changed during capture")
    return {"video":{"width":width,"height":height,"frames":v["bytes"]//(width*height*3),"sha256":v["sha256"]},
            "audio":{"rate":rate,"channels":channels,"samples":a["bytes"]//(2*channels),"sha256":a["sha256"]}}

def review(approved_video,approved_audio,observed):
    video_ok=observed["video"]==approved_video
    audio_ok=observed["audio"]==approved_audio
    return {"matched":video_ok and audio_ok,"video_matches":video_ok,"audio_matches":audio_ok}


def approved_plan(raw,pin):
    if type(raw) is not bytes or not 1<=len(raw)<=8192 or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("approved plan digest")
    def unique(items):
        out={}
        for k,v in items:
            if k in out:raise ValueError("duplicate JSON key")
            out[k]=v
        return out
    def invalid(_):raise ValueError("nonfinite JSON")
    plan=json.loads(raw.decode("utf8"),object_pairs_hook=unique,parse_constant=invalid)
    if type(plan) is not dict or set(plan)!={"video","audio"}:raise ValueError("expected selected stream identities")
    for kind,keys in (("video",{"width","height","frames"}),("audio",{"rate","channels","samples"})):
        cell=plan[kind]
        if type(cell) is not dict or set(cell)!=keys|{"sha256"}:raise ValueError("stream fields")
        if any(type(cell[k]) is not int or not 1<=cell[k]<=8*1024**3 for k in keys):
            raise ValueError("stream counts")
        sha=cell["sha256"]
        if type(sha) is not str or len(sha)!=64 or any(c not in "0123456789abcdef" for c in sha):
            raise ValueError("stream digest")
    return plan

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("media",type=Path)
    p.add_argument("--approved",type=Path,required=True)
    p.add_argument("--require-plan-sha256",required=True)
    p.add_argument("--max-decoded-bytes",type=int,default=64*1024*1024)
    p.add_argument("--seconds",type=float,default=30)
    a=p.parse_args()
    try:
        with a.approved.open("rb") as f:raw=f.read(8193)
        plan=approved_plan(raw,a.require_plan_sha256)
        received=capture(a.media,max_decoded_bytes=a.max_decoded_bytes,seconds=a.seconds)
        r=review(plan["video"],plan["audio"],received)
    except (OSError,ValueError,TypeError,KeyError,OverflowError,RecursionError,subprocess.SubprocessError):
        p.exit(2,"mux identity evidence unavailable\n")
    print(json.dumps(r|{"plan_sha256":a.require_plan_sha256,"observed":received},sort_keys=True))
    return int(not r["matched"])

if __name__=="__main__":
    raise SystemExit(main())
