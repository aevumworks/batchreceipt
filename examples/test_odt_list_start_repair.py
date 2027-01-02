import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile
from examples.odt_list_start_repair import repair, MIME


def fixture(container=' text:start-value="7"', first="", signature=False):
    out=io.BytesIO()
    ns='xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" office:version="1.3"'
    content=f'<office:document-content {ns}><office:body><office:text>\n<text:list text:style-name="L1"{container}>\n<text:list-item{first}><text:p>Unicode-清单 &amp; A</text:p></text:list-item><text:list-item><text:p>B</text:p></text:list-item></text:list>\n</office:text></office:body></office:document-content>'.encode()
    styles=f'<office:document-styles {ns}><office:styles><text:list-style style:name="L1"><text:list-level-style-number text:level="1" style:num-format="1"/></text:list-style></office:styles></office:document-styles>'.encode()
    with ZipFile(out,"w") as z:
        z.writestr("mimetype",MIME)
        z.writestr("content.xml",content)
        z.writestr("styles.xml",styles)
        z.writestr("META-INF/manifest.xml",b'<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"/>')
        z.writestr("Pictures/control.bin",b"\x05\x00 unchanged")
        if signature:
            z.writestr("META-INF/documentsignatures.xml",b"fictional")
    return out.getvalue()


class ODTRepairTests(unittest.TestCase):
    plan=[{"start":7,"items":2}]

    def test_exact_move_and_other_members(self):
        source=fixture()
        out,report=repair(source,self.plan)
        self.assertEqual(report["changed_lists"],1)
        with ZipFile(io.BytesIO(source)) as old, ZipFile(io.BytesIO(out)) as new:
            self.assertEqual(old.namelist(),new.namelist())
            expected=old.read("content.xml").replace(b' text:start-value="7"',b'',1).replace(b'<text:list-item>',b'<text:list-item text:start-value="7">',1)
            self.assertEqual(new.read("content.xml"),expected)
            for n in old.namelist():
                if n!="content.xml":
                    self.assertEqual(old.read(n),new.read(n))
        second,report=repair(out,self.plan)
        self.assertEqual(second,out)
        self.assertEqual(report["changed_lists"],0)

    def test_refuse_unapproved_and_conflicting(self):
        with self.assertRaises(ValueError):
            repair(fixture(),[{"start":8,"items":2}])
        with self.assertRaises(ValueError):
            repair(fixture(first=' text:start-value="8"'),self.plan)
        with self.assertRaises(ValueError):
            repair(fixture(),[{"start":7,"items":1}])
        with self.assertRaises(ValueError):
            repair(fixture(signature=True),self.plan)

    def test_cli_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=root/"原件.odt";plan=root/"plan.json";output=root/"新版.odt"
            source.write_bytes(fixture());plan.write_text(json.dumps(self.plan),encoding="utf-8")
            pin=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
            source_hash=pin(source)
            cmd=[sys.executable,"-S","-B",str(Path(__file__).with_name("odt_list_start_repair.py")),str(plan),str(source),str(output),"--approved-sha256",pin(plan),"--source-sha256"]
            self.assertEqual(subprocess.run(cmd+["0"*64],capture_output=True).returncode,2)
            self.assertFalse(output.exists())
            self.assertEqual(subprocess.run(cmd+[source_hash],capture_output=True).returncode,0)
            before=output.read_bytes()
            self.assertEqual(subprocess.run(cmd+[source_hash],capture_output=True).returncode,2)
            self.assertEqual(output.read_bytes(),before)
            self.assertEqual(pin(source),source_hash)


if __name__=="__main__":
    unittest.main()
