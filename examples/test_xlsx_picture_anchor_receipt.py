import hashlib
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.xlsx_picture_anchor_receipt import compare, number


class Coordinates(unittest.TestCase):
    def test_exact_integer_coordinates(self):
        self.assertEqual(number("0", 2), 0)
        self.assertEqual(number("2", 2), 2)
        for value in (None, "00", "-1", "3", "1.0", " 1"):
            with self.assertRaises(ValueError):
                number(value, 2)


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("openpyxl", "PIL")), "native workbook and PNG writers required")
class NativePictureCopy(unittest.TestCase):
    def test_picture_copy_identity_and_geometry(self):
        import openpyxl
        from openpyxl.drawing.image import Image as XImage
        from openpyxl.drawing.spreadsheet_drawing import OneCellAnchor, AnchorMarker
        from openpyxl.drawing.xdr import XDRPositiveSize2D
        from openpyxl.utils.units import pixels_to_EMU as emu
        from PIL import Image
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for i, color in enumerate(("red", "blue")):
                Image.new("RGB", (16, 12), color).save(root/f"{i}.png")
            def add(ws, i, offset, mode="restored"):
                image = XImage(BytesIO((root/f"{1-i if mode=='wrong_asset' else i}.png").read_bytes()))
                image.anchor = OneCellAnchor(
                    _from=AnchorMarker(row=i+offset+(mode=="wrong_position"), col=i+1, rowOff=emu(2), colOff=emu(1)),
                    ext=XDRPositiveSize2D(emu(16+(mode=="wrong_extent")), emu(12)))
                ws.add_image(image)
            checked = 0
            for count in (1,2):
                for offset in (0,3):
                    for mode in ("copied", "restored", "wrong_position", "wrong_asset", "wrong_extent"):
                        p = root/f"{count}-{offset}-{mode}.xlsx"
                        w = openpyxl.Workbook(); s = w.active; s.title = "Reference"; s["A1"] = "Report"
                        for i in range(count): add(s, i, offset)
                        t = w.copy_worksheet(s); t.title = "Delivery"
                        if mode != "copied":
                            for i in range(count): add(t, i, offset, mode)
                        w.save(p); w.close()
                        orig = p.read_bytes(); pin = hashlib.sha256(orig).hexdigest()
                        w = openpyxl.load_workbook(p, data_only=True)
                        self.assertEqual(w["Reference"]["A1"].value, w["Delivery"]["A1"].value); w.close()
                        r = compare(p, p, "Reference", "Delivery", pin)
                        self.assertEqual(r["matches"], mode == "restored", (count, offset, mode))
                        self.assertEqual(r["reference_count"], count)
                        self.assertEqual(r["delivery_count"], 0 if mode == "copied" else count)
                        self.assertFalse(r["rendering_checked"])
                        self.assertEqual(p.read_bytes(), orig)
                        checked += 1
                        if count == 1 and offset == 0:
                            args = [sys.executable, "-S", "-B", "-m", "examples.xlsx_picture_anchor_receipt", str(p), str(p), "--approved-sheet", "Reference", "--delivered-sheet", "Delivery", "--require-approved-sha256", pin]
                            cli = subprocess.run(args, capture_output=True, timeout=30)
                            self.assertEqual(cli.returncode, 0 if mode == "restored" else 1, cli.stderr)
                            self.assertEqual(json.loads(cli.stdout), r)
                            args[-1] = "0"*64
                            self.assertEqual(subprocess.run(args,capture_output=True,timeout=30).returncode, 2)
            self.assertEqual(checked,20)


if __name__ == "__main__":
    unittest.main()
