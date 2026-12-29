import io,unittest
from zipfile import ZipFile
from examples.docx_table_width_receipt import review

def fixture(widths,margin=0,cell_widths=None):
    if cell_widths is None:cell_widths=widths
    cols=''.join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    cells=''.join(f'<w:tc><w:tcPr><w:tcW w:type="dxa" w:w="{w}"/></w:tcPr><w:p/></w:tc>' for w in cell_widths)
    xml=f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:tbl><w:tblPr/><w:tblGrid>{cols}</w:tblGrid><w:tr>{cells}</w:tr></w:tbl><w:sectPr><w:pgSz w:w="11520"/><w:pgMar w:left="{margin}" w:right="{margin}" w:gutter="0"/></w:sectPr></w:body></w:document>'
    f=io.BytesIO()
    with ZipFile(f,"w") as z:z.writestr("word/document.xml",xml)
    return f.getvalue()

class WidthTests(unittest.TestCase):
    def test_explicit_zero_is_not_missing(self):
        p={"page_width_twips":11520,"left_twips":0,"right_twips":0,"columns":2}
        self.assertTrue(review(fixture([5760,5760]),p)["matched"])
        self.assertFalse(review(fixture([4320,4320]),p)["matched"])
        self.assertFalse(review(fixture([5760,5760],cell_widths=[4320,5760]),p)["matched"])
        self.assertFalse(review(fixture([4320,4320],margin=1440),p)["matched"])
    def test_rounding(self):
        p={"page_width_twips":11520,"left_twips":0,"right_twips":0,"columns":7}
        self.assertTrue(review(fixture([1646]*7),p)["matched"])
        self.assertFalse(review(fixture([1645]*7),p)["matched"])
