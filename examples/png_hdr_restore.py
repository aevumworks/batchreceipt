"""Reattach an explicitly approved missing cLLI record to a sample-identical PNG."""
import argparse,hashlib,json,struct,zlib
from pathlib import Path
from examples.png_hdr_receipt import inspect,read,review

def chunks(raw):
    pos=8
    while pos+12<=len(raw):
        n,k=struct.unpack_from(">I4s",raw,pos)
        end=pos+12+n
        yield pos,end,k,raw[pos+8:end-4]
        pos=end
        if k==b"IEND":break

def preserved_color(raw):
    # Compare other explicit selected color declarations; no interpretation.
    kinds={b"cHRM",b"gAMA",b"iCCP",b"sRGB",b"mDCV",b"sBIT"}
    found={}
    for _,_,k,data in chunks(raw):
        if k in kinds:
            if k in found:raise ValueError("ambiguous color declaration")
            found[k]=data
    return found

def restore(source,received):
    a,b=inspect(source),inspect(received)
    if a["clli_u32"] is None:raise ValueError("approved cLLI required")
    if a["cicp"]!=[9,16,0,1] or b["cicp"]!=a["cicp"]:
        raise ValueError("explicit matching BT.2020 PQ RGB full-range profile required")
    if (a["size"],a["pixel_sha256"])!=(b["size"],b["pixel_sha256"]):
        raise ValueError("decoded source samples changed")
    if preserved_color(source)!=preserved_color(received):
        raise ValueError("other selected color declarations changed")
    if b["clli_u32"] is not None:
        if b["clli_u32"]!=a["clli_u32"]:raise ValueError("existing cLLI conflicts")
        return received
    original=next(source[s:e] for s,e,k,_ in chunks(source) if k==b"cLLI")
    first=next(s for s,_,k,_ in chunks(received) if k==b"IDAT")
    candidate=received[:first]+original+received[first:]
    if not review(source,candidate)["matched"]:
        raise ValueError("candidate mismatch")
    # A byte-level postcondition: only the approved complete cLLI chunk added.
    if candidate[:first]+candidate[first+len(original):]!=received:raise ValueError("other bytes changed")
    return candidate

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("received",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--source-sha256",required=True);p.add_argument("--received-sha256",required=True);a=p.parse_args()
    try:
        source,received=read(a.source),read(a.received)
        if (hashlib.sha256(source).hexdigest(),hashlib.sha256(received).hexdigest())!=(a.source_sha256,a.received_sha256):
            raise ValueError("input pin")
        candidate=restore(source,received)
        with a.output.open("xb") as f:f.write(candidate)
        actual=read(a.output)
        if actual!=candidate or not review(source,actual)["matched"]:raise ValueError("written output")
        result={"matched":True,"inserted":candidate!=received,"output_sha256":hashlib.sha256(actual).hexdigest()}
    except (OSError,ValueError,struct.error,zlib.error,OverflowError,StopIteration):
        print('{"status":"unavailable"}');return 2
    print(json.dumps(result,sort_keys=True));return 0
if __name__=="__main__":raise SystemExit(main())
