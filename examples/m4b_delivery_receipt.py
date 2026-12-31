"""Verify a trusted local MPEG-4 audiobook against an independently approved contract."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess

from examples.m4b_chapter_receipt import actual, plan, review, MAX_BYTES
from examples.m4b_cover_receipt import inspect

SHA=re.compile(r"[0-9a-f]{64}\Z")

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    return h.hexdigest()

def media_path(path):
    path=path.resolve(strict=True)
    if path.suffix.lower() not in (".m4b",".m4a",".mp4") or not path.is_file() or path.stat().st_size>MAX_BYTES:
        raise ValueError("bounded trusted local MPEG-4 required")
    return path

def probe(path,*args):
    raw=subprocess.check_output(["ffprobe","-v","error","-protocol_whitelist","file","-f","mov",
        *args,"-of","json","-i",str(path)],stderr=subprocess.PIPE,timeout=20)
    if len(raw)>4*1024*1024:raise ValueError("probe budget")
    return json.loads(raw)

def audio(path):
    rows=probe(path,"-show_entries","stream=index,codec_type,sample_rate,channels")["streams"]
    found=[s for s in rows if s.get("codec_type")=="audio"]
    if len(found)!=1:return {"count":len(found)}
    s=found[0];rate=int(s["sample_rate"]);channels=s["channels"]
    if not 0<rate<=384000 or type(channels) is not int or not 0<channels<=32:raise ValueError("audio format")
    raw=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-protocol_whitelist","file","-f","mov",
        "-i",str(path),"-map",f"0:{s['index']}","-c:a","pcm_s16le","-f","hash","-hash","sha256","-"],
        stderr=subprocess.PIPE,timeout=30).decode("ascii").strip()
    if not raw.startswith("SHA256=") or not SHA.fullmatch(raw[7:]):raise ValueError("audio hash")
    return {"count":1,"sample_rate":rate,"channels":channels,"pcm_s16le_sha256":raw[7:]}

def check_contract(c):
    if type(c) is not dict or set(c)!={"audio","chapters","cover"}:raise ValueError("all three axes required")
    a,b=c["audio"],c["cover"]
    if type(a) is not dict or set(a)!={"count","sample_rate","channels","pcm_s16le_sha256"} or type(b) is not dict or set(b)!={"count","width","height","rgba_sha256"}:
        raise ValueError("explicit media contract required")
    if any(type(x) is not int for x in (a["count"],a["sample_rate"],a["channels"],b["count"],b["width"],b["height"])):
        raise ValueError("integer formats required")
    if a["count"]!=1 or b["count"]!=1 or not 0<a["sample_rate"]<=384000 or not 0<a["channels"]<=32 or b["width"]<=0 or b["height"]<=0 or b["width"]*b["height"]>16*1024*1024:
        raise ValueError("bounded media format")
    if not all(type(x) is str and SHA.fullmatch(x) for x in (a["pcm_s16le_sha256"],b["rgba_sha256"])):raise ValueError("hash required")
    plan(c["chapters"])

def capture(path):
    chapters=[]
    for title,start,end in actual(probe(path,"-show_chapters")):
        start*=1000000;end*=1000000
        if start.denominator!=1 or end.denominator!=1:raise ValueError("approved times must be integral microseconds")
        chapters.append({"title":title,"start_us":int(start),"end_us":int(end)})
    c={"audio":audio(path),"cover":inspect(path,True),"chapters":chapters}
    check_contract(c)
    return c

def verify(path,c):
    check_contract(c)
    a,b=audio(path),inspect(path,True)
    chapters=review(c["chapters"],probe(path,"-show_chapters"))
    axes={"audio":a==c["audio"],"cover":b==c["cover"],"chapters":chapters["matched"]}
    return {"matched":all(axes.values()),"axes":axes,"audio":a,"cover":b,"chapters":chapters}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_subparsers(dest="mode",required=True)
    c=modes.add_parser("capture",help="derive a contract from an independently approved source")
    c.add_argument("source",type=Path);c.add_argument("--require-source-sha256",required=True)
    v=modes.add_parser("verify");v.add_argument("contract",type=Path);v.add_argument("delivered",type=Path)
    v.add_argument("--require-contract-sha256",required=True)
    a=p.parse_args(argv)
    try:
        if a.mode=="capture":
            path=media_path(a.source)
            if digest(path)!=a.require_source_sha256:raise ValueError("source pin")
            result=capture(path)
            if digest(path)!=a.require_source_sha256:raise ValueError("source changed")
            status=0
        else:
            with a.contract.open("rb") as f:raw=f.read(4*1024*1024+1)
            if len(raw)>4*1024*1024 or hashlib.sha256(raw).hexdigest()!=a.require_contract_sha256:raise ValueError("contract pin")
            result=verify(media_path(a.delivered),json.loads(raw))
            status=0 if result["matched"] else 1
    except (OSError,ValueError,KeyError,TypeError,AttributeError,subprocess.SubprocessError) as exc:
        print(json.dumps({"status":"unavailable","reason":type(exc).__name__}));return 2
    print(json.dumps(result,sort_keys=True));return status
if __name__=="__main__":raise SystemExit(main())
