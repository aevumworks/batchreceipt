"""Conservative same-row merge adapter for meaningful paragraph retention."""
import io
import itertools
import json
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn, nsdecls
from docx.oxml.parser import parse_xml
from lxml import etree

def snapshot(paragraphs):
    # Compare complete meaningful paragraph subtrees, in original order.
    return [etree.tostring(p,method="c14n",exclusive=True) for p in paragraphs if len(p) or p.attrib or p.text]

def retained_merge(source,table_index):
    """Return staged DOCX bytes; original bytes and package stay untouched.

    This deliberately accepts only a full one-row, initially unmerged table
    containing direct paragraph blocks. It is not a general OOXML editor.
    """
    doc=Document(io.BytesIO(source))
    table=doc.tables[table_index]
    if len(table.rows)!=1 or len(table.columns)<2:raise ValueError("one complete row required")
    cells=table.rows[0].cells
    if len(cells)!=len(table.columns) or len({c._tc for c in cells})!=len(cells):raise ValueError("unmerged cells required")
    paragraphs=[]
    for c in cells:
        if any(e.tag not in {qn("w:tcPr"),qn("w:p")} for e in c._tc):raise ValueError("direct paragraph blocks only")
        props=c._tc.tcPr
        if props is not None and any(props.find(qn(tag)) is not None for tag in ("w:gridSpan","w:vMerge","w:hMerge")):raise ValueError("unmerged cells required")
        paragraphs.extend(c._tc.p_lst)
    expected=snapshot(paragraphs);markers=[]
    for p in paragraphs:
        if (len(p) or p.attrib or p.text) and not p.r_lst:
            marker=OxmlElement("w:r");p.append(marker);markers.append(marker)
    merged=cells[0].merge(cells[-1])
    for marker in markers:
        parent=marker.getparent()
        if parent is None:raise ValueError("marker lost")
        parent.remove(marker)
    if snapshot(merged._tc.p_lst)!=expected:raise ValueError("meaningful paragraph content changed")
    out=io.BytesIO();doc.save(out);raw=out.getvalue()
    actual=Document(io.BytesIO(raw)).tables[table_index].rows[0].cells[0]
    if snapshot(actual._tc.p_lst)!=expected:raise ValueError("reopened paragraph content changed")
    return raw

def saved(doc):
    b=io.BytesIO();doc.save(b);return b.getvalue()

def replay():
    import docx
    tags={
        "hyperlink":"<w:hyperlink><w:r><w:t>LINK</w:t></w:r></w:hyperlink>",
        "sdt":"<w:sdt><w:sdtPr/><w:sdtContent><w:r><w:t>CONTROL</w:t></w:r></w:sdtContent></w:sdt>",
        "insertion":'<w:ins w:id="7" w:author="fixture"><w:r><w:t>INSERT</w:t></w:r></w:ins>',
        "bookmark":'<w:bookmarkStart w:id="3" w:name="Marker"/><w:bookmarkEnd w:id="3"/>',
        "styled_empty":'<w:pPr><w:keepNext/></w:pPr>',
        "ordinary":"<w:r><w:t>PLAIN</w:t></w:r>",
    }
    cases=[]
    for kind,pos,n in itertools.product(tags,range(3),(1,2)):
        doc=Document();t=doc.add_table(rows=1,cols=3)
        for i,c in enumerate(t.rows[0].cells):
            if i!=pos:c.paragraphs[0].text="CELL"+str(i)
        p=t.cell(0,pos).paragraphs[0]._p
        wrap=parse_xml(f'<w:p {nsdecls("w")}>{tags[kind]}</w:p>')
        for child in list(wrap):p.append(child)
        if n==2:t.cell(0,pos).add_paragraph("SECOND")
        expected=snapshot([p for c in t.rows[0].cells for p in c._tc.p_lst])
        src=saved(doc)
        t.cell(0,0).merge(t.cell(0,2))
        raw_doc=Document(io.BytesIO(saved(doc)))
        raw_ok=snapshot(raw_doc.tables[0].cell(0,0)._tc.p_lst)==expected
        fixed=Document(io.BytesIO(retained_merge(src,0)))
        assert snapshot(fixed.tables[0].cell(0,0)._tc.p_lst)==expected
        cases.append(dict(kind=kind,position=pos,paragraphs=n,raw_retained=raw_ok,staged_retained=True))
    nested=Document();nested.add_table(rows=1,cols=2).cell(0,1).add_table(rows=1,cols=1)
    merged=Document();t=merged.add_table(rows=1,cols=3);t.cell(0,0).merge(t.cell(0,1))
    for bad in (nested,merged):
        try:retained_merge(saved(bad),0)
        except ValueError:pass
        else:raise AssertionError("unsupported table accepted")
    return dict(version=docx.__version__,cases=cases)
if __name__=="__main__":print(json.dumps(replay(),indent=2))
