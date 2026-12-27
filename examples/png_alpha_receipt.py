"""Compare decoded PNG (or opted-in WebP delivery) RGBA8 and explicit background samples."""
import argparse
import json
from pathlib import Path
import re

MAX_BYTES=32*1024*1024
MAX_PIXELS=1_000_000


def inspect(path, *, allow_webp=False):
    from PIL import Image
    path=Path(path)
    if not path.is_file() or path.stat().st_size>MAX_BYTES:
        raise ValueError("expected a trusted small image")
    with path.open("rb") as stream:
        header=stream.read(29)
        png=(len(header)==29 and header[:16]==b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
             and header[24:26] in (b"\x08\x02",b"\x08\x06"))
        webp=(allow_webp and header[:4]==b"RIFF" and header[8:12]==b"WEBP")
        if not (png or webp):
            raise ValueError("requires truecolor PNG or explicitly permitted WebP")
        expected="PNG" if png else "WEBP"
        stream.seek(0)
        with Image.open(stream) as im:
            if (im.format!=expected or im.mode not in ("RGB","RGBA") or
                im.width*im.height>MAX_PIXELS or getattr(im,"n_frames",1)!=1 or
                "transparency" in im.info or im.getexif().get(274,1)!=1):
                raise ValueError("unsupported image declaration")
            # This deliberately works in decoded channel space, not display color space.
            return im.convert("RGBA"), im.mode=="RGBA"


def compare(approved,received,backgrounds,*,allow_webp=False):
    from PIL import Image
    if (not isinstance(backgrounds,(list,tuple)) or not 1<=len(backgrounds)<=8 or
        any(not isinstance(c,str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",c) for c in backgrounds)
        or len(set(c.lower() for c in backgrounds))!=len(backgrounds)):
        raise ValueError("requires 1..8 distinct explicit #RRGGBB backgrounds")
    a,explicit_a=inspect(approved); b,explicit_b=inspect(received,allow_webp=allow_webp)
    if not explicit_a:
        raise ValueError("approved reference must have an explicit RGBA channel")
    same=a.size==b.size
    def composite(im,color):
        return Image.alpha_composite(Image.new("RGBA",im.size,color),im).convert("RGB").tobytes()
    rows=[]
    for color in backgrounds:
        x,y=composite(a,color),composite(b,color)
        count=sum(x[i:i+3]!=y[i:i+3] for i in range(0,len(x),3)) if same else None
        rows.append({"background":color.lower(),"matches":same and count==0,"changed_pixels":count})
    return {"scope":"decoded_rgba8_and_pillow_sample_space_composites",
            "dimensions_match":same,"received_explicit_alpha":explicit_b,
            "rgba_matches":same and a.tobytes()==b.tobytes(),
            "alpha_matches":same and a.getchannel("A").tobytes()==b.getchannel("A").tobytes(),
            "backgrounds":rows}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("received",type=Path)
    p.add_argument("--background",action="append",required=True)
    p.add_argument("--require",choices=("rgba","alpha","backgrounds"),required=True)
    p.add_argument("--allow-webp",action="store_true",help="allow a single-frame RGB/RGBA WebP delivery; not a bitstream losslessness check")
    a=p.parse_args(argv)
    try:
        from PIL import Image
    except ImportError:p.exit(2,"Pillow unavailable\n")
    try:result=compare(a.approved,a.received,a.background,allow_webp=a.allow_webp)
    except (OSError,ValueError,TypeError,Image.DecompressionBombError) as e:
        p.exit(2,f"review unavailable: {type(e).__name__}\n")
    matched=(all(row["matches"] for row in result["backgrounds"]) if a.require=="backgrounds"
             else result[a.require+"_matches"])
    print(json.dumps({**result,"required":a.require,"matched":matched},sort_keys=True))
    return int(not matched)


if __name__=="__main__":raise SystemExit(main())
