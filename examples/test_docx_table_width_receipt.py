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
    def test_explicit_columns_distinguish_wrong_agreeing_vectors_and_narrow_width(self):
        plan={"column_widths_twips":[1920,4080,5520],"column_tolerance_twips":4}
        legacy={"page_width_twips":11520,"left_twips":0,"right_twips":0,"columns":3}
        wrong=fixture([3840,3840,3840])
        self.assertTrue(review(wrong,legacy)["matched"])
        self.assertFalse(review(wrong,plan)["matched"])
        self.assertTrue(review(fixture([1920,4080,5520],cell_widths=[1916,4080,5516]),plan)["matched"])
        r=review(fixture([1920,4080,5520],cell_widths=[1915,4080,5520]),plan)
        self.assertTrue(r["grid_columns_matched"])
        self.assertFalse(r["cell_columns_matched"])
        self.assertTrue(review(fixture([100,200,300]),{"column_widths_twips":[100,200,300],"column_tolerance_twips":0})["matched"])
        self.assertFalse(review(fixture([100,200]),plan)["matched"])
        for bad in (dict(plan,column_widths_twips=[True]),dict(plan,column_tolerance_twips=21),dict(plan,column_widths_twips=[])):
            with self.assertRaises(ValueError):review(wrong,bad)
    def test_vector_check_does_not_certify_indentation(self):
        raw=fixture([5760,5760])
        target=io.BytesIO()
        with ZipFile(io.BytesIO(raw)) as source, ZipFile(target,"w") as z:
            xml=source.read("word/document.xml").replace(b"<w:tblPr/>", b'<w:tblPr><w:tblInd w:w="4.0" w:type="dxa"/></w:tblPr>')
            z.writestr("word/document.xml",xml)
        plan={"column_widths_twips":[5760,5760],"column_tolerance_twips":0}
        self.assertTrue(review(target.getvalue(),plan)["matched"])
        with self.assertRaises(ValueError):
            review(target.getvalue(),{"page_width_twips":11520,"left_twips":0,"right_twips":0,"columns":2})
