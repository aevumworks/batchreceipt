"""Real tiny Pillow/tifffile writes, independent header and lossless pixel readback."""
import io,json
import numpy as np
from PIL import Image
import PIL,tifffile
from examples.tiff_container_receipt import review

def replay():
    results=[]
    codecs={"raw":1,"tiff_lzw":5,"tiff_adobe_deflate":8,"packbits":32773,"jpeg":7}
    for mode in ("L","RGB","I;16"):
        for codec,code in codecs.items():
            if mode=="I;16" and codec=="jpeg":continue
            for big in (False,True):
                array=np.arange(256,dtype=np.uint16).reshape(16,16)
                if mode=="L":array=array.astype(np.uint8)
                elif mode=="RGB":array=np.stack([array,array//2,255-array],axis=-1).astype(np.uint8)
                image=Image.fromarray(array)
                assert image.mode==mode
                out=io.BytesIO();image.save(out,"TIFF",big_tiff=big,compression=codec)
                receipt=review(out,len(out.getvalue()),"bigtiff" if big else "classic",[code])
                out.seek(0)
                with Image.open(out) as check:
                    pixel_exact=None if codec=="jpeg" else bool(np.array_equal(np.array(check),array))
                    if check.size!=(16,16) or pixel_exact is False:raise ValueError("lossless control")
                expected=not(big and codec!="raw")
                if receipt["matched"]!=expected:raise ValueError("Pillow container result changed")
                results.append({"writer":"Pillow","mode":mode,"codec":codec,"requested_big":big,
                                "container":receipt["observed"]["container"],"matched":receipt["matched"],
                                "lossless_pixels_match":pixel_exact})
    for big in (False,True):
        data=np.arange(2*16*16,dtype=np.uint16).reshape(2,16,16)
        out=io.BytesIO()
        tifffile.imwrite(out,data,compression="deflate",bigtiff=big,photometric="minisblack")
        receipt=review(out,len(out.getvalue()),"bigtiff" if big else "classic",[32946,32946])
        out.seek(0)
        with Image.open(out) as reader:
            pixels=reader.n_frames==2
            for i in range(2):
                reader.seek(i);pixels=pixels and bool(np.array_equal(np.array(reader),data[i]))
        if not pixels or not receipt["matched"]: raise ValueError("independent writer control")
        results.append({"writer":"tifffile","mode":"I;16","codec":"deflate","requested_big":big,
                        "container":receipt["observed"]["container"],"matched":True,
                        "lossless_pixels_match":pixels})
    return {"Pillow":PIL.__version__,"tifffile":tifffile.__version__,"cases":results}
if __name__=="__main__":print(json.dumps(replay(),indent=2,sort_keys=True))
