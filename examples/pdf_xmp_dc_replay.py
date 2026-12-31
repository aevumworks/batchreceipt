"""Native synthetic PDF Dublin Core metadata update/clear, no external files."""
import io
import json
import xml.etree.ElementTree as ET
from examples.pdf_xmp_dc_receipt import inspect_packet,review_packet,RDF,DC,LANG,SHAPES


def replay():
    import pypdf
    from pypdf import PdfReader,PdfWriter
    values={"title":"夜雨","creator":"作者 A","subject":"分类","date":"2024-05-06T07:08:09Z"}
    next_values={"title":"新标题","creator":"作者 B","subject":"新分类","date":"2025-01-02T03:04:05Z"}

    def packet(prop,kind,value):
        root=ET.Element(RDF+"RDF")
        desc=ET.SubElement(root,RDF+"Description",{RDF+"about":""})
        if kind in ("attribute","both"):
            desc.set(DC+prop,value)
        if kind in ("canonical","both"):
            node=ET.SubElement(desc,DC+prop)
            arr=ET.SubElement(node,RDF+SHAPES[prop])
            item=ET.SubElement(arr,RDF+"li")
            if prop=="title":
                item.set(LANG,"x-default")
            item.text=value
        return ET.tostring(root,encoding="utf-8")

    def write(xml):
        w=PdfWriter();w.add_blank_page(width=72,height=72);w.xmp_metadata=xml
        b=io.BytesIO();w.write(b)
        return b.getvalue()

    def inspect_pdf(data):
        r=PdfReader(io.BytesIO(data))
        raw=r.trailer["/Root"]["/Metadata"].get_data()
        return r,raw

    rows=[]
    for prop in SHAPES:
        for kind in ("attribute","canonical","both"):
            source=write(packet(prop,kind,values[prop]))
            for action in ("read","update","clear"):
                r,raw=inspect_pdf(source)
                xmp=r.xmp_metadata;error=None
                if action=="read":
                    try:
                        getattr(xmp,"dc_"+prop)
                    except Exception as exc:
                        error=type(exc).__name__
                    received=raw
                    approved=inspect_packet(packet(prop,kind,values[prop]))
                else:
                    intended=next_values[prop]
                    newval=None if action=="clear" else ({"x-default":intended} if prop=="title" else [intended])
                    try:
                        setattr(xmp,"dc_"+prop,newval)
                    except Exception as exc:
                        error=type(exc).__name__
                    _,received=inspect_pdf(write(xmp.stream.get_data()))
                    approved=inspect_packet(packet(prop,"canonical",intended)) if action=="update" else {"declarations":[],"multiple_representation_keys":[]}
                receipt=review_packet(received,approved)
                obs=receipt["observed"]
                rows.append({"property":prop,"kind":kind,"action":action,"native_error":error,
                             "approved_raw_projection_match":receipt["matches"],
                             "attribute_count":sum(v["kind"]=="attribute" for v in obs["declarations"]),
                             "declarations":len(obs["declarations"]),
                             "multiple_representation":bool(obs["multiple_representation_keys"])})
    return {"pypdf":pypdf.__version__,"cases":rows}


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True))
