from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
from examples.docx_template_kind import CT,DOTX,DOCX,convert,review

def template(path,kind=DOTX,external=False):
    types=f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Override PartName="/word/document.xml" ContentType="{kind}"/></Types>'
    rels='<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'
    with ZipFile(path,"w") as z:
        z.writestr(CT,types)
        z.writestr("_rels/.rels",rels)
        z.writestr("word/document.xml",'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body/></w:document>')
        if external:
            z.writestr("word/_rels/document.xml.rels",'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId2" TargetMode="External" Target="https://example.invalid"/></Relationships>')
    return sha256(path.read_bytes()).hexdigest()

class TemplateKindTests(unittest.TestCase):
    def test_exact_conversion(self):
        with TemporaryDirectory() as td:
            d=Path(td);src=d/"a.dotx";out=d/"b.docx";pin=template(src)
            self.assertTrue(convert(src,out,pin)["matched"])
            self.assertEqual(sha256(src.read_bytes()).hexdigest(),pin)
            self.assertTrue(review(src,out,pin)["matched"])
            with ZipFile(src) as a, ZipFile(out) as b:
                self.assertEqual(a.namelist(),b.namelist())
                self.assertEqual(a.read("word/document.xml"),b.read("word/document.xml"))
                self.assertIn(DOCX.encode(),b.read(CT))

    def test_rename_and_changed(self):
        with TemporaryDirectory() as td:
            d=Path(td);src=d/"a.dotx";out=d/"b.docx";pin=template(src)
            out.write_bytes(src.read_bytes())
            self.assertFalse(review(src,out,pin)["matched"])
            with self.assertRaises(FileExistsError):convert(src,out,pin)
            self.assertEqual(out.read_bytes(),src.read_bytes())

    def test_pin_and_non_template(self):
        with TemporaryDirectory() as td:
            d=Path(td);src=d/"a.docx";out=d/"b.docx";pin=template(src,DOCX)
            with self.assertRaises(ValueError):convert(src,out,pin)
            self.assertFalse(out.exists())
            pin=template(src)
            with self.assertRaises(ValueError):convert(src,out,"0"*64)
            self.assertFalse(out.exists())

    def test_external_unsupported(self):
        with TemporaryDirectory() as td:
            d=Path(td);src=d/"a.dotx";out=d/"b.docx";pin=template(src,external=True)
            with self.assertRaises(ValueError):convert(src,out,pin)
            self.assertFalse(out.exists())
