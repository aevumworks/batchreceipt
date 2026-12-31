"""Read-only projection of selected Dublin Core XMP declarations."""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

RDF="{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
DC="{http://purl.org/dc/elements/1.1/}"
LANG="{http://www.w3.org/XML/1998/namespace}lang"
SHAPES={"title":"Alt","creator":"Seq","subject":"Bag","date":"Seq"}


def inspect_packet(raw):
    """Preserve attribute and explicit RDF container representations separately.

    Reports XML-decoded strings, not raw XML lexical spelling or general RDF
    equivalence. Other metadata and PDF content are outside scope.
    """
    if type(raw) is not bytes or len(raw)>1024*1024:
        raise ValueError("bounded UTF-8 XMP packet required")
    text=raw.decode("utf-8-sig")
    if "<!DOCTYPE" in text or "<!ENTITY" in text or "\x00" in text:
        raise ValueError("DTD, entities and NUL not supported")
    try:
        root=ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError("invalid XMP XML") from exc
    rdf=[root] if root.tag==RDF+"RDF" else list(root.iter(RDF+"RDF"))
    if len(rdf)!=1:
        raise ValueError("exactly one RDF root required")
    out=[]
    for i,desc in enumerate(rdf[0].findall(RDF+"Description")):
        if i>=128:
            raise ValueError("too many descriptions")
        about=desc.get(RDF+"about","")
        for prop,shape in SHAPES.items():
            key=DC+prop
            if key in desc.attrib:
                out.append({"description":i,"about":about,"property":prop,"kind":"attribute","values":[{"lang":None,"value":desc.attrib[key]}]})
            for node in desc.findall(key):
                children=list(node)
                if len(children)!=1 or children[0].tag!=RDF+shape:
                    raise ValueError("unsupported direct property representation")
                vals=[]
                for item in children[0]:
                    if item.tag!=RDF+"li" or list(item):
                        raise ValueError("unsupported RDF list item")
                    vals.append({"lang":item.get(LANG),"value":item.text or ""})
                out.append({"description":i,"about":about,"property":prop,"kind":shape,"values":vals})
    seen={}
    for row in out:
        key=(row["about"],row["property"])
        seen[key]=seen.get(key,0)+1
    return {"declarations":out,"multiple_representation_keys":[list(k) for k,v in sorted(seen.items()) if v>1]}


def review_packet(raw, approved):
    """Compare exact approved, decoded declaration roster; never update the PDF."""
    observed=inspect_packet(raw)
    return {"matches":observed==approved,"observed":observed}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("packet");p.add_argument("approved")
    p.add_argument("--require-approved-sha256",required=True)
    a=p.parse_args()
    def bounded(path):
        with Path(path).open("rb") as stream:
            raw=stream.read(1024*1024+1)
        if len(raw)>1024*1024:
            raise ValueError("bounded evidence required")
        return raw
    try:
        expected=bounded(a.approved)
        if hashlib.sha256(expected).hexdigest()!=a.require_approved_sha256:
            raise ValueError("approved roster pin differs")
        result=review_packet(bounded(a.packet),json.loads(expected.decode("utf8")))
    except (OSError,ValueError,TypeError,RecursionError):
        p.exit(2,"XMP evidence unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matches"])


if __name__=="__main__":
    raise SystemExit(main())
