"""Reproduce a synthetic bilingual table and verify actual cell extraction."""
import argparse,hashlib,json,tempfile
from pathlib import Path
import pymupdf as p
from examples.pdf_cell_text_receipt import capture,review

MATRIX=[["ID","Description","Amount"],["0007","VALUE قيمة","12.34"],["0008","VALUE كتاب","12.34"],["0009","VALUE مدينة","12.34"]]

def generate(path):
    if path.exists(): raise FileExistsError(path)
    doc=p.open();page=doc.new_page(width=600,height=400)
    for r,row in enumerate(MATRIX):
        for c,cell in enumerate(row):
            rect=p.Rect(40+c*170,40+r*58,40+(c+1)*170,40+(r+1)*58)
            page.draw_rect(rect,color=(0,0,0),width=1)
            page.insert_htmlbox(p.Rect(rect.x0+4,rect.y0+3,rect.x1-4,rect.y1-3),
                                f'<p dir="ltr">{cell}</p>',css='p {font-family: sans-serif; font-size: 12pt; margin:0;}')
    doc.save(path);doc.close()

def observe(path):
    old=hashlib.sha256(path.read_bytes()).hexdigest()
    table,clip=capture(path,0,0)
    assert old==hashlib.sha256(path.read_bytes()).hexdigest()
    return {"pymupdf":p.VersionBind,"approved":MATRIX,"table":table,"cell_rectangle":clip,
                "exact_table":review(MATRIX,table),"exact_rectangle":review(MATRIX,clip),
                "presentation_table":review(MATRIX,table,True),"presentation_rectangle":review(MATRIX,clip,True),
                "input_unchanged":True}

def replay():
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/"table.pdf"
        generate(path)
        return observe(path)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--generate",type=Path)
    modes.add_argument("--pdf",type=Path)
    args=parser.parse_args()
    if args.generate:
        generate(args.generate)
        result=observe(args.generate)
    elif args.pdf:
        result=observe(args.pdf)
    else:
        result=replay()
    print(json.dumps(result,ensure_ascii=True,sort_keys=True,indent=2))
