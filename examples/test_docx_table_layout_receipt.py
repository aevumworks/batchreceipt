import hashlib
import io
import unittest
from zipfile import ZipFile

from examples.docx_table_layout_receipt import compare, inventory


def document(rows):
    xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:tbl>' + rows + '</w:tbl></w:body></w:document>'
    output = io.BytesIO()
    with ZipFile(output, "w") as z:
        z.writestr("word/document.xml", xml)
    return output.getvalue()


def row(text, flags=""):
    return f"<w:tr><w:trPr>{flags}</w:trPr><w:tc><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:tc></w:tr>"


class TableLayoutTests(unittest.TestCase):
    def check(self, a, b):
        return compare(a, b, hashlib.sha256(a).hexdigest())

    def test_equivalent_explicit_aliases(self):
        a = document(row("H", "<w:tblHeader/><w:cantSplit w:val='off'/>"))
        b = document(row("H", "<w:tblHeader w:val='1'/><w:cantSplit w:val='false'/>"))
        self.assertTrue(self.check(a, b)["matched"])
        self.assertFalse(self.check(a, document(row("H", "<w:tblHeader/>")))["matched"])

    def test_same_text_and_counts_missing_flags(self):
        a = document(row("H", "<w:tblHeader/>") + row("D", "<w:cantSplit/>"))
        b = document(row("H") + row("D"))
        result = self.check(a, b)
        self.assertFalse(result["matched"])
        self.assertEqual(result["approved_rows"], result["delivered_rows"])
        self.assertEqual([x["row"] for x in result["changed_rows"]], [1, 2])
        self.assertTrue(all(x["row_text_matched"] for x in result["changed_rows"]))

    def test_binding_and_invalid_scope(self):
        a = document(row("H", "<w:tblHeader/>") + row("D"))
        b = document(row("D", "<w:tblHeader/>") + row("H"))
        self.assertFalse(self.check(a, b)["matched"])
        for flags in ("<w:tblHeader w:val='maybe'/>", "<w:tblHeader/><w:tblHeader/>"):
            with self.assertRaises(ValueError):
                inventory(document(row("A", flags)))
        with self.assertRaises(ValueError):
            inventory(document(row("A").replace("</w:tc>", "<w:tbl>" + row("B") + "</w:tbl></w:tc>")))
        with self.assertRaises(ValueError):
            compare(a, b, "0" * 64)

    def test_optional_body_order_catches_extra_and_reordered_paragraphs(self):
        def p(text):
            return f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"
        def wrap(prefix, suffix):
            raw = document(row("A"))
            with ZipFile(io.BytesIO(raw)) as z:
                xml = z.read("word/document.xml").decode()
            target = io.BytesIO()
            with ZipFile(target, "w") as z:
                z.writestr("word/document.xml", xml.replace("<w:tbl>", prefix+"<w:tbl>").replace("</w:tbl>", "</w:tbl>"+suffix))
            return target.getvalue()
        approved = wrap(p("before"), p("after"))
        pin = hashlib.sha256(approved).hexdigest()
        self.assertTrue(compare(approved,approved,pin,include_body_order=True)["matched"])
        for bad in (wrap(p("before")+p("before"),p("after")),
                    wrap(p("before")+p("after"),""),
                    wrap(p("before"),p("altered")),
                    wrap(p("before")+p(""),p("after"))):
            self.assertTrue(compare(approved,bad,pin)["matched"])
            r=compare(approved,bad,pin,include_body_order=True)
            self.assertFalse(r["matched"])
            self.assertFalse(r["body_order_matched"])
        with self.assertRaises(ValueError):
            compare(approved,wrap("<w:sdt/>",""),pin,include_body_order=True)

try:
    from docx import Document
    from docx.oxml import OxmlElement
except ImportError:
    Document = None


@unittest.skipUnless(Document, "requires native DOCX writer")
class NativeTableLayoutTests(unittest.TestCase):
    def test_native_same_text_lost_row_declarations(self):
        d = Document()
        t = d.add_table(rows=1, cols=1)
        t.rows[0].cells[0].text = "RECORD-KEY"
        t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for i in range(120):
            r = t.add_row()
            r.cells[0].text = f"ROW-{i+1:03d}"
            r._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        a = io.BytesIO()
        d.save(a)
        for r in t.rows:
            pr = r._tr.get_or_add_trPr()
            for node in list(pr):
                pr.remove(node)
        b = io.BytesIO()
        d.save(b)
        approved, delivered = a.getvalue(), b.getvalue()
        result = compare(approved, delivered, hashlib.sha256(approved).hexdigest())
        self.assertFalse(result["matched"])
        self.assertEqual(len(result["changed_rows"]), 121)
        self.assertTrue(all(x["row_text_matched"] for x in result["changed_rows"]))
