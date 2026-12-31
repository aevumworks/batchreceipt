import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from examples.docx_content_control_receipt import compare


def fixture(text="CONTROL", tag="fixture", alias="plain", ident="17", kind="text", missing=False, duplicate=False):
    node = (f'<w:sdt><w:sdtPr><w:id w:val="{ident}"/><w:tag w:val="{tag}"/>'
            f'<w:alias w:val="{alias}"/><w:{kind}/></w:sdtPr>'
            f'<w:sdtContent><w:r><w:t>{text}</w:t></w:r></w:sdtContent></w:sdt>')
    body = f"<w:p>{node if not missing else '<w:r><w:t>CONTROL</w:t></w:r>'}{node if duplicate else ''}</w:p>"
    f = io.BytesIO()
    with ZipFile(f, "w") as z:
        z.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+body+'</w:body></w:document>')
    return f.getvalue()


class ContentControlTests(unittest.TestCase):
    def test_same_visible_text_can_lose_control(self):
        a=fixture()
        pin=hashlib.sha256(a).hexdigest()
        self.assertTrue(compare(a,a,pin)["matched"])
        self.assertEqual(compare(a,fixture(missing=True),pin)["missing_controls"],1)
        self.assertEqual(compare(a,fixture(tag="other"),pin)["changed_declarations"],1)
        self.assertEqual(compare(a,fixture(alias="other"),pin)["changed_declarations"],1)
        self.assertEqual(compare(a,fixture(text="OTHER"),pin)["changed_literal_text"],1)
        changed=compare(a,fixture(ident="19"),pin)
        self.assertEqual((changed["missing_controls"],changed["extra_controls"]),(1,1))

    def test_unavailable_not_match(self):
        a=fixture()
        pin=hashlib.sha256(a).hexdigest()
        for b in (fixture(duplicate=True),fixture(kind="richText")):
            with self.assertRaises(ValueError):
                compare(a,b,pin)
        with self.assertRaises(ValueError):
            compare(a,a,"0"*64)

    def test_file_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b=Path(tmp)/"批准 文件.docx",Path(tmp)/"交付 文件.docx"
            raw=fixture()
            a.write_bytes(raw)
            for value,want in ((raw,0),(fixture(missing=True),1),(fixture(duplicate=True),2)):
                b.write_bytes(value)
                cmd=[sys.executable,"-S","-B","-m","examples.docx_content_control_receipt",str(a),str(b),
                     "--require-approved-sha256",hashlib.sha256(raw).hexdigest()]
                run=subprocess.run(cmd,capture_output=True,timeout=15)
                self.assertEqual(run.returncode,want,run.stderr)
                self.assertEqual(a.read_bytes(),raw)
                self.assertEqual(b.read_bytes(),value)
                if want<2:
                    self.assertEqual(json.loads(run.stdout)["matched"],want==0)

    def test_native_reports(self):
        for v,tag in (("1.1.2","112"),("1.2.0","120")):
            d=json.loads(Path(__file__).with_name(f"docx-content-control-{tag}-observed.json").read_bytes())
            self.assertEqual(d["python_docx"],v)
            self.assertEqual(len(d["rows"]),24)
            self.assertEqual(sum(not x["matched"] for x in d["rows"] if x["mode"]=="native"),5)
            self.assertTrue(all(x["matched"] for x in d["rows"] if x["mode"]=="control"))


if __name__=="__main__":
    unittest.main()
