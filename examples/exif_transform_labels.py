"""Capture only explicitly approved nongeometric EXIF labels before a transform."""
import hashlib,json

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate approval field")
        out[k]=v
    return out

def selected_exif(source,plan_bytes,pin):
    from PIL import Image
    if type(plan_bytes) is not bytes or not 0<len(plan_bytes)<=4096 or hashlib.sha256(plan_bytes).hexdigest()!=pin:
        raise ValueError("approved EXIF labels required")
    plan=json.loads(plan_bytes.decode("utf8"),object_pairs_hook=unique)
    if type(plan) is not dict or not plan or set(plan)-{"make","datetime_original"}:
        raise ValueError("only explicit selected EXIF labels")
    for value in plan.values():
        if type(value) is not str or not 1<=len(value)<=256 or not value.isascii() or any(ord(c)<32 or ord(c)==127 for c in value):
            raise ValueError("bounded printable ASCII labels required")
    raw=source.getexif()
    actual={"make":raw.get(271),"datetime_original":raw.get_ifd(34665).get(36867)}
    if any(actual[k]!=v for k,v in plan.items()):raise ValueError("source EXIF labels differ from approval")
    # Never copy GPS, orientation, pixel dimensions, thumbnails or arbitrary IFD pointers.
    out=Image.Exif()
    if "make" in plan:out[271]=plan["make"]
    if "datetime_original" in plan:out.get_ifd(34665)[36867]=plan["datetime_original"]
    return out.tobytes()
