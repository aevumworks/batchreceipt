"""Check per-page Text-note, URI-link and simple Square and vertex declarations in a repeated-page PDF."""
import argparse
from decimal import Decimal, InvalidOperation
import hashlib
from io import BytesIO
import json
from pathlib import Path
from examples.pdf_merge_receipt import select_pages

MAX_BYTES=32*1024*1024
MAX_PAGES=200
MAX_ANNOTATIONS=20_000


def read_bytes(path):
    with Path(path).open("rb") as f:
        data=f.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:
        raise ValueError("PDF exceeds byte budget")
    return data


def _digest_text(value):
    from pypdf.generic import TextStringObject
    if not isinstance(value,TextStringObject) or len(value)>65536:
        raise ValueError("bounded decoded PDF text required")
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def declarations(raw):
    from pypdf import PdfReader
    from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject, FloatObject
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_BYTES:
        raise ValueError("bounded PDF required")
    reader=PdfReader(BytesIO(raw),strict=True)
    if reader.is_encrypted or not 1<=len(reader.pages)<=MAX_PAGES:
        raise ValueError("unencrypted bounded pages required")
    result=[]; count=0
    for page in reader.pages:
        array=page.get("/Annots",ArrayObject()).get_object()
        if not isinstance(array,ArrayObject):
            raise ValueError("invalid annotation array")
        count+=len(array)
        if count>MAX_ANNOTATIONS:raise ValueError("annotation budget exceeded")
        records=[]
        for ref in array:
            a=ref.get_object()
            if not isinstance(a,DictionaryObject):raise ValueError("invalid annotation")
            kind=a.get("/Subtype")
            rect=a.get("/Rect")
            if rect is None:raise ValueError("missing rectangle")
            rect=rect.get_object()
            if not isinstance(rect,ArrayObject) or len(rect)!=4 or any(not isinstance(v,(NumberObject,FloatObject)) for v in rect):
                raise ValueError("invalid rectangle")
            coords=tuple(Decimal(str(v)) for v in rect)
            if any(not n.is_finite() for n in coords):raise ValueError("invalid rectangle coordinates")
            flags=a.get("/F",0)
            if isinstance(flags,bool) or not isinstance(flags,int) or flags<0:raise ValueError("invalid flags")
            if kind==NameObject("/Text"):
                digest=_digest_text(a.get("/Contents"))
            elif kind==NameObject("/Link"):
                action=a.get("/A")
                if action is None:raise ValueError("only URI actions supported")
                action=action.get_object()
                if (not isinstance(action,DictionaryObject) or action.get("/S")!=NameObject("/URI")
                        or "/Next" in action or "/Dest" in a):
                    raise ValueError("only simple URI actions supported")
                digest=_digest_text(action.get("/URI"))
            elif kind==NameObject("/Square"):
                # Only explicit simple color declarations, not appearance
                # streams, border styles or a PDF rendering guarantee.
                allowed={"/Type","/Subtype","/Rect","/F","/P","/C","/IC"}
                if set(a)-allowed:
                    raise ValueError("unsupported Square declaration")
                colors=[]
                for label in ("/C","/IC"):
                    if label not in a:
                        colors.append(None)
                        continue
                    values=a[label].get_object()
                    if (not isinstance(values,ArrayObject) or len(values)!=3
                            or any(not isinstance(x,(NumberObject,FloatObject)) for x in values)):
                        raise ValueError("only RGB Square color supported")
                    rgb=tuple(Decimal(str(x)) for x in values)
                    if any(not x.is_finite() or not 0<=x<=1 for x in rgb):
                        raise ValueError("invalid Square color")
                    colors.append(rgb)
                digest=tuple(colors)
            elif kind in (NameObject("/Polygon"),NameObject("/PolyLine")):
                # Narrow geometry-only declaration subset, not an appearance
                # renderer. Preserve the ordered coordinates and intent.
                allowed={"/Type","/Subtype","/Rect","/F","/P","/Vertices","/IT"}
                if set(a)-allowed:
                    raise ValueError("unsupported vertex annotation declaration")
                vertices=a.get("/Vertices")
                if vertices is None:
                    raise ValueError("missing vertices")
                vertices=vertices.get_object()
                minimum=6 if kind==NameObject("/Polygon") else 4
                if (not isinstance(vertices,ArrayObject) or not minimum<=len(vertices)<=4096
                        or len(vertices)%2 or any(not isinstance(v,(NumberObject,FloatObject)) for v in vertices)):
                    raise ValueError("bounded vertex coordinate pairs required")
                points=tuple(Decimal(str(v)) for v in vertices)
                if any(not v.is_finite() for v in points):
                    raise ValueError("invalid vertex coordinates")
                intent=a.get("/IT")
                if intent is not None and not isinstance(intent,NameObject):
                    raise ValueError("invalid annotation intent")
                digest=(points,None if intent is None else str(intent))
            else:
                raise ValueError("unsupported annotation subtype")
            records.append((str(kind),coords,int(flags),digest))
        # Reordering declarations is deliberately not accepted; multiplicity retained.
        result.append(tuple(records))
    return result


def review(source,candidate,pin,selection):
    if not isinstance(source,bytes) or hashlib.sha256(source).hexdigest()!=pin:
        raise ValueError("approved source SHA-256 mismatch")
    expected,positions=select_pages(declarations(source),selection)
    actual=declarations(candidate)
    wrong=[i for i,(a,b) in enumerate(zip(expected,actual),1) if a!=b]
    missing=list(range(len(actual)+1,len(expected)+1))
    extra=list(range(len(expected)+1,len(actual)+1))
    return {"matched":not(wrong or missing or extra),
            "reference_page_positions":positions,
            "expected_annotations_per_page":[len(x) for x in expected],
            "actual_annotations_per_page":[len(x) for x in actual],
            "different_annotation_positions":wrong,"missing_tail_positions":missing,"extra_tail_positions":extra}


def main():
    from pypdf.errors import PyPdfError
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("candidate",type=Path)
    p.add_argument("--source-sha256",required=True)
    p.add_argument("--reference-pages",required=True)
    args=p.parse_args()
    try:
        r=review(read_bytes(args.source),read_bytes(args.candidate),args.source_sha256,args.reference_pages)
    except (OSError,ValueError,InvalidOperation,PyPdfError) as exc:
        p.exit(2,f"Cannot verify: {type(exc).__name__}\n")
    print(json.dumps(r,sort_keys=True,indent=2))
    return 0 if r["matched"] else 1


if __name__=="__main__":raise SystemExit(main())
