"""Actual OIIO PNG round trips with invented RGB16 pixels and cLLI declarations."""
import json,struct,tempfile,zlib
from pathlib import Path
import OpenImageIO as oiio
from .png_hdr_receipt import review,SIGNATURE

def chunk(kind,data):
    return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)

def source(w,h,values):
    pixels=b"".join(b"\0"+struct.pack(">"+str(w*3)+"H",*[((y*w*3+i)*9731+17)%65536 for i in range(w*3)]) for y in range(h))
    raw=SIGNATURE+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,16,2,0,0,0))+chunk(b"cICP",bytes([9,16,0,1]))
    if values is not None:raw+=chunk(b"cLLI",struct.pack(">II",*values))
    return raw+chunk(b"IDAT",zlib.compress(pixels))+chunk(b"IEND",b"")

def run():
    rows=[]
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)
        for w,h in ((4,1),(3,3)):
            for values in (None,(0,0),(10000000,4000000),(10000001,4000003),(0,4000000)):
                a=p/"a.png";b=p/"b.png";a.write_bytes(source(w,h,values))
                buf=oiio.ImageBuf(str(a))
                if not buf.write(str(b),oiio.UINT16):raise RuntimeError(buf.geterror())
                rows.append(review(a.read_bytes(),b.read_bytes()))
    return {"oiio":oiio.VERSION_STRING,"rows":rows}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,separators=(",",":")))
