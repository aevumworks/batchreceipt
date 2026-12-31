import io,hashlib,json
from xml.sax.saxutils import escape,quoteattr

def packet(tags,captions):
    tag="" if tags is None else "<dc:subject><rdf:Bag>"+''.join("<rdf:li>"+escape(t)+"</rdf:li>" for t in tags)+"</rdf:Bag></dc:subject>"
    cap="" if captions is None else "<dc:description><rdf:Alt>"+''.join("<rdf:li xml:lang="+quoteattr(k)+">"+escape(v)+"</rdf:li>" for k,v in captions)+"</rdf:Alt></dc:description>"
    return '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">'+tag+cap+'</rdf:Description></rdf:RDF></x:xmpmeta>'

def run(d):
    from PIL import Image,PngImagePlugin
    from pathlib import Path
    base=Image.new("RGB",(32,32),(15,80,190))
    tags=["港口","night","夜景","night"]
    caps=[("x-default","Harbor"),("zh-CN","夜港"),("ja","夜の港")]
    variants={"approved":packet(tags,caps),"reordered":packet(list(reversed(tags)),list(reversed(caps))),
              "lost_duplicate":packet(tags[:-1],caps),"lost_translation":packet(tags,caps[:-1]),
              "changed_translation":packet(tags,[*caps[:-1],("ja","港")]),
              "empty_tags":packet([],caps),"absent_tags":packet(None,caps),
              "empty_caption":packet(tags,[("x-default",""),*caps[1:]]),
              "duplicate_language":packet(tags,[*caps,("ja","別")]),"no_xmp":None}
    d=Path(d);rows=[]
    for name,value in variants.items():
        meta=PngImagePlugin.PngInfo()
        if value is not None:meta.add_itxt("XML:com.adobe.xmp",value)
        path=d/(name+".png");base.save(path,pnginfo=meta)
        with Image.open(path) as im:
            im.load();rows.append({"case":name,"pixel_hash":hashlib.sha256(im.tobytes()).hexdigest(),
              "xmp_present":"XML:com.adobe.xmp" in im.text,"xmp":im.text.get("XML:com.adobe.xmp")})
    with Image.open(d/"approved.png") as im:im.save(d/"resave.png")
    with Image.open(d/"resave.png") as im:
        im.load();rows.append({"case":"resave","pixel_hash":hashlib.sha256(im.tobytes()).hexdigest(),
              "xmp_present":"XML:com.adobe.xmp" in im.text,"xmp":im.text.get("XML:com.adobe.xmp")})
    assert len({row["pixel_hash"] for row in rows})==1
    meta=PngImagePlugin.PngInfo();meta.add_itxt("XML:com.adobe.xmp",variants["approved"]);meta.add_itxt("XML:com.adobe.xmp",variants["changed_translation"])
    base.save(d/"duplicate_packet.png",pnginfo=meta)
    other=Image.new("RGB",(32,32),(16,80,190));meta=PngImagePlugin.PngInfo();meta.add_itxt("XML:com.adobe.xmp",variants["approved"]);other.save(d/"wrong_pixels.png",pnginfo=meta)
    return rows

def replay():
    from pathlib import Path
    import tempfile,subprocess,sys
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);native=run(d)
        source=d/"approved.png";source_pin=hashlib.sha256(source.read_bytes()).hexdigest()
        base={"source_sha256":source_pin,"tags":["港口","night","夜景","night"],"captions":{"x-default":"Harbor","zh-CN":"夜港","ja":"夜の港"}}
        cases=[]
        for name in ["approved","reordered","lost_duplicate","lost_translation","changed_translation","empty_tags","absent_tags","empty_caption","duplicate_language","no_xmp","resave","empty_tags_accept","absent_tags_accept","empty_caption_accept","duplicate_packet","wrong_pixels","wrong_pin"]:
            plan=dict(base);f=name
            if name=="empty_tags_accept":f="empty_tags";plan["tags"]=[]
            if name=="absent_tags_accept":f="absent_tags";plan["tags"]=None
            if name=="empty_caption_accept":f="empty_caption";plan["captions"]={**base["captions"],"x-default":""}
            if name=="wrong_pin":f="approved"
            p=d/"plan.json";p.write_text(json.dumps(plan),encoding="utf8");pin=hashlib.sha256(p.read_bytes()).hexdigest()
            target=d/(f+".png");before=hashlib.sha256(target.read_bytes()).hexdigest()
            r=subprocess.run([sys.executable,str(Path(__file__).with_name("png_xmp_receipt.py")),str(source),str(target),str(p),"--require-plan-sha256","0"*64 if name=="wrong_pin" else pin],capture_output=True,text=True,timeout=8)
            code=0 if name in ("approved","reordered","empty_tags_accept","absent_tags_accept","empty_caption_accept") else 2 if name in ("duplicate_language","duplicate_packet","wrong_pin") else 1
            report=json.loads(r.stdout);assert r.returncode==code,(name,report)
            assert hashlib.sha256(target.read_bytes()).hexdigest()==before and hashlib.sha256(p.read_bytes()).hexdigest()==pin and hashlib.sha256(source.read_bytes()).hexdigest()==source_pin
            cases.append({"case":name,"exit":r.returncode,"report":report})
        return {"pillow":__import__("PIL").__version__,"identical_pixels":len(native),"cases":cases}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,ensure_ascii=True,indent=2))
