import hashlib,io,json,unittest,zipfile
from pathlib import Path
from examples.office_picture_alt_receipt import review
ROOT=Path(__file__).resolve().parent

def pptx(parts):
    xml='<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:cSld><p:spTree>'+''.join('<p:pic><p:nvPicPr><p:cNvPr '+part+'/></p:nvPicPr></p:pic>' for part in parts)+'</p:spTree></p:cSld></p:sld>'
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:z.writestr('ppt/slides/slide1.xml',xml)
    return out.getvalue()

class AltTests(unittest.TestCase):
    def test_explicit_order_absence_and_empty(self):
        expectations=['Blue','红色']
        self.assertTrue(review(pptx(['descr="Blue"','descr="红色"']),'pptx',expectations)['accepted'])
        self.assertEqual(review(pptx(['descr="红色"','descr="Blue"']),'pptx',expectations)['different_description_positions'],[0,1])
        self.assertEqual(review(pptx(['descr="Blue"']),'pptx',expectations)['missing_pictures'],1)
        self.assertEqual(review(pptx(['title="Blue"','descr="红色"']),'pptx',expectations)['absent_description_positions'],[0])
        self.assertTrue(review(pptx(['descr=""']),'pptx',[''])['accepted'])
        self.assertFalse(review(pptx(['']),'pptx',[''])['accepted'])
    def test_native_pins(self):
        for version,pin in [('39','031bee228be99e8b860a28634bb7df0414144b8886a05a363ba61a0cf67157aa'),('315','43e9f2ffde27cd70c6c05083f431eac88073f107f573e45caefb2c9976bef590')]:
            raw=(ROOT/f'pandoc-alt-{version}-observed.json').read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),pin)
            rows=json.loads(raw)['rows'];self.assertEqual(len(rows),24)
            self.assertEqual(sum(r['receipt']['accepted'] for r in rows),12)
            self.assertEqual(sum(r['receipt']['missing_pictures'] for r in rows),6)
            self.assertEqual(sum('media-locator' in r['description_kinds'] for r in rows),6)
if __name__=='__main__':unittest.main()
