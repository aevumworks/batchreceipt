"""Real Pillow transforms with explicitly selected label preservation."""
from io import BytesIO
import hashlib,json
from PIL import Image,ImageOps,__version__
from examples.exif_transform_labels import selected_exif
from examples.tiff_page_metadata_receipt import TIFF

LABELS={"make":"Synthetic camera","datetime_original":"2020:01:02 03:04:05"}
PLAN=json.dumps(LABELS,sort_keys=True).encode();PIN=hashlib.sha256(PLAN).hexdigest()
def sign(exif):
    return {"make":exif.get(271)==LABELS["make"],
            "datetime_original":exif.get_ifd(34665).get(36867)==LABELS["datetime_original"],
            "gps_present":bool(exif.get_ifd(34853)),
            "orientation_present":274 in exif}
def source(fmt,orientation=1):
    x=Image.new("RGB",(32,20))
    x.putdata([(i%251,(i*3)%251,(i*7)%251) for i in range(640)])
    e=Image.Exif();e[271]=LABELS["make"];e[274]=orientation
    e.get_ifd(34665)[36867]=LABELS["datetime_original"]
    e.get_ifd(34853)[29]="2020:01:02" # entirely fictional GPS metadata
    out=BytesIO();x.save(out,fmt,exif=e.tobytes());return out.getvalue()
def replay():
    results=[]
    for fmt in ("JPEG","PNG","WEBP","TIFF"):
        for name in ("copy","resize","transpose"):
            orientation=6 if name=="transpose" and fmt in ("JPEG","PNG") else 1
            raw=source(fmt,orientation)
            with Image.open(BytesIO(raw)) as original:
                start=sign(original.getexif())
                approved=selected_exif(original,PLAN,PIN)
                if name=="copy":image=original.copy()
                elif name=="resize":image=original.resize((16,10))
                else:image=ImageOps.exif_transpose(original)
                try:
                    after=sign(image.getexif())
                    for mode in ("from_transformed","selected_before"):
                        buffer=BytesIO()
                        # Save only a newly constructed raster for the selected
                        # metadata policy, so copied info/GPS/ICC is not reused.
                        if mode=="selected_before":
                            export=Image.new(image.mode,image.size);export.paste(image)
                            chosen=approved
                        else:
                            export=image;chosen=image.getexif().tobytes()
                        try:export.save(buffer,fmt,exif=chosen)
                        finally:
                            if export is not image:export.close()
                        content=buffer.getvalue()
                        with Image.open(BytesIO(content)) as received:
                            end=sign(received.getexif());dims=list(received.size)
                            pixels_same=received.tobytes()==image.tobytes() if fmt in ("TIFF","PNG") else None
                        row={"format":fmt,"transform":name,"mode":mode,"origin":start,"after_transform":after,
                             "received":end,"dimensions_match":dims==list(image.size),"lossless_pixel_match":pixels_same}
                        if fmt=="TIFF":
                            fields=TIFF(content).pages()[0]
                            row["independent_tiff"]={k:v[0] for k,v in fields.items()}
                        results.append(row)
                finally:image.close()
    return {"pillow":__version__,"cases":results}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
