"""Verify selected embedded PNG XMP tag multiset and localized captions against an independent plan."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
import xml.etree.ElementTree as ET
import zlib

PNG=b"\x89PNG\r\n\x1a\n"
RDF="{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
DC="{http://purl.org/dc/elements/1.1/}"
LANG="{http://www.w3.org/XML/1998/namespace}lang"
KEY=b"XML:com.adobe.xmp"
MAX_BYTES=16*1024*1024
MAX_XML=256*1024

def raw_xmp(raw):
    if not raw.startswith(PNG):raise ValueError("PNG required")
    pos=8;found=[]
    while pos+12<=len(raw):
        n,kind=struct.unpack_from(">I4s",raw,pos);end=pos+12+n
        if end>len(raw):raise ValueError("truncated chunk")
        data=raw[pos+8:end-4]
        if zlib.crc32(kind+data)&0xffffffff!=struct.unpack_from(">I",raw,end-4)[0]:raise ValueError("CRC mismatch")
        if kind in (b"tEXt",b"iTXt",b"zTXt"):
            key,sep,value=data.partition(b"\0")
            if key==KEY:
                if not sep or kind!=b"iTXt" or not value.startswith(b"\0\0"):raise ValueError("uncompressed XMP iTXt required")
                parts=value[2:].split(b"\0",2)
                if len(parts)!=3 or len(parts[2])>MAX_XML:raise ValueError("XMP bound")
                found.append(parts[2].decode("utf8"))
        pos=end
        if kind==b"IEND":
            if n or pos!=len(raw) or len(found)>1:raise ValueError("ambiguous PNG XMP layout")
            return found[0] if found else None
    raise ValueError("missing IEND")

def literal(s):
    if type(s) is not str or len(s)>4096 or "\0" in s:raise ValueError("bounded literal string required")
    return s

def metadata(packet):
    if packet is None:return {"tags":None,"captions":None}
    if len(packet.encode("utf8"))>MAX_XML or "<!DOCTYPE" in packet.upper() or "<!ENTITY" in packet.upper():raise ValueError("bounded plain XML required")
    root=ET.fromstring(packet)
    rdf=root if root.tag==RDF+"RDF" else root.find(RDF+"RDF")
    if rdf is None or len(rdf)!=1 or rdf[0].tag!=RDF+"Description":raise ValueError("single RDF Description required")
    node=rdf[0]
    if DC+"subject" in node.attrib or DC+"description" in node.attrib:raise ValueError("unsupported qualified fields")
    result={"tags":None,"captions":None}
    for name,field,container in (("tags","subject","Bag"),("captions","description","Alt")):
        found=node.findall(DC+field)
        if not found:continue
        if len(found)!=1 or len(found[0])!=1 or found[0][0].tag!=RDF+container or found[0].attrib or found[0][0].attrib:raise ValueError("single simple container required")
        values=found[0][0]
        if (found[0].text or "").strip() or (values.text or "").strip() or any((item.tail or "").strip() for item in values):
            raise ValueError("mixed container content is unsupported")
        if len(values)>4096:raise ValueError("metadata roster bound")
        if name=="tags":
            tags=[]
            for item in values:
                if item.tag!=RDF+"li" or item.attrib or len(item):raise ValueError("simple tag required")
                tags.append(literal(item.text or ""))
            result[name]=sorted(tags)
        else:
            captions={}
            for item in values:
                if item.tag!=RDF+"li" or set(item.attrib)!={LANG} or len(item):raise ValueError("simple localized literal required")
                lang=literal(item.attrib[LANG])
                if not lang or lang in captions:raise ValueError("duplicate/empty language")
                captions[lang]=literal(item.text or "")
            result[name]=captions
    return result

def read(path,limit):
    with path.open("rb") as f:raw=f.read(limit+1)
    if len(raw)>limit:raise ValueError("file bound")
    return raw

def inspect(raw):
    from PIL import Image
    if len(raw)<33 or raw[:16]!=PNG+b"\x00\x00\x00\x0dIHDR" or raw[24:26]!=b"\x08\x02":raise ValueError("opaque RGB8 PNG required")
    packet=raw_xmp(raw)
    with Image.open(io.BytesIO(raw)) as im:
        if im.mode!="RGB" or im.width*im.height>8_000_000 or getattr(im,"n_frames",1)!=1 or "transparency" in im.info:raise ValueError("bounded single RGB image required")
        im.load()
        if im.text.get(KEY.decode())!=packet:raise ValueError("native packet disagrees")
        return {"size":list(im.size),"pixel_sha256":hashlib.sha256(im.tobytes()).hexdigest(),"metadata":metadata(packet)}

def check_plan(plan):
    if type(plan) is not dict or set(plan)!={"source_sha256","tags","captions"}:raise ValueError("explicit plan required")
    tags,caps=plan["tags"],plan["captions"]
    if tags is not None and (type(tags) is not list or len(tags)>4096):raise ValueError("tag roster")
    if caps is not None and (type(caps) is not dict or len(caps)>4096):raise ValueError("caption roster")
    if caps is not None and any(not k for k in caps):raise ValueError("empty language")
    return {"tags":None if tags is None else sorted(literal(x) for x in tags),
            "captions":None if caps is None else {literal(k):literal(v) for k,v in caps.items()}}

def review(source,delivered,plan):
    wanted=check_plan(plan)
    if hashlib.sha256(source).hexdigest()!=plan["source_sha256"]:raise ValueError("source pin")
    a,b=inspect(source),inspect(delivered)
    pixels=(a["size"],a["pixel_sha256"])==(b["size"],b["pixel_sha256"])
    axes={"pixels":pixels,**{k:wanted[k]==b["metadata"][k] for k in wanted}}
    return {"matched":all(axes.values()),"axes":axes,"expected":wanted,"observed":b["metadata"]}

def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate JSON field")
        d[k]=v
    return d

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);p.add_argument("delivered",type=Path);p.add_argument("plan",type=Path)
    p.add_argument("--require-plan-sha256",required=True);a=p.parse_args(argv)
    try:
        raw=read(a.plan,MAX_XML)
        if hashlib.sha256(raw).hexdigest()!=a.require_plan_sha256:raise ValueError("plan pin")
        result=review(read(a.source,MAX_BYTES),read(a.delivered,MAX_BYTES),json.loads(raw,object_pairs_hook=unique))
    except (OSError,ValueError,TypeError,KeyError,ET.ParseError,struct.error,ImportError) as exc:
        print(json.dumps({"status":"unavailable","reason":type(exc).__name__}));return 2
    print(json.dumps(result,ensure_ascii=True,sort_keys=True));return 0 if result["matched"] else 1
if __name__=="__main__":raise SystemExit(main())
