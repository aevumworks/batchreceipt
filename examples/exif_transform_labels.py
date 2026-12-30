"""Capture only explicitly approved nongeometric EXIF labels before a transform."""
import argparse,hashlib,json,struct,zlib
from pathlib import Path
from examples.tiff_page_metadata_receipt import TIFF, read, sha

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate approval field")
        out[k]=v
    return out

def approved_labels(plan_bytes,pin):
    if type(plan_bytes) is not bytes or not 0<len(plan_bytes)<=4096 or hashlib.sha256(plan_bytes).hexdigest()!=pin:
        raise ValueError("approved EXIF labels required")
    plan=json.loads(plan_bytes.decode("utf8"),object_pairs_hook=unique)
    if type(plan) is not dict or not plan or set(plan)-{"make","datetime_original"}:
        raise ValueError("only explicit selected EXIF labels")
    for value in plan.values():
        if type(value) is not str or not 1<=len(value)<=256 or not value.isascii() or any(ord(c)<32 or ord(c)==127 for c in value):
            raise ValueError("bounded printable ASCII labels required")
    return plan

def selected_exif(source,plan_bytes,pin):
    from PIL import Image
    plan=approved_labels(plan_bytes,pin)
    raw=source.getexif()
    actual={"make":raw.get(271),"datetime_original":raw.get_ifd(34665).get(36867)}
    if any(actual[k]!=v for k,v in plan.items()):raise ValueError("source EXIF labels differ from approval")
    # Never copy GPS, orientation, pixel dimensions, thumbnails or arbitrary IFD pointers.
    out=Image.Exif()
    if "make" in plan:out[271]=plan["make"]
    if "datetime_original" in plan:out.get_ifd(34665)[36867]=plan["datetime_original"]
    return out.tobytes()


def review_saved_tiff(delivered, plan_bytes, pin):
    """Check selected label values, main GPS pointer and normalized orientation.

    Only classic single-page TIFF; not a whole-file metadata/privacy or pixel
    equivalence check. Unapproved selected labels must be absent.
    """
    plan=approved_labels(plan_bytes,pin)
    t=TIFF(delivered)
    tags,following=t.ifd(t.root)
    if following:
        raise ValueError("single main page required")
    differences=[]
    for field,parent,tag in (("make",None,271),("datetime_original",34665,36867)):
        expected=("present",sha(plan[field].encode("ascii"))) if field in plan else ("absent",None)
        observed=t.selected(tags,parent,tag)
        if expected!=observed:
            differences.append({"field":field,"observed_status":observed[0]})
    if 34853 in tags:
        differences.append({"field":"main_gps_pointer","observed_status":"present"})
    if 274 in tags:
        typ,count,_,inline=tags[274]
        if (typ,count)!=(3,1) or t.unpack("H",inline)[0]!=1:
            differences.append({"field":"main_orientation","observed_status":"non_normalized"})
    return {"matched":not differences,"plan_sha256":pin,
            "delivered_sha256":sha(delivered),"different_fields":differences}


def png_exif_payload(data):
    """Inspect bounded, static PNG chunk framing and its one optional eXIf payload."""
    if type(data) is not bytes or not 8<len(data)<=32*1024*1024 or data[:8]!=b"\x89PNG\r\n\x1a\n":
        raise ValueError("bounded static PNG")
    offset=8;seen_idat=False;payload=None;count=0
    while offset<len(data):
        count+=1
        if count>4096 or offset+12>len(data):raise ValueError("PNG chunk inventory")
        n,kind=struct.unpack_from(">I4s",data,offset)
        end=offset+12+n
        if end>len(data):raise ValueError("PNG chunk extent")
        body=data[offset+8:offset+8+n]
        if (zlib.crc32(kind+body)&0xffffffff)!=struct.unpack_from(">I",data,offset+8+n)[0]:
            raise ValueError("PNG chunk checksum")
        if count==1 and (kind!=b"IHDR" or n!=13):raise ValueError("PNG header")
        if kind in (b"acTL",b"fcTL",b"fdAT"):raise ValueError("animated PNG unsupported")
        if kind==b"IDAT":seen_idat=True
        if kind==b"eXIf":
            if payload is not None or not 1<=n<=1024*1024:raise ValueError("unique bounded eXIf payload")
            payload=body
        if kind==b"IEND":
            if n or end!=len(data) or not seen_idat:raise ValueError("PNG ending")
            return payload
        offset=end
    raise ValueError("missing PNG ending")


def review_saved_png(delivered,plan_bytes,pin):
    plan=approved_labels(plan_bytes,pin)
    raw=png_exif_payload(delivered)
    if raw is None:
        r={"matched":False,"plan_sha256":pin,"different_fields":[{"field":k,"observed_status":"absent"} for k in sorted(plan)]}
    else:r=review_saved_tiff(raw,plan_bytes,pin)
    return {**r,"delivered_sha256":sha(delivered),"embedded_exif_present":raw is not None,"scope":"selected EXIF labels in static PNG eXIf; normalized main orientation and absent main GPS pointer only"}


def main():
    p=argparse.ArgumentParser(description="Verify approved selected labels in a saved classic TIFF or static PNG")
    p.add_argument("delivered",type=Path)
    p.add_argument("plan",type=Path)
    p.add_argument("--require-plan-sha256",required=True)
    p.add_argument("--format",choices=("tiff","png"),default="tiff")
    args=p.parse_args()
    try:
        with args.plan.open("rb") as f:
            plan=f.read(4097)
        result=(review_saved_png if args.format=="png" else review_saved_tiff)(read(args.delivered),plan,args.require_plan_sha256)
    except (ValueError,OSError,UnicodeError):
        p.exit(2,"selected EXIF label evidence unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])


if __name__=="__main__":
    raise SystemExit(main())
