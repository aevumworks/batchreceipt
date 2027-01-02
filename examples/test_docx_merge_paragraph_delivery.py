import io
import unittest
import zipfile
from docx_merge_paragraph_delivery import digest,verify

def package(row,columns=2):
    content=f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:tbl><w:tblGrid>{"<w:gridCol/>"*columns}</w:tblGrid><w:tr>{row}</w:tr></w:tbl></w:body></w:document>'
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w") as z:z.writestr("word/document.xml",content)
    return b.getvalue()
A="<w:p><w:r><w:t>ALPHA</w:t></w:r></w:p>"
B='<w:p><w:bookmarkStart w:id="2" w:name="Anchor"/><w:bookmarkEnd w:id="2"/></w:p>'
SPAN='<w:tcPr><w:gridSpan w:val="2"/></w:tcPr>'

class MergeDeliveryTest(unittest.TestCase):
    def test_standalone_xml_source_receipt(self):
        src=package(f"<w:tc>{A}</w:tc><w:tc>{B}</w:tc>")
        want=package(f"<w:tc>{SPAN}{A}{B}</w:tc>")
        self.assertEqual(verify(src,want,0,digest(src)),{"accepted":True,"columns":2,"meaningful_paragraphs":2})
        for bad in (package(f"<w:tc>{SPAN}{A}</w:tc>"),package(f"<w:tc>{SPAN}{B}{A}</w:tc>"),
                    package(f"<w:tc>{SPAN}{A}{B.replace('Anchor','Wrong')}</w:tc>"),
                    package(f"<w:tc>{A}{B}</w:tc>")):
            with self.assertRaises(ValueError):verify(src,bad,0,digest(src))
        with self.assertRaises(ValueError):verify(src,want,0,"0"*64)
