"""Screen an explicitly approved opaque photo and delivered thumbnail for black collapse."""
import argparse
import hashlib
import io
import json
from pathlib import Path
try:
    from PIL import Image
except ImportError:
    Image=None

MAX_BYTES=64*1024*1024
MAX_PIXELS=16_000_000
TILE_WIDTH=4096
TILE_HEIGHT=128

def read(path):
    with Path(path).open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("file budget")
    return raw

def signal(raw):
    if Image is None:raise ValueError("Pillow unavailable")
    with Image.open(io.BytesIO(raw)) as image:
        if image.mode not in ("L","RGB","RGBA") or image.width*image.height>MAX_PIXELS or getattr(image,"n_frames",1)!=1:
            raise ValueError("bounded single opaque L/RGB/RGBA only")
        if image.mode in ("L","RGB") and "transparency" in image.info:
            raise ValueError("declared transparency unsupported")
        # Grayscale is already the max-channel image. Color processing uses
        # bounded tiles rather than allocating several full-image copies.
        if image.mode=="L":
            hist=image.histogram()
        else:
            from PIL import ImageChops
            hist=[0]*256
            for y in range(0,image.height,TILE_HEIGHT):
                for x in range(0,image.width,TILE_WIDTH):
                    tile=image.crop((x,y,min(x+TILE_WIDTH,image.width),min(y+TILE_HEIGHT,image.height)))
                    if tile.mode=="RGBA" and tile.getchannel("A").getextrema()!=(255,255):
                        raise ValueError("opaque images only")
                    r,g,b=tile.convert("RGB").split()
                    counts=ImageChops.lighter(ImageChops.lighter(r,g),b).histogram()
                    hist=[a+b for a,b in zip(hist,counts)]
        return {"dimensions":[image.width,image.height],"pixels":sum(hist),
                "above_32":sum(hist[33:]),"max_channel":max(i for i,v in enumerate(hist) if v)}

def review(source,preview,pin):
    if hashlib.sha256(source).hexdigest()!=pin:raise ValueError("source pin")
    a,b=signal(source),signal(preview)
    # Explicit conservative policy: >=25% visible signal vs uniformly near-black output.
    substantial=a["above_32"]*4>=a["pixels"]
    near_black=b["max_channel"]<=2
    outcome="review" if substantial and near_black else "not_assessed" if not substantial else "pass"
    return {"outcome":outcome,"source":a,"preview":b,"source_sha256":pin,"preview_sha256":hashlib.sha256(preview).hexdigest()}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("preview");p.add_argument("--require-source-sha256",required=True);a=p.parse_args()
    if Image is None:p.exit(2,"Pillow required for preview evidence\n")
    try:r=review(read(a.source),read(a.preview),a.require_source_sha256)
    except (ValueError,OSError,ImportError,Image.DecompressionBombError):p.exit(2,"Preview signal evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return {"pass":0,"review":1,"not_assessed":2}[r["outcome"]]
if __name__=="__main__":raise SystemExit(main())
