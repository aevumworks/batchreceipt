"""Verify actual multilingual PNG files with the dependency-free container reader."""
import hashlib,json
from pathlib import Path
from examples.png_user_comment_receipt import review

PINS={"be":"2ea0100214a507e71669da07b71225e1056063b5ffe93f0ec017863501b225ac",
      "le":"d29de83abbdefc345d1f3a027f95b3ede583df98ff213051925f176624009998",
      "no-bom":"eb3a08c821778558a8c385b2744813b9846217fb807d1c792dc3ef03abae0ea9",
      "xmp":"0d68ad019852d2cef5474edf2fc8158d145106a535f56831461952e58fe78a7a"}
TEXT="截图 🌙 & café"

def trial():
    root=Path(__file__).with_name("png-comment-demo");reports={}
    for mode,pin in PINS.items():
        raw=(root/(mode+".png")).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("fixture digest")
        plan={"image_description":None,"exif_user_comment":None if mode=="xmp" else TEXT,
              "xmp_description":None,"xmp_user_comment":TEXT}
        try:r=review(raw,plan)
        except ValueError:
            if mode!="no-bom":raise
            reports[mode]={"status":"unavailable"}
        else:
            reports[mode]={"status":"match" if r["matched"] else "different","receipt":r}
    xmp=(root/"xmp.png").read_bytes()
    reports["exif-missing"]=review(xmp,{"image_description":None,"exif_user_comment":TEXT,
                  "xmp_description":None,"xmp_user_comment":TEXT})
    ok=all(reports[m]["status"]=="match" for m in ("le","be","xmp")) and reports["no-bom"]["status"]=="unavailable" and reports["exif-missing"]["different"]==["exif_user_comment"]
    return {"demo_ok":ok,"reports":reports}

if __name__=="__main__":
    r=trial();print(json.dumps(r,sort_keys=True));raise SystemExit(int(not r["demo_ok"]))
