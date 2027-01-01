"""Actual synthetic PDF polygon/polyline write and readback; no rendering claim."""
from decimal import Decimal
from io import BytesIO
import json
import hashlib
from examples.pdf_vertex_plan_review import review_plan
import pypdf
from pypdf import PdfWriter,PdfReader
from pypdf.annotations import Polygon,PolyLine
from pypdf.generic import ArrayObject,FloatObject,NameObject

SHAPES=[
[("20.125","31.25"),("58.75","44.625"),("35.5","70.875")],
[("1.875","2.125"),("0.625","5.5"),("9.25","3.75")],
[("20","31"),("58","44"),("35","70")],
[("11.5","71.25"),("1.125","10.75"),("40.625","30.875")],
[("-0.125","-1.75"),("3.625","5.25"),("2.5","1.125")],
[("150.125","61.125"),("150.875","61.875"),("150.5","61.25")]]
def run():
    result=[]
    for kind in (Polygon,PolyLine):
        for i,points in enumerate(SHAPES):
            expected=[Decimal(s) for pair in points for s in pair]
            xs=expected[::2];ys=expected[1::2];rect=[min(xs),min(ys),max(xs),max(ys)]
            for mode in ("default","explicit"):
                w=PdfWriter();w.add_blank_page(200,200)
                a=kind([(float(x),float(y)) for x,y in points])
                if mode=="explicit":a[NameObject("/Vertices")]=ArrayObject([FloatObject(str(v)) for v in expected])
                w.add_annotation(page_number=0,annotation=a)
                stream=BytesIO();w.write(stream);stream.seek(0)
                plan=json.dumps({"pages":[[{"subtype":"/"+kind.__name__,"rect":[str(x) for x in rect],
                     "vertices":[str(x) for x in expected],"flags":0,
                     "intent":"/PolygonCloud" if kind.__name__=="Polygon" else None}]]}).encode()
                receipt=review_plan(plan,stream.getvalue(),hashlib.sha256(plan).hexdigest())
                observed=PdfReader(stream).pages[0]["/Annots"][0].get_object()
                vertices=[Decimal(str(x)) for x in observed["/Vertices"]]
                actual_rect=[Decimal(str(x)) for x in observed["/Rect"]]
                result.append({"kind":kind.__name__,"case":i,"mode":mode,"rect_matches":actual_rect==rect,"vertices_match":vertices==expected,
                               "vertex_mismatches":sum(x!=y for x,y in zip(vertices,expected)),"receipt":receipt})
    return {"pypdf":pypdf.__version__,"cases":result}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
