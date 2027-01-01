"""Read selected PNG screenshot caption declarations without decoding pixels."""
import argparse,hashlib,json
from pathlib import Path
import xml.etree.ElementTree as ET
from examples.exif_transform_labels import png_exif_payload
from examples.tiff_page_metadata_receipt import TIFF
from examples.png_xmp_receipt import raw_xmp,metadata,RDF,LANG,MAX_BYTES

EXIF="{http://ns.adobe.com/exif/1.0/}"
FIELDS=("image_description","exif_user_comment","xmp_description","xmp_user_comment")

def decode_comment(raw):
    if len(raw)>4096:raise ValueError("UserComment byte budget")
    if raw.startswith(b"ASCII\0\0\0"):
        value=raw[8:].rstrip(b"\0").decode("ascii")
    elif raw.startswith(b"UNICODE\0"):
        body=raw[8:]
        if not body.startswith((b"\xff\xfe",b"\xfe\xff")) or len(body)%2:
            raise ValueError("explicit UTF-16 BOM required")
        value=body.decode("utf-16").rstrip("\0")
    else:
        raise ValueError("unsupported UserComment encoding")
    if "\0" in value:raise ValueError("embedded NUL")
    return value

def inspect(raw):
    if len(raw)>MAX_BYTES:raise ValueError("file bound")
    packet=raw_xmp(raw)
    out=dict.fromkeys(FIELDS)
    tags=png_exif_payload(raw)
    if tags is not None:
        t=TIFF(tags);root,following=t.ifd(t.root)
        if following or 37510 in root:raise ValueError("unsupported IFD layout")
        if t.text(root,270)[0]=="present":
            _,n,v,f=root[270];pos=f if n<=4 else v;out["image_description"]=t.data[pos:pos+n-1].decode("ascii")
        if 34665 in root:
            typ,n,ptr,_=root[34665]
            if (typ,n)!=(4,1):raise ValueError("invalid EXIF pointer")
            nested,following=t.ifd(ptr)
            if following:raise ValueError("unsupported page chain")
            if 37510 in nested:
                typ,n,v,f=nested[37510];pos=f if n<=4 else v
                if typ not in (1,7) or not 8<=n<=4096 or pos<8 or pos+n>len(t.data):raise ValueError("unsupported UserComment extent")
                out["exif_user_comment"]=decode_comment(t.data[pos:pos+n])
    if packet is not None:
        m=metadata(packet);caps=m["captions"]
        out["xmp_description"]=caps.get("x-default") if caps is not None else None
        root=ET.fromstring(packet);rdf=root if root.tag==RDF+"RDF" else root.find(RDF+"RDF")
        description=rdf[0]
        if EXIF+"UserComment" in description.attrib:raise ValueError("unsupported XMP attribute")
        found=description.findall(EXIF+"UserComment")
        if found:
            if len(found)!=1 or len(found[0])!=1 or found[0][0].tag!=RDF+"Alt":raise ValueError("simple XMP Alt required")
            entries=found[0][0]
            if len(entries)!=1 or entries[0].tag!=RDF+"li" or entries[0].attrib!={LANG:"x-default"} or len(entries[0]):
                raise ValueError("one default comment required")
            out["xmp_user_comment"]=entries[0].text or ""
    return out

def review(raw,plan):
    if type(plan) is not dict or set(plan)!=set(FIELDS) or any(v is not None and (type(v) is not str or len(v)>4096) for v in plan.values()):raise ValueError("explicit selected tag plan")
    observed=inspect(raw)
    different=[k for k in FIELDS if observed[k]!=plan[k]]
    return {"matched":not different,"different":different,"observed":observed,
            "comment_only":bool(observed["exif_user_comment"] or observed["xmp_user_comment"]) and observed["image_description"] is None and observed["xmp_description"] is None}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("png",type=Path);p.add_argument("plan",type=Path);p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:
        with a.plan.open('rb') as f:data=f.read(65537)
        if len(data)>65536 or hashlib.sha256(data).hexdigest()!=a.require_plan_sha256:raise ValueError("plan pin")
        with a.png.open("rb") as f:raw=f.read(MAX_BYTES+1)
        def unique(pairs):
            out={}
            for k,v in pairs:
                if k in out:raise ValueError('duplicate plan member')
                out[k]=v
            return out
        r=review(raw,json.loads(data,object_pairs_hook=unique))
    except (ValueError,TypeError,OSError,ET.ParseError):p.exit(2,"caption declaration unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
