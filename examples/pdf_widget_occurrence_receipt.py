"""Review flat text widget occurrences and canonical field membership."""
import argparse
from collections import Counter
from decimal import Decimal,InvalidOperation
import hashlib
from io import BytesIO
import json
from pathlib import Path
from examples.pdf_merge_receipt import select_pages
from examples.pdf_annotation_occurrence_receipt import read_bytes,MAX_BYTES,MAX_PAGES,MAX_ANNOTATIONS


def inspect(raw):
    from pypdf import PdfReader
    from pypdf.generic import ArrayObject,DictionaryObject,IndirectObject,TextStringObject,NumberObject,FloatObject
    def ref_id(x):
        if not isinstance(x,IndirectObject):raise ValueError("indirect widget/page/field required")
        return (x.idnum,x.generation)
    def literal(x):
        if not isinstance(x,TextStringObject) or len(x)>65536:
            raise ValueError("bounded text widget literal required")
        return str(x)
    def field(x):
        if not isinstance(x,DictionaryObject) or x.get("/Subtype")!="/Widget" or x.get("/FT")!="/Tx" or "/Parent" in x or "/Kids" in x:
            raise ValueError("only flat terminal text widgets supported")
        name=literal(x.get("/T"))
        if not name or "." in name:raise ValueError("nonempty flat name required")
        value=literal(x.get("/V"))
        rect=x.get("/Rect")
        if rect is None:raise ValueError("missing widget rectangle")
        rect=rect.get_object()
        if not isinstance(rect,ArrayObject) or len(rect)!=4 or any(not isinstance(v,(NumberObject,FloatObject)) for v in rect):
            raise ValueError("invalid widget rectangle")
        coords=tuple(Decimal(str(v)) for v in rect)
        if any(not n.is_finite() for n in coords):raise ValueError("invalid widget coordinates")
        ff=x.get("/Ff",0); f=x.get("/F",0)
        if not all(isinstance(v,int) and not isinstance(v,bool) and v>=0 for v in (ff,f)):
            raise ValueError("invalid widget flags")
        return (name,value,coords,int(ff),int(f))
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_BYTES:
        raise ValueError("bounded PDF required")
    reader=PdfReader(BytesIO(raw),strict=True)
    if reader.is_encrypted or not 1<=len(reader.pages)<=MAX_PAGES:raise ValueError("bounded unencrypted PDF required")
    root=reader.trailer["/Root"]
    acro=root.get("/AcroForm")
    registry=[]; names=[]
    if acro is not None:
        acro=acro.get_object()
        if not isinstance(acro,DictionaryObject) or "/XFA" in acro:raise ValueError("unsupported AcroForm")
        fields=acro.get("/Fields",ArrayObject()).get_object()
        if not isinstance(fields,ArrayObject) or len(fields)>MAX_ANNOTATIONS:raise ValueError("invalid fields array")
        for ref in fields:
            registry.append(ref_id(ref));names.append(field(ref.get_object())[0])
    pages=[]; owners=[]; bad_page=[]
    for pos,page in enumerate(reader.pages,1):
        arr=page.get("/Annots",ArrayObject()).get_object()
        if not isinstance(arr,ArrayObject) or len(arr)+len(owners)>MAX_ANNOTATIONS:
            raise ValueError("annotation budget")
        values=[]
        for ref in arr:
            a=ref.get_object()
            # This intentionally supports PDFs whose page annotations are flat text widgets only.
            values.append(field(a));owners.append(ref_id(ref))
            pointer=a.get("/P")
            if pointer is None or ref_id(pointer)!=ref_id(page.indirect_reference):
                bad_page.append(pos)
        pages.append(tuple(values))
    oc=Counter(owners); rc=Counter(registry)
    topology={"shared_widget_objects":sum(n>1 for n in oc.values()),
              "unregistered_widget_occurrences":sum(n for key,n in oc.items() if key not in rc),
              "unattached_registered_objects":sum(key not in oc for key in rc),
              "duplicate_registry_references":sum(n-1 for n in rc.values()),
              "duplicate_canonical_names":sum(n-1 for n in Counter(names).values()),
              "wrong_or_missing_page_pointer_positions":sorted(set(bad_page))}
    return pages,topology


def review(source,candidate,pin,selection,*,suffix_position=False):
    if not isinstance(source,bytes) or hashlib.sha256(source).hexdigest()!=pin:
        raise ValueError("approved source SHA-256 mismatch")
    reference,topology=inspect(source)
    if any(topology.values()):raise ValueError("ambiguous source widget ownership")
    expected,positions=select_pages(reference,selection)
    if suffix_position:
        expected=[tuple((f"{v[0]}__page_{i}",*v[1:]) for v in page) for i,page in enumerate(expected,1)]
    if not any(expected):raise ValueError("no selected text widgets")
    actual,diagnostics=inspect(candidate)
    wrong=[i for i,(a,b) in enumerate(zip(expected,actual),1) if a!=b]
    missing=list(range(len(actual)+1,len(expected)+1));extra=list(range(len(expected)+1,len(actual)+1))
    return {"matched":not (wrong or missing or extra or any(diagnostics.values())),
            "reference_page_positions":positions,"expected_widgets_per_page":[len(x) for x in expected],
            "actual_widgets_per_page":[len(x) for x in actual],"different_widget_positions":wrong,
            "missing_tail_positions":missing,"extra_tail_positions":extra,**diagnostics}


def main():
    from pypdf.errors import PyPdfError
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("candidate",type=Path)
    p.add_argument("--source-sha256",required=True);p.add_argument("--reference-pages",required=True)
    p.add_argument("--suffix-position",action="store_true",help="explicit name convention: original__page_N")
    a=p.parse_args()
    try:r=review(read_bytes(a.source),read_bytes(a.candidate),a.source_sha256,a.reference_pages,suffix_position=a.suffix_position)
    except (OSError,ValueError,InvalidOperation,PyPdfError) as exc:p.exit(2,f"Cannot verify: {type(exc).__name__}\n")
    print(json.dumps(r,sort_keys=True,indent=2))
    return 0 if r["matched"] else 1
if __name__=="__main__":raise SystemExit(main())
