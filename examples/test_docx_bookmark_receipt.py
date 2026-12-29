import hashlib
import io
import unittest
from examples.docx_bookmark_receipt import compare,inventory
from examples.docx_hyperlink_receipt import compare as links_only

try:
    from docx import Document
    from docx.oxml.ns import nsdecls
    from docx.oxml.parser import parse_xml
except ImportError:
    Document=None

def data(doc):
    b=io.BytesIO();doc.save(b);return b.getvalue()

def fixture(mode,vertical=False,empty=False):
    doc=Document();w=nsdecls("w")
    doc.add_paragraph()._p.append(parse_xml(f'<w:hyperlink {w} w:anchor="Target"><w:r><w:t>Read target</w:t></w:r></w:hyperlink>'))
    table=doc.add_table(rows=2 if vertical else 1,cols=1 if vertical else 2)
    left,right=table.cell(0,0),table.cell(1,0) if vertical else table.cell(0,1)
    left.text="left";right.text="" if empty else "right"
    start=parse_xml(f'<w:bookmarkStart {w} w:id="1" w:name="Target"/>')
    end=parse_xml(f'<w:bookmarkEnd {w} w:id="1"/>')
    if mode=="cell":
        right.paragraphs[0]._p.addprevious(start);right._tc.append(end)
    else:
        q=right.paragraphs[0]._p;q.insert(0,start);q.append(end)
    return doc

@unittest.skipIf(Document is None,"python-docx required")
class NativeBookmarkTests(unittest.TestCase):
    def test_merge_keeps_literal_text_but_can_break_bookmark(self):
        for mode in ("cell","inline"):
            before=data(fixture(mode));doc=Document(io.BytesIO(before))
            texts=doc._element.xpath(".//w:t/text()")
            doc.tables[0].cell(0,0).merge(doc.tables[0].cell(0,1))
            delivered=data(doc)
            self.assertEqual(texts,Document(io.BytesIO(delivered))._element.xpath(".//w:t/text()"))
            pin=hashlib.sha256(before).hexdigest()
            self.assertTrue(links_only(before,delivered,pin)["matched"])
            r=compare(before,delivered,pin)
            self.assertEqual(r["matched"],mode=="inline")
            self.assertEqual(r["unresolved_delivered_links"],int(mode=="cell"))
    def test_vertical_merge_retains_markers_but_changes_range_or_continuation(self):
        for mode in ("cell","inline"):
            for empty in (False,True):
                before=data(fixture(mode,vertical=True,empty=empty));doc=Document(io.BytesIO(before))
                texts=doc._element.xpath(".//w:t/text()")
                doc.tables[0].cell(0,0).merge(doc.tables[0].cell(1,0))
                delivered=data(doc);pin=hashlib.sha256(before).hexdigest()
                self.assertEqual(texts,Document(io.BytesIO(delivered))._element.xpath(".//w:t/text()"))
                self.assertTrue(links_only(before,delivered,pin)["matched"])
                r=compare(before,delivered,pin)
                self.assertEqual(r["matched"],mode=="inline")
                self.assertEqual(r["missing_bookmarks"],0)
                self.assertEqual(r["unresolved_delivered_links"],0)
                self.assertEqual(r["changed_text_ranges"],int(mode=="cell" and not empty))
                self.assertEqual(r["changed_continuation_contexts"],int(mode=="cell"))
                self.assertEqual(r["delivered_continuation_bookmarks"],int(mode=="cell"))

    def test_existing_name_may_resolve_to_different_literal_range(self):
        doc=fixture("inline");a=data(doc)
        doc.tables[0].cell(0,1).paragraphs[0].runs[0].text="different"
        b=data(doc);r=compare(a,b,hashlib.sha256(a).hexdigest())
        self.assertEqual(r["changed_text_ranges"],1)
        self.assertEqual(r["unresolved_delivered_links"],0)
        self.assertFalse(r["matched"])
    def test_unpaired_duplicate_and_bad_approved(self):
        d=fixture("inline");a=data(d)
        d._element.xpath(".//w:bookmarkEnd")[0].getparent().remove(d._element.xpath(".//w:bookmarkEnd")[0])
        with self.assertRaises(ValueError):inventory(data(d))
        d=fixture("inline");p=d.add_paragraph()
        p._p.append(parse_xml(f'<w:bookmarkStart {nsdecls("w")} w:id="2" w:name="Target"/>'))
        p._p.append(parse_xml(f'<w:bookmarkEnd {nsdecls("w")} w:id="2"/>'))
        with self.assertRaises(ValueError):inventory(data(d))
        with self.assertRaises(ValueError):compare(a,a,"0"*64)
if __name__=="__main__":unittest.main()
