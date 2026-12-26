"""Named-reader replay of the PDF Association's pinned G2_06 example; no download."""
import argparse
from contextlib import closing
import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path
import subprocess
import sys

from .pdf_merge_receipt import read_pages,compare_with_text
from .pdf_tag_text_receipt import inspect_structure

SHA="d7de1e10e633b7e6b5e93d7c45c9153e225eee5ae1e961186b93ae21d00025f0"
EXPECTED="Available 24/7, you can book an appointment online."
RAW_PREFIX="Availal;!e 24/7, you c;m book an appointroP.nt online"


def phrase_evidence(text):
    expected=EXPECTED in text
    raw=RAW_PREFIX in text
    return {"nonempty":bool(text.strip()),"expected_phrase":expected,"raw_ocr_prefix":raw,
            "selected_phrase_matches":expected and not raw}


def pin(path):
    with path.open("rb") as stream:
        raw=stream.read(45374)
    if len(raw)!=45373 or hashlib.sha256(raw).hexdigest()!=SHA:
        raise ValueError("expected exact PDF Association example bytes from linked commit")


def actual_text_spans(reader):
    from pypdf.generic import DictionaryObject,ArrayObject,IndirectObject
    count=0;found=[];seen=set()
    def visit(value,depth=0):
        nonlocal count
        count+=1
        if depth>32 or count>1000:
            raise ValueError("tag structure budget exceeded")
        if isinstance(value,IndirectObject):
            key=(value.idnum,value.generation)
            if key in seen:raise ValueError("repeated indirect tag node")
            seen.add(key);value=value.get_object()
        if isinstance(value,DictionaryObject):
            if "/ActualText" in value:
                found.append((str(value.get("/S")),str(value["/ActualText"])))
            if "/K" in value:visit(value["/K"],depth+1)
        elif isinstance(value,ArrayObject):
            for child in value:visit(child,depth+1)
    visit(reader.trailer["/Root"].raw_get("/StructTreeRoot"))
    return {"actualtext_nodes":len(found),"correct_span_nodes":sum(tag=="/Span" and text==EXPECTED
                                                                  for tag,text in found)}


def replay(path):
    pin(path)
    import pymupdf,pypdfium2 as pdfium,pypdf
    with pymupdf.open(path) as doc:
        if len(doc)!=1:raise ValueError("expected one physical page")
        mupdf_default=doc[0].get_text()
        mupdf_ignore=doc[0].get_text(flags=pymupdf.TEXTFLAGS_TEXT|pymupdf.TEXT_IGNORE_ACTUALTEXT)
    with pdfium.PdfDocument(path) as doc,closing(doc[0]) as page,closing(page.get_textpage()) as tp:
        pdfium_text=tp.get_text_range()
    reader=pypdf.PdfReader(path)
    pypdf_text=reader.pages[0].extract_text()
    pop=subprocess.run(["pdftotext","-enc","UTF-8",str(path.resolve()),"-"],capture_output=True,check=True,timeout=20)
    if len(pop.stdout)>1024*1024 or pop.stderr.strip():raise ValueError("Poppler text result unavailable")
    version=subprocess.run(["pdftotext","-v"],capture_output=True,check=True,timeout=20).stderr.decode().splitlines()[0]
    tag_version=subprocess.run(["pdfinfo","-v"],capture_output=True,check=True,timeout=20).stderr.decode().splitlines()[0]
    tagged=inspect_structure(path)
    reference=read_pages([path],include_text=True)
    result={"sha256":SHA,"readers":{
        "pymupdf_default":{"version":pymupdf.VersionBind,**phrase_evidence(mupdf_default)},
        "pymupdf_ignore_actualtext":{"version":pymupdf.VersionBind,**phrase_evidence(mupdf_ignore)},
        "pdfium":{"version":metadata.version("pypdfium2"),**phrase_evidence(pdfium_text)},
        "pypdf":{"version":pypdf.__version__,**phrase_evidence(pypdf_text)},
        "poppler_pdftotext":{"version":version,**phrase_evidence(pop.stdout.decode("utf-8"))},
        "poppler_pdfinfo_struct_text":{"version":tag_version,**phrase_evidence(tagged)}},
        "declared_tag_replacement":actual_text_spans(reader),
        "same_document_pdfium_pair_matches":compare_with_text(reference,read_pages([path],include_text=True))["matched"],
        "same_document_poppler_structure_matches":tagged==inspect_structure(path)}
    pin(path)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf",type=Path)
    args=parser.parse_args()
    try: print(json.dumps(replay(args.pdf),indent=2,sort_keys=True))
    except (OSError,ValueError,RuntimeError,ImportError,subprocess.SubprocessError) as exc:
        print(f"Replay unavailable: {type(exc).__name__}",file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":raise SystemExit(main())
