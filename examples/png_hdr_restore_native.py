"""Actual RGB16 roundtrip and exact static metadata recovery, no recompression."""
import json,tempfile
from pathlib import Path
import OpenImageIO as oiio
from .png_hdr_native import source
from .png_hdr_receipt import review
from .png_hdr_restore import restore,chunks

def run():
    rows=[]
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)
        for w,h in ((4,1),(3,3)):
            for values in (None,(0,0),(10000000,4000000),(10000001,4000003),(0,4000000)):
                a=p/"a.png";b=p/"b.png";a.write_bytes(source(w,h,values))
                buf=oiio.ImageBuf(str(a))
                if not buf.write(str(b),oiio.UINT16):raise RuntimeError(buf.geterror())
                raw=a.read_bytes();received=b.read_bytes()
                if values is None:
                    try:restore(raw,received)
                    except ValueError:rows.append([w,h,values,"no-approved-clli-refused"])
                    else:raise AssertionError("absent approval")
                    continue
                candidate=restore(raw,received);tag=[(s,e) for s,e,k,_ in chunks(candidate) if k==b"cLLI"]
                assert len(tag)==1
                s,e=tag[0]
                exact=(candidate[:s]+candidate[e:]==received)
                assert exact and review(raw,candidate)["matched"] and restore(raw,candidate)==candidate
                assert a.read_bytes()==raw and b.read_bytes()==received
                rows.append([w,h,values,"restored",exact])
    return {"oiio":oiio.VERSION_STRING,"rows":rows}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,separators=(",",":")))
