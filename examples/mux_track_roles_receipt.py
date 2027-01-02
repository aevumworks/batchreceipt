"""Bind locally decoded Matroska tracks to their language, title and disposition."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from examples.mux_stream_identity_receipt import bounded_output

def capture(path):
    path=Path(path).resolve(strict=True)
    if not path.is_file() or path.suffix.lower()!=".mkv":raise ValueError("local MKV required")
    before=path.stat()
    if not 1<=before.st_size<=64*1024*1024:raise ValueError("file budget")
    flags=["-protocol_whitelist","file,pipe","-f","matroska","-i",str(path)]
    raw=bounded_output(["ffprobe","-v","error",*flags,"-show_streams","-of","json"],1024*1024,20,collect=True)
    streams=json.loads(raw["data"])["streams"]
    if not 1<=len(streams)<=8:raise ValueError("track budget")
    tracks=[]
    for s in streams:
        kind=s["codec_type"];index=s["index"];codec=s["codec_name"]
        if (kind,codec)==("video","ffv1"):
            width,height=s["width"],s["height"]
            if not 1<=width<=2048 or not 1<=height<=2048:raise ValueError("video shape")
            opts=["-fps_mode","passthrough","-pix_fmt","rgb24","-f","rawvideo"];shape=[width,height]
        elif (kind,codec)==("audio","pcm_s16le"):
            rate,channels=int(s["sample_rate"]),s["channels"]
            if not 1<=rate<=48000 or not 1<=channels<=2:raise ValueError("audio shape")
            opts=["-c:a","pcm_s16le","-f","s16le"];shape=[rate,channels]
        elif (kind,codec)==("subtitle","subrip"):
            opts=["-c:s","srt","-f","srt"];shape=[]
        else:raise ValueError("only FFV1, PCM16 and SubRip supported")
        d=bounded_output(["ffmpeg","-v","error","-xerror","-nostdin",*flags,"-map",f"0:{index}",*opts,"-"],32*1024*1024,20)
        tags=s.get("tags",{});disp=s.get("disposition",{})
        tracks.append(dict(kind=kind,shape=shape,bytes=d["bytes"],sha256=d["sha256"],
                           language=tags.get("language"),title=tags.get("title"),default=disp["default"],forced=disp["forced"]))
    after=path.stat()
    if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):raise ValueError("unstable input")
    return tracks

def index(tracks):
    if type(tracks) is not list or not 1<=len(tracks)<=8:raise ValueError("track roster")
    result={}
    for r in tracks:
        if (type(r) is not dict or set(r)!={"kind","shape","bytes","sha256","language","title","default","forced"}
            or r["kind"] not in ("audio","video","subtitle") or type(r["shape"]) is not list
            or len(r["shape"])!=(0 if r["kind"]=="subtitle" else 2)
            or any(type(n) is not int or n<=0 for n in r["shape"])
            or type(r["bytes"]) is not int or r["bytes"]<=0
            or type(r["sha256"]) is not str or len(r["sha256"])!=64 or any(c not in "0123456789abcdef" for c in r["sha256"])
            or any(r[k] is not None and type(r[k]) is not str for k in ("language","title"))
            or any(type(r[k]) is not int or r[k] not in (0,1) for k in ("default","forced"))):raise ValueError("invalid track receipt")
        k=(r["kind"],tuple(r["shape"]),r["bytes"],r["sha256"])
        if k in result:raise ValueError("duplicate decoded track identity: no unique binding")
        result[k]=tuple(r[x] for x in ("language","title","default","forced"))
    return result

def review(plan,observed):
    a=index(plan);b=index(observed);shared=set(a)&set(b)
    changed=sum(a[x]!=b[x] for x in shared)
    return dict(accepted=set(a)==set(b) and not changed,payload_matches=set(a)==set(b),changed_role_bindings=changed,
                missing_tracks=len(set(a)-set(b)),unexpected_tracks=len(set(b)-set(a)))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("media",type=Path);p.add_argument("plan",type=Path);p.add_argument("--sha256",required=True);a=p.parse_args()
    def unique(items):
        d={}
        for k,v in items:
            if k in d:raise ValueError("duplicate JSON key")
            d[k]=v
        return d
    try:
        with a.plan.open("rb") as f:b=f.read(65537)
        if len(b)>65536 or hashlib.sha256(b).hexdigest()!=a.sha256:raise ValueError("plan pin")
        r=review(json.loads(b,object_pairs_hook=unique),capture(a.media))
    except (OSError,ValueError,TypeError,KeyError,OverflowError,subprocess.SubprocessError):
        print(json.dumps({"accepted":False,"error":"invalid or unavailable evidence"}));return 2
    print(json.dumps(r));return int(not r["accepted"])
if __name__=="__main__":raise SystemExit(main())
