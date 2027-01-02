"""Generate a tiny fixed-source DOCX merge receipt trial from invented content."""
import io
from pathlib import Path
import sys
import zipfile
from docx import Document
from docx.oxml.ns import qn
from docx_merge_paragraph_native import saved,retained_merge
from docx_merge_paragraph_delivery import digest,verify

def pack(entries, compression=zipfile.ZIP_DEFLATED):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",compression=compression) as z:
        for name,data in sorted(entries.items()):
            info=zipfile.ZipInfo(name,(2020,1,1,0,0,0))
            info.compress_type=compression
            info.create_system=3;info.external_attr=0o100644<<16
            z.writestr(info,data)
    return b.getvalue()

def normalize(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:return pack({name:z.read(name) for name in z.namelist()})

def build():
    # Minimal three-part starting OPC package; native python-docx reads and saves
    # all five delivered candidates. No external documents or links.
    w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    seed=pack({
        "[Content_Types].xml":b'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        "_rels/.rels":b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/document.xml":f'''<w:document xmlns:w="{w}"><w:body><w:p><w:r><w:t>Invented fixture</w:t></w:r></w:p><w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="1440"/><w:gridCol w:w="1440"/><w:gridCol w:w="1440"/></w:tblGrid><w:tr>
<w:tc><w:tcPr><w:tcW w:w="1440" w:type="dxa"/></w:tcPr><w:p><w:r><w:t>ALPHA</w:t></w:r></w:p></w:tc>
<w:tc><w:tcPr><w:tcW w:w="1440" w:type="dxa"/></w:tcPr><w:p><w:hyperlink w:anchor="Anchor"><w:r><w:t>LOCAL LINK</w:t></w:r></w:hyperlink></w:p></w:tc>
<w:tc><w:tcPr><w:tcW w:w="1440" w:type="dxa"/></w:tcPr><w:p><w:bookmarkStart w:id="2" w:name="Anchor"/><w:bookmarkEnd w:id="2"/></w:p></w:tc>
</w:tr></w:tbl><w:sectPr/></w:body></w:document>'''.encode()})
    original=normalize(saved(Document(io.BytesIO(seed))))
    pin=digest(original)
    native=Document(io.BytesIO(original));native.tables[0].cell(0,0).merge(native.tables[0].cell(0,2))
    raw=normalize(saved(native))
    correct=normalize(retained_merge(original,0))
    reordered=Document(io.BytesIO(correct));cell=reordered.tables[0].cell(0,0);cell._tc.append(cell._tc.p_lst[0])
    wrongspan=Document(io.BytesIO(correct));wrongspan.tables[0].cell(0,0)._tc.tcPr.gridSpan.set(qn("w:val"),"2")
    candidates={"correct.docx":correct,"raw-native.docx":raw,"wrong-order.docx":normalize(saved(reordered)),"wrong-span.docx":normalize(saved(wrongspan))}
    for name,data in candidates.items():
        try:ok=verify(original,data,0,pin)["accepted"]
        except ValueError:ok=False
        assert ok==(name=="correct.docx"),name
    text=f"""# Verify a DOCX table merge without installing python-docx

This is a tiny invented source document with three cells, ordinary text,
a local hyperlink and a bookmark. It is a native python-docx saved
minimal package, not a production document or rendering test.

From this extracted directory, using Python 3.10+, run:

    python -S -B docx_merge_paragraph_delivery.py verify source.docx correct.docx --table-index 0 --source-sha256 {pin}
    python -S -B docx_merge_paragraph_delivery.py verify source.docx raw-native.docx --table-index 0 --source-sha256 {pin}
    python -S -B docx_merge_paragraph_delivery.py verify source.docx wrong-order.docx --table-index 0 --source-sha256 {pin}
    python -S -B docx_merge_paragraph_delivery.py verify source.docx wrong-span.docx --table-index 0 --source-sha256 {pin}

Expected: exit 0 for correct; exit 2 for each other output.
The verifier checks ordered meaningful paragraph subtrees and merged span
against the pinned source. It does not certify relationship/rendering or
the rest of the package.

Optional: to produce a fresh output, install python-docx and change the
first command from verify to produce and correct.docx to new.docx.
Existing outputs cannot be overwritten.
"""
    root=Path(__file__).resolve().parent
    return pack({"README.md":text.encode(),"source.docx":original,**candidates,
                 **{name:(root/name).read_bytes() for name in ("docx_merge_paragraph_delivery.py","docx_merge_paragraph_native.py")}})
if __name__=="__main__":
    with open(sys.argv[1],"xb") as out:out.write(build())
