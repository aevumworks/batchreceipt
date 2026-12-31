"""Native table-cell merge of fictional plain-text content controls."""
import hashlib
import io
import json
from itertools import product
from examples.docx_content_control_receipt import compare


def build(direction, side, padding, mode):
    import docx
    from docx.oxml.parser import parse_xml
    from docx.oxml.ns import nsdecls
    doc = docx.Document()
    t = doc.add_table(rows=2 if direction == "vertical" else 1,
                      cols=2 if direction == "horizontal" else 1)
    first, second = t.cell(0, 0), t.cell(1, 0) if direction == "vertical" else t.cell(0, 1)
    cells = (first, second)
    for i, c in enumerate(cells):
        if i != side:
            c.text = "ordinary"
        else:
            p = c.paragraphs[0]
            if padding == "direct":
                p.add_run("prefix")
            elif padding == "earlier":
                p.add_run("earlier")
                p = c.add_paragraph()
            p._p.append(parse_xml(f'<w:sdt {nsdecls("w")}><w:sdtPr><w:id w:val="17"/><w:tag w:val="fixture"/><w:alias w:val="plain"/><w:text/></w:sdtPr><w:sdtContent><w:r><w:t>CONTROL</w:t></w:r></w:sdtContent></w:sdt>'))
    def package():
        b=io.BytesIO()
        doc.save(b)
        return b.getvalue()
    approved = package()
    if mode == "native":
        first.merge(second)
    elif mode == "control":
        # Add an ordinary direct whitespace run in the control-only paragraph.
        # This documents a controlled producer route, not a change to the source.
        for p in cells[side].paragraphs:
            if p._p.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}sdt") is not None and not p.runs:
                p.add_run(" ")
        first.merge(second)
    return approved, package()


def replay():
    import docx
    results=[]
    for direction,side,padding,mode in product(("horizontal","vertical"),(0,1),("only","direct","earlier"),("native","control")):
        a,b=build(direction,side,padding,mode)
        r=compare(a,b,hashlib.sha256(a).hexdigest())
        results.append(dict(direction=direction,side=side,padding=padding,mode=mode,**r))
    return {"python_docx":docx.__version__,"rows":results}


if __name__ == "__main__":
    print(json.dumps(replay(),sort_keys=True,indent=2))
