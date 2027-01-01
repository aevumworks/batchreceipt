"""Review actual JPEG/PNG/WebP image format against explicitly named files' suffixes."""
import argparse,hashlib,io,json,struct
from pathlib import Path
MAX_BYTES=64*1024*1024
MAX_PIXELS=16_000_000
SUFFIX={".jpg":"JPEG",".jpeg":"JPEG",".jpe":"JPEG",".png":"PNG",".webp":"WEBP"}

def signature(raw):
    if raw.startswith(b"\xff\xd8\xff"):return "JPEG"
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):return "PNG"
    if len(raw)>=20 and raw[:4]==b"RIFF" and raw[8:12]==b"WEBP":
        length=struct.unpack_from("<I",raw,4)[0];chunk=struct.unpack_from("<I",raw,16)[0]
        if length+8==len(raw) and raw[12:16] in (b"VP8 ",b"VP8L",b"VP8X") and chunk>0 and 20+chunk+(chunk%2)<=len(raw):
            return "WEBP"
    return None

def review(raw,suffix,decode=True):
    known=signature(raw);declared=SUFFIX.get(suffix.lower())
    result={"declared":declared,"signature":known,"sha256":hashlib.sha256(raw).hexdigest(),
            "decoded":False,"signature_mismatch":bool(known and declared and known!=declared),"status":"unavailable"}
    if not known or not declared:return result
    if decode:
        try:
            from PIL import Image
            with Image.open(io.BytesIO(raw),formats=["JPEG","PNG","WEBP"]) as im:
                if im.format!=known or im.width*im.height>MAX_PIXELS or getattr(im,"n_frames",1)!=1:return result
                im.load()
                result.update(decoded=True,dimensions=list(im.size))
        except Exception:return result
    result["status"]="pass" if known==declared else "review"
    return result

def batch(paths,decode=True):
    if not 1<=len(paths)<=32:raise ValueError("1 to 32 explicit files")
    rows=[]
    for index,path in enumerate(paths,1):
        p=Path(path)
        try:
            with p.open("rb") as f:raw=f.read(MAX_BYTES+1)
            if len(raw)>MAX_BYTES:raise ValueError("file budget")
            r=review(raw,p.suffix,decode=decode)
        except (ValueError,OSError):r={"status":"unavailable","declared":SUFFIX.get(p.suffix.lower())}
        rows.append({"index":index,**r})
    statuses=[x["status"] for x in rows]
    return {"outcome":"unavailable" if "unavailable" in statuses else "review" if "review" in statuses else "pass",
            "known_mismatch":any(x.get("signature_mismatch",False) for x in rows),"decode_required":decode,"files":rows}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("files",nargs="+");p.add_argument("--signature-only",action="store_true");a=p.parse_args()
    try:r=batch(a.files,decode=not a.signature_only)
    except ValueError:p.exit(2,"Image format evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return {"pass":0,"review":1,"unavailable":2}[r["outcome"]]
if __name__=="__main__":raise SystemExit(main())
