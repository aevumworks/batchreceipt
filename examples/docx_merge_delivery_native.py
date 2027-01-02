"""Actual python-docx source/candidate/receipt controls; no user documents."""
import io
import itertools
import json
from pathlib import Path
import tempfile
import docx
from docx import Document
from docx.oxml.ns import nsdecls,qn
from docx.oxml.parser import parse_xml
from docx_merge_paragraph_native import saved
from docx_merge_paragraph_delivery import digest,produce,verify

def replay():
    rows=[]
    cases={
        "hyperlink":'<w:hyperlink><w:r><w:t>LINK</w:t></w:r></w:hyperlink>',
        "bookmark":'<w:bookmarkStart w:id="3" w:name="Fixture"/><w:bookmarkEnd w:id="3"/>',
        "styled_empty":"<w:pPr><w:keepNext/></w:pPr>",
        "ordinary":"<w:r><w:t>PLAIN</w:t></w:r>",
    }
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)
        for kind,pos in itertools.product(cases,range(3)):
            doc=Document();doc.add_paragraph("Independent fixture");t=doc.add_table(rows=1,cols=3)
            for i,c in enumerate(t.rows[0].cells):
                if i!=pos:c.paragraphs[0].text="CELL"+str(i)
            q=parse_xml(f'<w:p {nsdecls("w")}>{cases[kind]}</w:p>')
            for c in list(q):t.cell(0,pos).paragraphs[0]._p.append(c)
            raw=saved(doc);src=p/"source.docx";src.write_bytes(raw);pin=digest(raw);out=p/"fixed.docx"
            t.cell(0,0).merge(t.cell(0,2));native=saved(doc)
            try:verify(raw,native,0,pin);raw_ok=True
            except ValueError:raw_ok=False
            r=produce(src,out,0,pin);assert r["accepted"] and verify(raw,out.read_bytes(),0,pin)==r
            before=out.read_bytes()
            try:produce(src,out,0,pin)
            except FileExistsError:pass
            else:raise AssertionError("overwrote existing")
            for source,index,badpin in ((raw,0,"0"*64),(raw,1,pin)):
                try:verify(source,before,index,badpin)
                except ValueError:pass
                else:raise AssertionError("wrong pin/index accepted")
            for change in ("span","order"):
                altered=Document(io.BytesIO(before));cell=altered.tables[0].cell(0,0)
                if change=="span":cell._tc.tcPr.gridSpan.set(qn("w:val"),"2")
                else:
                    paragraphs=cell._tc.p_lst
                    cell._tc.append(paragraphs[0])
                try:verify(raw,saved(altered),0,pin)
                except ValueError:pass
                else:raise AssertionError("wrong "+change+" accepted")
            assert src.read_bytes()==raw and out.read_bytes()==before
            out.unlink()
            rows.append(dict(kind=kind,position=pos,native_accepted=raw_ok,staged_accepted=True,overwrite_refused=True,wrong_pin_and_index_refused=True,wrong_span_and_order_refused=True))
    return dict(version=docx.__version__,cases=rows)
if __name__=="__main__":print(json.dumps(replay(),indent=2))
