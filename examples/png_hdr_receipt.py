"""Check selected HDR declarations and actual RGB16 samples in bounded PNG files."""
import argparse,hashlib,json,struct,zlib
from pathlib import Path
SIGNATURE=b"\x89PNG\r\n\x1a\n"
MAX_BYTES=16*1024*1024
MAX_PIXELS=1_000_000

def paeth(a,b,c):
    p=a+b-c;da,db,dc=abs(p-a),abs(p-b),abs(p-c)
    return a if da<=db and da<=dc else b if db<=dc else c

def inspect(raw):
    if len(raw)>MAX_BYTES or not raw.startswith(SIGNATURE):raise ValueError("bounded PNG required")
    pos=8;header=None;tags={};idat=[];after_data=False;ended=False
    while pos+12<=len(raw):
        n,kind=struct.unpack_from(">I4s",raw,pos);end=pos+12+n
        if end>len(raw):raise ValueError("chunk length")
        data=raw[pos+8:end-4]
        if zlib.crc32(kind+data)&0xffffffff!=struct.unpack_from(">I",raw,end-4)[0]:raise ValueError("CRC")
        if header is None and kind!=b"IHDR":raise ValueError("IHDR first")
        if kind==b"IHDR":
            if header is not None or n!=13:raise ValueError("IHDR")
            w,h,depth,color,compression,filtering,interlace=struct.unpack(">IIBBBBB",data)
            if not w or not h or w*h>MAX_PIXELS or (depth,color,compression,filtering,interlace)!=(16,2,0,0,0):
                raise ValueError("single noninterlaced RGB16 profile")
            header=(w,h)
        elif kind in (b"cICP",b"cLLI"):
            if kind in tags or idat or n!=(4 if kind==b"cICP" else 8):raise ValueError("HDR declaration layout")
            tags[kind]=data
        elif kind==b"IDAT":
            if after_data:raise ValueError("noncontiguous IDAT")
            idat.append(data)
        elif kind==b"IEND":
            if n or end!=len(raw):raise ValueError("IEND")
            ended=True;break
        elif kind in (b"tRNS",b"acTL",b"fcTL",b"fdAT") or (kind[0]&32==0 and kind!=b"PLTE"):
            raise ValueError("unsupported layout")
        if idat and kind!=b"IDAT":after_data=True
        pos=end
    if not ended or not idat:raise ValueError("incomplete PNG")
    w,h=header;stride=w*6;expected=(stride+1)*h
    dec=zlib.decompressobj();scan=dec.decompress(b"".join(idat),expected+1)
    if len(scan)!=expected or not dec.eof or dec.unconsumed_tail or dec.unused_data:raise ValueError("scanline extent")
    previous=bytearray(stride);digest=hashlib.sha256()
    for y in range(h):
        start=y*(stride+1);mode=scan[start]
        if mode>4:raise ValueError("filter")
        row=bytearray(scan[start+1:start+1+stride])
        for i in range(stride):
            a=row[i-6] if i>=6 else 0;b=previous[i];c=previous[i-6] if i>=6 else 0
            correction=(0 if mode==0 else a if mode==1 else b if mode==2 else (a+b)//2 if mode==3 else paeth(a,b,c))
            row[i]=(row[i]+correction)&255
        digest.update(row);previous=row
    return {"size":[w,h],"pixel_sha256":digest.hexdigest(),
            "cicp":list(tags[b"cICP"]) if b"cICP" in tags else None,
            "clli_u32":list(struct.unpack(">II",tags[b"cLLI"])) if b"cLLI" in tags else None}

def read(path):
    with path.open("rb") as f:data=f.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:raise ValueError("file limit")
    return data

def review(source,delivered):
    a=inspect(source);b=inspect(delivered)
    pixels=(a["size"],a["pixel_sha256"])==(b["size"],b["pixel_sha256"])
    cicp=a["cicp"]==b["cicp"];clli=a["clli_u32"]==b["clli_u32"]
    return {"matched":pixels and cicp and clli,"pixel_matches":pixels,"cicp_matches":cicp,"clli_matches":clli,"source":a,"delivered":b}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("delivered",type=Path);p.add_argument("--source-sha256",required=True);a=p.parse_args()
    try:
        raw=read(a.source)
        if hashlib.sha256(raw).hexdigest()!=a.source_sha256:raise ValueError("source pin")
        result=review(raw,read(a.delivered))
    except (OSError,ValueError,struct.error,zlib.error,OverflowError):
        print('{"status":"unavailable"}');return 2
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])
if __name__=="__main__":raise SystemExit(main())
