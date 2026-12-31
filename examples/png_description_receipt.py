"""Compare selected PNG Description state and decoded pixels for trusted local RGB8 PNGs."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct
import zlib

MAX_BYTES=16*1024*1024
MAX_PIXELS=8_000_000
SIGNATURE=b"\x89PNG\r\n\x1a\n"

def description(raw):
    """Identify one uncompressed tEXt/iTXt Description, not other metadata."""
    if not raw.startswith(SIGNATURE):raise ValueError("PNG required")
    pos=8; found=[]
    while pos+12<=len(raw):
        size,kind=struct.unpack_from(">I4s",raw,pos)
        end=pos+12+size
        if end>len(raw):raise ValueError("incomplete PNG chunk")
        payload=raw[pos+8:end-4]
        if zlib.crc32(kind+payload)&0xffffffff!=struct.unpack_from(">I",raw,end-4)[0]:
            raise ValueError("chunk checksum mismatch")
        if kind in (b"tEXt",b"iTXt",b"zTXt"):
            key,sep,value=payload.partition(b"\0")
            if key==b"Description":
                if not sep or kind==b"zTXt":raise ValueError("unsupported description encoding")
                if kind==b"tEXt":text=value.decode("latin-1")
                else:
                    if not value.startswith(b"\0\0"):raise ValueError("compressed/unsupported iTXt")
                    parts=value[2:].split(b"\0",2)
                    if len(parts)!=3:raise ValueError("invalid description fields")
                    text=parts[2].decode("utf-8","strict")
                if len(text)>4096 or "\0" in text:raise ValueError("description bound")
                found.append(text)
        pos=end
        if kind==b"IEND":
            if size or pos!=len(raw) or len(found)>1:raise ValueError("unsupported PNG description layout")
            return {"present":bool(found),"value":found[0] if found else None}
    raise ValueError("PNG ending unavailable")

def inspect(path,pin=None):
    from PIL import Image
    with Path(path).open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES or (pin is not None and hashlib.sha256(raw).hexdigest()!=pin):
        raise ValueError("size or approved byte mismatch")
    if len(raw)<33 or raw[:16]!=SIGNATURE+b"\x00\x00\x00\x0dIHDR" or raw[24:26]!=b"\x08\x02":
        raise ValueError("opaque RGB8 PNG required")
    tag=description(raw)
    with Image.open(BytesIO(raw)) as im:
        if im.mode!="RGB" or im.width*im.height>MAX_PIXELS or getattr(im,"n_frames",1)!=1 or "transparency" in im.info:
            raise ValueError("bounded single RGB image required")
        im.load()
        independent={"present":"Description" in im.text,"value":im.text.get("Description")}
        if independent!=tag:raise ValueError("independent reader disagrees")
        return {"description":tag,"size":list(im.size),"pixel_sha256":hashlib.sha256(im.tobytes()).hexdigest()}

def review(approved,delivered,pin,expected):
    a=inspect(approved,pin);b=inspect(delivered)
    pixels=(a["size"],a["pixel_sha256"])==(b["size"],b["pixel_sha256"])
    state={"present":expected is not None,"value":expected}
    return {"pixel_matches":pixels,"expected_description":state,"observed_description":b["description"],
            "description_matches":state==b["description"],"matched":pixels and state==b["description"]}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--require-approved-sha256",required=True)
    z=p.add_mutually_exclusive_group(required=True);z.add_argument("--description");z.add_argument("--expect-absent",action="store_true")
    a=p.parse_args(argv)
    try:d=review(a.source,a.delivered,a.require_approved_sha256,a.description)
    except Exception as exc:
        print(json.dumps({"status":"unavailable","reason":type(exc).__name__}));return 2
    print(json.dumps(d,ensure_ascii=True,sort_keys=True));return 0 if d["matched"] else 1
if __name__=="__main__":raise SystemExit(main())
