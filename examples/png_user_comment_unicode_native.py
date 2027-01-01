"""Native multilingual PNG fixtures. Only explicit UTF-16 BOM is interpreted."""
import io,json,hashlib,sys
from pathlib import Path
from xml.sax.saxutils import escape
from PIL import Image,PngImagePlugin
from examples.png_user_comment_receipt import inspect,decode_comment
from examples.png_xmp_receipt import KEY

TEXT="截图 🌙 & café"

def make(mode):
    im=Image.new("RGB",(32,32),(20,40,60));e=Image.Exif();info=PngImagePlugin.PngInfo()
    if mode in ("le","be","no-bom"):
        encoding="utf-16-be" if mode=="be" else "utf-16-le"
        bom=b"\xfe\xff" if mode=="be" else b"\xff\xfe" if mode=="le" else b""
        e[34665]={37510:b"UNICODE\0"+bom+TEXT.encode(encoding)}
    if mode in ("xmp","le","be"):
        packet='<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description xmlns:exif="http://ns.adobe.com/exif/1.0/"><exif:UserComment><rdf:Alt><rdf:li xml:lang="x-default">'+escape(TEXT)+'</rdf:li></rdf:Alt></exif:UserComment></rdf:Description></rdf:RDF></x:xmpmeta>'
        info.add_itxt(KEY.decode(),packet)
    b=io.BytesIO();im.save(b,format="PNG",exif=e,pnginfo=info)
    return b.getvalue()

def replay(out=None):
    rows=[]
    for mode in ("le","be","xmp","no-bom"):
        raw=make(mode)
        if out is not None:(out/(mode+".png")).write_bytes(raw)
        with Image.open(io.BytesIO(raw)) as im:
            pixels=hashlib.sha256(im.tobytes()).hexdigest()
            nested=im.getexif().get_ifd(34665)
            if mode in ("le","be"):assert decode_comment(nested[37510])==TEXT
        try:value=inspect(raw)
        except ValueError:
            assert mode=="no-bom";value=None
        else:
            assert value["exif_user_comment"]==(TEXT if mode in ("le","be") else None)
            assert value["xmp_user_comment"]==TEXT
        rows.append({"case":mode,"fields":value,"pixel_sha256":pixels})
    return rows

if __name__=="__main__":
    path=Path(sys.argv[1]) if len(sys.argv)>1 else None
    print(json.dumps(replay(path),ensure_ascii=True,sort_keys=True,indent=2))
