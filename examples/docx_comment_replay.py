"""Actual python-docx comments and paragraph rewrites with equal literal body text."""
import hashlib,io,json
from docx import Document
from examples.docx_comment_receipt import compare

def fixture(mode):
    d=Document();p=d.add_paragraph();left=p.add_run("Review ");right=p.add_run("that draft" if mode=="anchor_text" else "this draft")
    d.add_comment(left if mode=="moved" else right,text="Changed note" if mode=="changed" else "Check figure",author="Reviewer",initials="R")
    if mode=="rewrite":p.text=p.text
    b=io.BytesIO();d.save(b);return b.getvalue()

def run():
    rows=[];a=fixture("exact");text=Document(io.BytesIO(a)).paragraphs[0].text
    for mode in ("exact","moved","changed","rewrite","anchor_text"):
        b=fixture(mode);literal=Document(io.BytesIO(b)).paragraphs[0].text
        r=compare(a,b,hashlib.sha256(a).hexdigest())
        rows.append({"mode":mode,"literal_equal":text==literal,**r})
    return {"cases":rows}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
