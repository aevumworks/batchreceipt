import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.qr_payload_receipt import check


@unittest.skipUnless(all(importlib.util.find_spec(n) for n in ("PIL", "qrcode", "zxingcpp")),
                     "requires Pillow, python-qrcode and ZXing-C++")
class QRPayloadReceiptTest(unittest.TestCase):
    def setUp(self):
        root=TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root=Path(root.name)
        self.expected=self.root/"expected.bin"
        self.expected.write_bytes(b"DEMO-71")

    def tile(self, payloads):
        from PIL import Image, ImageDraw
        import qrcode
        tile=Image.new("RGB",(640,400),"white")
        ImageDraw.Draw(tile).text((15,15),"SYNTHETIC DELIVERY",fill="black")
        for index, payload in enumerate(payloads):
            code=qrcode.QRCode(box_size=8,border=4)
            code.add_data(payload)
            code.make(fit=True)
            rendered=code.make_image().convert("RGB")
            tile.paste(rendered,(30+index*300,70))
        path=self.root/"tile.png"; tile.save(path)
        return path

    def test_exact_wrong_and_missing(self):
        for payloads,status,n in [([b"DEMO-71"],"matched",1),([b"DEMO-72"],"wrong_payload",1),
                                  ([],"no_decoded_qr",0)]:
            self.assertEqual(check(self.tile(payloads),self.expected),
                             {"matched": status=="matched","status":status,"decoded_qr_count":n})

    def test_multiple_qr_even_if_one_matches(self):
        for second in (b"DEMO-72",b"DEMO-71"):
            r=check(self.tile([b"DEMO-71",second]),self.expected)
            self.assertEqual(r,{"matched":False,"status":"multiple_decoded_qr","decoded_qr_count":2})

    def test_utf8_and_final_newline_are_literal(self):
        payload="中文-71\n".encode("utf-8")
        self.expected.write_bytes(payload)
        path=self.tile([payload])
        self.assertTrue(check(path,self.expected)["matched"])
        self.expected.write_bytes(payload.rstrip(b"\n"))
        self.assertEqual(check(path,self.expected)["status"],"wrong_payload")

    def test_cli_status_and_no_payload_disclosure(self):
        path=self.tile([b"DEMO-72"])
        cmd=[sys.executable,str(Path(__file__).with_name("qr_payload_receipt.py")),str(path),str(self.expected)]
        p=subprocess.run(cmd,capture_output=True,text=True)
        self.assertEqual(p.returncode,1)
        self.assertEqual(json.loads(p.stdout)["status"],"wrong_payload")
        self.assertNotIn("DEMO-7",p.stdout+p.stderr)
        self.expected.write_bytes(b"DEMO-72")
        p=subprocess.run(cmd,capture_output=True,text=True)
        self.assertEqual(p.returncode,0)
        self.assertNotIn("DEMO-7",p.stdout+p.stderr)
        self.expected.write_bytes(b"")
        p=subprocess.run(cmd,capture_output=True,text=True)
        self.assertEqual(p.returncode,2)

    def test_transparent_input_requires_actual_background(self):
        from PIL import Image
        path=self.root/"transparent.png"
        Image.new("RGBA",(50,50),(255,255,255,0)).save(path)
        with self.assertRaisesRegex(ValueError,"flatten transparency"):
            check(path,self.expected)
