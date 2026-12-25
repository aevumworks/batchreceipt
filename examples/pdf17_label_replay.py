"""Replay the pinned W3C PDF17 example with one fictional appended page."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import pypdfium2 as pdfium
from pypdf import PdfWriter
from pypdf.constants import PageLabelStyle
from reportlab.pdfgen.canvas import Canvas

from pdf_merge_receipt import read_pages, compare, compare_with_labels

SOURCE_SHA256="a680a8e52b4a9a3df0ed9b45eefb0d116d8b9384d468b662e71a902e7a29f51a"


def labels(path):
    with pdfium.PdfDocument(path) as doc:
        return [doc.get_page_label(i) for i in range(len(doc))]


def replay(source,out):
    if source.stat().st_size>5_242_880 or hashlib.sha256(source.read_bytes()).hexdigest()!=SOURCE_SHA256:
        raise ValueError("expected the pinned public PDF17 teaching document")
    if labels(source)!=["i","ii","iii","iv","1"]:
        raise ValueError("unexpected source page labels")
    out.mkdir(exist_ok=False)
    raw,appendix,merged,control=[out/n for n in
                                ("appendix-raw.pdf","appendix.pdf","merged.pdf","labels-control.pdf")]
    c=Canvas(str(raw),pagesize=(200,200),invariant=True)
    c.drawString(20,100,"Fictional appendix")
    c.showPage();c.save()
    w=PdfWriter(clone_from=raw)
    w.set_page_label(0,0,style=PageLabelStyle.DECIMAL,prefix="A-",start=1)
    w.write(appendix)
    subprocess.run(["pdfunite",str(source),str(appendix),str(merged)],check=True)
    w=PdfWriter(clone_from=merged)
    w.set_page_label(0,3,style=PageLabelStyle.LOWERCASE_ROMAN,start=1)
    w.set_page_label(4,4,style=PageLabelStyle.DECIMAL,start=1)
    w.set_page_label(5,5,style=PageLabelStyle.DECIMAL,prefix="A-",start=1)
    w.write(control)
    refs=[source,appendix]
    expected=read_pages(refs,include_labels=True)
    actual=read_pages([merged],include_labels=True)
    corrected=read_pages([control],include_labels=True)
    return {"source_sha256":SOURCE_SHA256,"expected_labels":labels(source)+labels(appendix),
            "merged_labels":labels(merged),"control_labels":labels(control),
            "merged_visual_only":compare([x[:2] for x in expected],[x[:2] for x in actual]),
            "merged_label_receipt":compare_with_labels(expected,actual),
            "control_label_receipt":compare_with_labels(expected,corrected),
            "scope":"rendered sequence and navigation labels only; not accessibility conformance"}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("--out",required=True,type=Path)
    args=p.parse_args()
    print(json.dumps(replay(args.source,args.out),indent=2))
