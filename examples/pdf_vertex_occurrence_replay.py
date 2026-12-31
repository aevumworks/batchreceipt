"""Synthetic native annotations compared with independently specified decimals."""
from decimal import Decimal
from io import BytesIO
import hashlib
import json
from examples.pdf_annotation_occurrence_receipt import declarations, review

FIXTURES=[
    [(10,20),(30,50),(70,30)],
    [(0,0),(0,20),(30,0)],
    [(10.5,20.25),(30.5,50.75),(70.125,30.5)],
    [(-1.25,2.5),(15.75,30.25),(40.5,12.125)],
    [(10.25,10.25),(10.75,10.25),(10.25,10.75)],
    [(10.1,20),(30,50),(70,30)],
    [(10,20.5),(30,50),(70,30)],
    [(10,20),(30.125,50),(70,30)],
    [(10,20),(30,50.875),(70,30)],
    [(10,20),(30,50),(70.0625,30)],
    [(10,20),(30,50),(70,30.9375)],
    [(10.5,20.5),(30,50),(10.5,20.5),(70,30)],
]


def pdf(kind,points,*,exact,alter=None):
    from pypdf import PdfWriter
    from pypdf.annotations import Polygon,PolyLine
    from pypdf.generic import ArrayObject,DictionaryObject,FloatObject,NameObject,RectangleObject
    w=PdfWriter();w.add_blank_page(200,200)
    if exact:
        # Construct the source independently of either high-level annotation
        # constructor. Use explicit float objects and independently known bounds.
        xs,ys=zip(*points)
        data={"/Subtype":NameObject(kind),"/Rect":RectangleObject((min(xs),min(ys),max(xs),max(ys))),
              "/Vertices":ArrayObject([FloatObject(n) for point in points for n in point])}
        if kind=="/Polygon":data.update({"/Type":NameObject("/Annot"),"/IT":NameObject("/PolygonCloud")})
        a=DictionaryObject({NameObject(k):v for k,v in data.items()})
    else:
        a=(Polygon if kind=="/Polygon" else PolyLine)(points)
    if alter:alter(a)
    w.add_annotation(0,a)
    out=BytesIO();w.write(out);return out.getvalue()


def run():
    import pypdf
    rows=[]
    for kind in ("/Polygon","/PolyLine"):
        for i,points in enumerate(FIXTURES):
            source=pdf(kind,points,exact=True)
            target=pdf(kind,points,exact=False)
            expected=tuple(Decimal(str(n)) for point in points for n in point)
            sd=declarations(source)[0][0]; td=declarations(target)[0][0]
            assert sd[3][0]==expected
            assert sd[:3]==td[:3] # unchanged subtype, bounds, flags
            r=review(source,target,hashlib.sha256(source).hexdigest(),"1")
            assert r["matched"]==(td[3][0]==expected)
            assert review(source,source,hashlib.sha256(source).hexdigest(),"1")["matched"]
            rows.append(dict(kind=kind,fixture=i,expected=[str(x) for x in expected],
                             observed=[str(x) for x in td[3][0]],matched=r["matched"],
                             equal_rect=True,equal_counts=r["expected_annotations_per_page"]==r["actual_annotations_per_page"]))
    return {"pypdf":pypdf.__version__,"rows":rows}

if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
