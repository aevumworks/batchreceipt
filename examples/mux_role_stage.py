"""Copy a bounded local approved MKV into a new file, preserving observed track roles."""
import argparse,hashlib,json,os,subprocess,tempfile
from pathlib import Path
from examples.mux_track_roles_receipt import capture,index,review
from examples.mux_stream_identity_receipt import bounded_output

def file_digest(path):
    if not path.is_file() or not 1<=path.stat().st_size<=64*1024*1024:raise ValueError("file budget")
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(65536),b""):h.update(chunk)
    return h.hexdigest()

def generate(source,plan,destination,source_pin,order=None):
    source=Path(source).resolve(strict=True)
    dest=Path(destination)
    if dest.suffix.lower()!=".mkv" or source.suffix.lower()!=".mkv":raise ValueError("local MKV required")
    if os.path.lexists(dest):raise ValueError("destination exists")
    if file_digest(source)!=source_pin:raise ValueError("source digest")
    observed=capture(source)
    if not review(plan,observed)["accepted"]:raise ValueError("source contract mismatch")
    n=len(observed)
    if order is None:order=list(range(n))
    if type(order) is not list or any(type(i) is not int for i in order) or sorted(order)!=list(range(n)):
        raise ValueError("complete track permutation required")
    flags=["-protocol_whitelist","file,pipe","-f","matroska","-i",str(source)]
    probe=bounded_output(["ffprobe","-v","error",*flags,"-show_streams","-of","json"],1024*1024,20,collect=True)
    streams=json.loads(probe["data"])["streams"]
    if [s["index"] for s in streams]!=list(range(n)):raise ValueError("noncanonical input stream indices")
    # Restrict scope rather than silently removing role flags not covered by acceptance.
    if any(v for s in streams for k,v in s["disposition"].items() if k not in ("default","forced")):
        raise ValueError("unsupported disposition")
    # Use a private temporary directory on the destination filesystem.
    with tempfile.TemporaryDirectory(prefix=".mux-role-",dir=dest.parent) as tmp:
        staged=Path(tmp)/"staged.mkv"
        command=["ffmpeg","-v","error","-xerror","-nostdin","-n",*flags]
        for i in order:command.extend(["-map",f"0:{i}"])
        command.extend(["-c","copy"])
        for j,i in enumerate(order):
            r=observed[i];d="+".join(k for k in ("default","forced") if r[k]) or "0"
            command.extend([f"-disposition:{j}",d])
        command.extend(["-f","matroska",str(staged)])
        subprocess.run(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=60,check=True)
        delivered=capture(staged)
        result=review(plan,delivered)
        if not result["accepted"] or delivered!=[observed[i] for i in order]:
            raise ValueError("staged receipt or requested order mismatch")
        if file_digest(source)!=source_pin:raise ValueError("source drift")
        # Exclusive publication; fail rather than replace an existing destination.
        os.link(staged,dest)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);p.add_argument("plan",type=Path);p.add_argument("destination",type=Path)
    p.add_argument("--source-sha256",required=True);p.add_argument("--plan-sha256",required=True);p.add_argument("--order",type=int,nargs="+")
    a=p.parse_args()
    def unique(items):
        d={}
        for k,v in items:
            if k in d:raise ValueError("duplicate JSON key")
            d[k]=v
        return d
    try:
        with a.plan.open("rb") as f:b=f.read(65537)
        if len(b)>65536 or hashlib.sha256(b).hexdigest()!=a.plan_sha256:raise ValueError("wrong plan pin")
        result=generate(a.source,json.loads(b,object_pairs_hook=unique),a.destination,a.source_sha256,a.order)
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        print(json.dumps({"accepted":False,"error":"unavailable or rejected staged delivery"}));return 2
    print(json.dumps(result));return 0
if __name__=="__main__":raise SystemExit(main())
