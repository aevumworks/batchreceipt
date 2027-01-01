import hashlib,io,json
from PIL import Image,PngImagePlugin
from examples.png_user_comment_receipt import inspect,decode_comment
from examples.png_xmp_receipt import KEY

def make(desc=None,comment=None,xdesc=None,xcomment=None):
    im=Image.new("RGB",(32,32),(20,40,60));exif=Image.Exif()
    if desc is not None:exif[270]=desc
    if comment is not None:exif[34665]={37510:b"ASCII\0\0\0"+comment.encode("ascii")}
    info=PngImagePlugin.PngInfo()
    if xdesc is not None or xcomment is not None:
        packet='<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:exif="http://ns.adobe.com/exif/1.0/">'
        for tag,v in [('dc:description',xdesc),('exif:UserComment',xcomment)]:
            if v is not None:packet+=f'<{tag}><rdf:Alt><rdf:li xml:lang="x-default">{v}</rdf:li></rdf:Alt></{tag}>'
        packet+='</rdf:Description></rdf:RDF></x:xmpmeta>'
        info.add_itxt(KEY.decode(),packet)
    b=io.BytesIO();im.save(b,format="PNG",exif=exif,pnginfo=info)
    return b.getvalue()

def replay():
    cases=[(None,"Screenshot",None,None),(None,None,None,"Screenshot"),(None,"Screenshot",None,"Screenshot"),("Screenshot","Screenshot","Screenshot","Screenshot"),("Other","Screenshot",None,None),(None,None,None,None)]
    results=[]
    for case in cases:
        raw=make(*case)
        actual=inspect(raw)
        assert list(actual.values())==list(case)
        with Image.open(io.BytesIO(raw)) as im:
            e=im.getexif();nested=e.get_ifd(34665)
            assert e.get(270)==case[0]
            assert (decode_comment(nested[37510]) if 37510 in nested else None)==case[1]
            pixels=hashlib.sha256(im.tobytes()).hexdigest()
        results.append({"fields":actual,"pixel_sha256":pixels,"comment_only":bool((case[1] or case[3]) and case[0] is None and case[2] is None)})
    return results

if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
