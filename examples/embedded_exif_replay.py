from PIL import Image,features
import PIL,io,itertools,json,collections,hashlib
from examples.exif_transform_labels import review_saved_png,selected_exif
rows=[]
for kind,root,encoding,fmt in itertools.product(("date","gps","both"),("none","make","orientation"),("object","bytes"),("JPEG","WEBP","PNG","AVIF")):
    e=Image.Exif()
    if kind in ("date","both"):e.get_ifd(34665)[36867]="2000:01:02 03:04:05"
    if kind in ("gps","both"):e.get_ifd(34853)[29]="2000:01:02"
    if root=="make":e[271]="Synthetic"
    elif root=="orientation":e[274]=1
    # Exif.tobytes may mutate root pointer fields; do not call for object route.
    buf=io.BytesIO();Image.new("RGB",(8,8),(31,127,219)).save(buf,fmt,exif=e if encoding=="object" else e.tobytes())
    buf.seek(0)
    with Image.open(buf) as im:
        exif=im.getexif()
        date=exif.get_ifd(34665).get(36867)=="2000:01:02 03:04:05"
        gps=exif.get_ifd(34853).get(29)=="2000:01:02"
        good=date==(kind in ("date","both")) and gps==(kind in ("gps","both"))
        rows.append({"kind":kind,"root":root,"encoding":encoding,"format":fmt,"date":date,"gps_date":gps,"matched":good})
counts={}
for fmt in ("JPEG","WEBP","PNG","AVIF"):
 for encoding in ("object","bytes"):
  r=[x for x in rows if x["format"]==fmt and x["encoding"]==encoding]
  counts[fmt+"-"+encoding]={"cases":len(r),"matched":sum(x["matched"] for x in r)}
# Approved selected-date export from an invented source containing unapproved GPS
# metadata. Serialize approved labels explicitly; independently inspect PNG eXIf.
plan=json.dumps({"datetime_original":"2000:01:02 03:04:05"},sort_keys=True).encode()
pin=hashlib.sha256(plan).hexdigest()
source=Image.Exif();source.get_ifd(34665)[36867]="2000:01:02 03:04:05";source.get_ifd(34853)[29]="2000:01:02"
original=io.BytesIO();Image.new("RGB",(8,8)).save(original,"PNG",exif=source.tobytes())
with Image.open(original) as im:
    labels=selected_exif(im,plan,pin)
    controlled=io.BytesIO();im.save(controlled,"PNG",exif=labels)
direct=review_saved_png(controlled.getvalue(),plan,pin)
assert direct["matched"] and direct["embedded_exif_present"]
assert not review_saved_png(original.getvalue(),plan,pin)["matched"]
negative=Image.Exif();negative.get_ifd(34665)[36867]="2000:01:02 03:04:05"
lost=io.BytesIO();Image.new("RGB",(8,8)).save(lost,"PNG",exif=negative)
assert not review_saved_png(lost.getvalue(),plan,pin)["matched"]
print(json.dumps({"pillow":PIL.__version__,"counts":counts,"rows":rows,"selected_png_serialized_match":direct["matched"]},sort_keys=True))
