"""Invented three-frame inputs, metadata query before/after edit."""
import json
from pathlib import Path
import subprocess
import shutil
import tempfile
from PIL import Image
from examples.frame_edit_receipt import review,sha

RECT=(2,2,8,7);COLOR=(200,200,200,255)
def source(path,fmt):
    ims=[Image.new("L",(12,10),v) for v in (10,90,140)]
    if fmt=="GIF":
        for i,im in enumerate(ims):
            ims[i]=im.convert("P");ims[i].putpalette([v for v in range(256) for _ in range(3)])
    ims[0].save(path,fmt,save_all=True,append_images=ims[1:],duration=100,optimize=False)

def edit(im):
    fill=200 if im.mode in ("L","P") else COLOR if im.mode=="RGBA" else COLOR[:3]
    for y in range(RECT[1],RECT[3]):
        for x in range(RECT[0],RECT[2]):im.putpixel((x,y),fill)

def replay():
    result=[]
    converter=shutil.which("magick") or shutil.which("convert")
    if not converter:raise RuntimeError("ImageMagick required")
    with tempfile.TemporaryDirectory() as d:
        d=Path(d)
        for fmt,suffix in [("TIFF","tiff"),("GIF","gif"),("PNG","png")]:
            original=d/("source."+suffix);source(original,fmt);pin=sha(original)
            for frame in (0,1):
                for mode in ("none","late_count","late_animated","early_count","early_animated","detach"):
                    with Image.open(original) as im:
                        im.seek(frame);im.load()
                        if mode=="early_count":assert im.n_frames==3
                        if mode=="early_animated":assert im.is_animated
                        if mode=="detach":
                            patch=im.convert("RGBA").copy()
                            edit(patch);assert im.n_frames==3
                        else:
                            edit(im)
                            if mode=="late_count":assert im.n_frames==3
                            if mode=="late_animated":assert im.is_animated
                            patch=im.convert("RGBA")
                        out=d/"output.png";patch.save(out)
                    r=review(original,out,pin,frame,RECT,COLOR)
                    # Independent native decoder: every pixel, not just the
                    # patch center or a byte hash of encoded PNG.
                    raw=subprocess.check_output([converter,str(out),"-depth","8","rgba:-"])
                    with Image.open(out) as p:assert raw==p.convert("RGBA").tobytes()
                    assert sha(original)==pin
                    result.append({"format":fmt,"frame":frame,"order":mode,**r})
    return result
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
