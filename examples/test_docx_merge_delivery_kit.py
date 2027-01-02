import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parent
KIT="065098adf2a4f9493e17ed31ae5e43c733e14e320ad6b978cd1ec1bf1100e7b1"
PIN="745904d45c80603b21f78ce745a01ac6ebb8cf924ccc2f7041f93b5f4d0d1860"

class MergeKitTest(unittest.TestCase):
    def test_native_package_download_receipts(self):
        kit=ROOT/"docx-merge-delivery-kit.zip"
        self.assertEqual(hashlib.sha256(kit.read_bytes()).hexdigest(),KIT)
        with tempfile.TemporaryDirectory() as d, zipfile.ZipFile(kit) as z:
            for name in ("docx_merge_paragraph_delivery.py","docx_merge_paragraph_native.py"):
                self.assertEqual(z.read(name),(ROOT/name).read_bytes())
            names=("source.docx","correct.docx","raw-native.docx","wrong-order.docx","wrong-span.docx","docx_merge_paragraph_delivery.py")
            for name in names:(Path(d)/name).write_bytes(z.read(name))
            for candidate,expected in (("correct",0),("raw-native",2),("wrong-order",2),("wrong-span",2)):
                r=subprocess.run([sys.executable,"-S","-B","docx_merge_paragraph_delivery.py","verify","source.docx",candidate+".docx","--table-index","0","--source-sha256",PIN],cwd=d,capture_output=True,text=True,timeout=10)
                self.assertEqual(r.returncode,expected,r.stdout+r.stderr)
