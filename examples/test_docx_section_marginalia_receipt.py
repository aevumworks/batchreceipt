import hashlib
import importlib.util
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from examples.docx_section_marginalia_receipt import literal_digest,compare,inventory,W


class LiteralMarginaliaTests(unittest.TestCase):
    def test_run_segmentation_and_unsupported_field(self):
        def node(inner):
            return ET.fromstring(f'<w:hdr xmlns:w="{W}">{inner}</w:hdr>')
        a=node("<w:p><w:r><w:t>甲</w:t></w:r><w:r><w:t>乙</w:t></w:r></w:p>")
        b=node("<w:p><w:r><w:t>甲乙</w:t></w:r></w:p>")
        self.assertEqual(literal_digest(a,"header"),literal_digest(b,"header"))
        with self.assertRaises(ValueError):
            literal_digest(node("<w:p><w:r><w:instrText>PAGE</w:instrText></w:r></w:p>"),"header")


@unittest.skipUnless(importlib.util.find_spec("docx"),"native Word writer required")
class NativeMarginaliaTests(unittest.TestCase):
    def test_linked_section_header_footer_and_page_flags(self):
        from docx import Document
        from docx.enum.section import WD_SECTION
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);a=root/"a.docx";changed=root/"changed.docx";copy=root/"copy.docx";flags=root/"flags.docx";footer=root/"footer.docx"
            doc=Document()
            sec=doc.sections[0]
            sec.header.paragraphs[0].text="Report / approved"
            sec.footer.paragraphs[0].text="Internal reference"
            sec.first_page_header.paragraphs[0].text="Cover title"
            doc.add_paragraph("First body")
            sec=doc.add_section(WD_SECTION.NEW_PAGE)
            doc.add_paragraph("Second body")
            doc.save(a)
            for path,text in ((changed,"Updated report"),(copy,"Report / approved")):
                doc=Document(a);sec=doc.sections[1]
                sec.header.is_linked_to_previous=False
                sec.header.paragraphs[0].text=text
                doc.save(path)
            doc=Document(a);sec=doc.sections[1]
            sec.footer.is_linked_to_previous=False
            sec.footer.paragraphs[0].text="New internal reference"
            doc.save(footer)
            doc=Document(a);doc.sections[1].different_first_page_header_footer=True
            doc.settings.odd_and_even_pages_header_footer=True
            doc.save(flags)
            data=a.read_bytes();pin=hashlib.sha256(data).hexdigest()
            expected=inventory(data)
            self.assertEqual(expected["sections"][1]["roles"]["header_default"]["source_section"],0)
            self.assertEqual(expected["sections"][1]["roles"]["footer_default"]["source_section"],0)
            for p in (changed,copy,flags,footer):
                self.assertEqual([x.text for x in Document(a).paragraphs],[x.text for x in Document(p).paragraphs])
                self.assertFalse(compare(data,p.read_bytes(),pin)["matches"])
            self.assertEqual(compare(data,changed.read_bytes(),pin)["changed"],[
                {"section_ordinal":1,"fields":["header_default.source_section","header_default.literal_digest"]}])
            self.assertEqual(compare(data,copy.read_bytes(),pin)["changed"],[
                {"section_ordinal":1,"fields":["header_default.source_section"]}])
            self.assertEqual(compare(data,footer.read_bytes(),pin)["changed"],[
                {"section_ordinal":1,"fields":["footer_default.source_section","footer_default.literal_digest"]}])
            r=compare(data,flags.read_bytes(),pin)
            self.assertTrue(r["even_odd_changed"])
            self.assertEqual(r["changed"],[{"section_ordinal":1,"fields":["different_first_page"]}])
            self.assertTrue(compare(data,data,pin)["matches"])
            command=[sys.executable,"-B","-m","examples.docx_section_marginalia_receipt",
                     str(a),str(copy),"--require-approved-sha256",pin]
            cli=subprocess.run(command,capture_output=True,text=True)
            self.assertEqual(cli.returncode,1)
            self.assertNotIn("Report / approved",cli.stdout)
            command[5]=str(a)
            self.assertEqual(subprocess.run(command,capture_output=True).returncode,0)
            command[-1]="0"*64
            self.assertEqual(subprocess.run(command,capture_output=True).returncode,2)
            self.assertEqual(a.read_bytes(),data)

if __name__=="__main__":unittest.main()
