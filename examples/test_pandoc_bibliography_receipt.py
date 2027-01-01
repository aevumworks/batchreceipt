import hashlib,io,json,unittest,zipfile
from examples.pandoc_bibliography_receipt import review
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def docx(separator,body='Local title'):
    value=f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:pPr><w:pStyle w:val="Bibliography"/></w:pPr><w:r><w:t>[1]</w:t>{separator}<w:t>{body}</w:t></w:r></w:p></w:body></w:document>'
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:z.writestr('word/document.xml',value)
    return out.getvalue()

class BibTests(unittest.TestCase):
    def test_literal_and_native_tab_forms(self):
        plan=[{'label':'[1]','body':'Local title'}]
        for tab in ('<w:tab/>','<w:t>\t</w:t>'):
            self.assertTrue(review(docx(tab),plan)['accepted'])
            r=review(docx('<w:t> </w:t>'+tab),plan);self.assertFalse(r['accepted']);self.assertEqual(r['redundant_space_positions'],[0])
            self.assertFalse(review(docx(tab,'Wrong title'),plan)['accepted'])
    def test_native_capture_pins(self):
        for version,pin in [('39','225138d903c5f4360d878647ed6363c30bef5ee27250f144f8ac2d2e85c5a3f9'),('315','81663aa9b71678758724b42a79ec088b9496bc7a404dcbbff0f39f8b1c8ecb11')]:
            raw=(ROOT/f'pandoc-bib-{version}-observed.json').read_bytes();self.assertEqual(hashlib.sha256(raw).hexdigest(),pin);rows=json.loads(raw)['rows'];self.assertEqual(len(rows),12);self.assertEqual(sum(r['redundant_spaces'] for r in rows),64);self.assertTrue(all(r['plain_separator_present'] for r in rows))

if __name__=='__main__':unittest.main()
