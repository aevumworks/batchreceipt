import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from examples.odt_list_start_receipt import review


class ODTListTests(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root=Path(self.dir.name)
        self.path=self.root/"Unicode-清单.odt"
        self.plan=[{"start":7,"items":2}]

    def make(self, container="", first="", second="", style='text:start-value="7"', extra=""):
        ns='xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" office:version="1.3"'
        content=f'<office:document-content {ns}><office:body><office:text><text:list text:style-name="L1" {container}><text:list-item {first}><text:p>A</text:p></text:list-item><text:list-item {second}><text:p>B</text:p></text:list-item></text:list>{extra}</office:text></office:body></office:document-content>'
        styles=f'<office:document-styles {ns}><office:styles><text:list-style style:name="L1"><text:list-level-style-number text:level="1" style:num-format="1" {style}/></text:list-style></office:styles></office:document-styles>'
        with ZipFile(self.path,"w") as z:
            z.writestr("content.xml",content)
            z.writestr("styles.xml",styles)

    def test_supported_locations(self):
        for first,style in (("",'text:start-value="7"'),('text:start-value="7"',"")):
            self.make(first=first,style=style)
            self.assertTrue(review(self.plan,self.path)["match"])

    def test_wrong_location_even_if_style_matches(self):
        self.make(container='text:start-value="7"')
        self.assertFalse(review(self.plan,self.path)["match"])

    def test_wrong_start_or_count(self):
        self.make(first='text:start-value="8"')
        self.assertFalse(review(self.plan,self.path)["match"])
        self.make()
        self.assertFalse(review([{"start":7,"items":3}],self.path)["match"])

    def test_unsupported(self):
        self.make(second='text:start-value="10"')
        with self.assertRaises(ValueError):
            review(self.plan,self.path)
        self.make(container='text:continue-numbering="true"')
        with self.assertRaises(ValueError):
            review(self.plan,self.path)

    def test_cli_pin_and_bytes(self):
        self.make()
        plan=self.root/"plan.json";plan.write_text(json.dumps(self.plan),encoding="utf-8")
        pin=hashlib.sha256(plan.read_bytes()).hexdigest()
        before=self.path.read_bytes()
        cmd=[sys.executable,"-S","-B",str(Path(__file__).with_name("odt_list_start_receipt.py")),str(plan),str(self.path),"--approved-sha256"]
        self.assertEqual(subprocess.run(cmd+[pin],capture_output=True).returncode,0)
        self.assertEqual(subprocess.run(cmd+["0"*64],capture_output=True).returncode,2)
        self.assertEqual(before,self.path.read_bytes())


if __name__=="__main__":
    unittest.main()
