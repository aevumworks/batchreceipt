"""Synthetic document creation fallback, no external input."""
import io, json, hashlib
import xml.etree.ElementTree as ET
from zipfile import ZipFile
import docx
from examples.docx_table_layout_receipt import compare
from docx.enum.style import WD_STYLE_TYPE
W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
def package(doc):
    b=io.BytesIO();doc.save(b);return b.getvalue()
def roster(raw):
    with ZipFile(io.BytesIO(raw)) as z:
        root=ET.fromstring(z.read("word/document.xml"))
    return [(c.tag.removeprefix(W), "".join(x.text or "" for x in c.iter(W+"t"))) for c in root.find(W+"body") if c.tag in (W+"p",W+"tbl")]
def build(kind,style,mode,offset,size):
    doc=docx.Document()
    doc.styles.add_style("FixtureTable",WD_STYLE_TYPE.TABLE)
    doc.styles.add_style("FixtureParagraph",WD_STYLE_TYPE.PARAGRAPH)
    for i in range(offset):
        doc.add_paragraph(f"prefix-{i}")
    doc.add_table(rows=1,cols=1).cell(0,0).text="existing"
    approved_prefix=roster(package(doc))
    correct_type=WD_STYLE_TYPE.TABLE if kind=="table" else WD_STYLE_TYPE.PARAGRAPH
    def insert(style):
        if kind=="table":
            t=doc.add_table(rows=size,cols=2,style=style);t.cell(0,0).text="value";return t
        return doc.add_paragraph(text="value",style=style)
    failed=False
    before=roster(package(doc))
    if mode=="preflight":
        if style is not None:
            try:
                if doc.styles[style].type!=correct_type:raise ValueError("wrong style type")
            except (KeyError,ValueError):
                failed=True;style=None
        insert(style)
        after_attempt=before if failed else roster(package(doc))
    else:
        try:
            insert(style)
            after_attempt=roster(package(doc))
        except (KeyError,ValueError):
            failed=True;after_attempt=roster(package(doc));insert(None)
    raw=package(doc)
    observed=roster(raw)
    expected=approved_prefix+[(("tbl" if kind=="table" else "p"),"value")]
    return {"style_failed":failed,"partial_mutation":failed and after_attempt!=before,"matched":observed==expected,"expected_blocks":len(expected),"observed_blocks":len(observed),"extra_empty":sum(t=="" for k,t in observed)-sum(t=="" for k,t in expected)}, raw
def main():
    out={}
    for kind in ("table","paragraph"):
        for style_kind,style in (("default",None),("valid","FixtureTable" if kind=="table" else "FixtureParagraph"),("missing","FixtureMissing"),("wrong-type","FixtureParagraph" if kind=="table" else "FixtureTable")):
            for offset in (0,2,5):
                for size in (1,3,5):
                    key=f"{kind}:{style_kind}:{offset}:{size}"
                    # Independently create the intended single delivery, with no failed insertion.
                    _, approved=build(kind,None,"native",offset,size)
                    pin=hashlib.sha256(approved).hexdigest()
                    out[key]={}
                    for mode in ("native","preflight"):
                        row,raw=build(kind,style,mode,offset,size)
                        old=compare(approved,raw,pin)
                        new=compare(approved,raw,pin,include_body_order=True)
                        assert new["matched"]==row["matched"], (key,mode,new,row)
                        assert old["matched"]==(row["matched"] or kind=="paragraph"), (key,mode,old,row)
                        row.update({"row_receipt_matched":old["matched"],"body_order_receipt_matched":new["matched"]})
                        out[key][mode]=row
    return {"version":docx.__version__,"candidate_deliveries":len(out)*2,"cases":out}
if __name__=="__main__":print(json.dumps(main(),sort_keys=True,indent=2))
