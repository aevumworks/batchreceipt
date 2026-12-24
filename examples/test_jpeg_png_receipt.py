import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from examples.jpeg_png_receipt import check

PIL = importlib.util.find_spec("PIL") is not None
MAGICK = shutil.which("magick") or (shutil.which("convert") if os.name != "nt" else None)


@unittest.skipUnless(PIL, "requires Pillow")
class OrientationReceiptTest(unittest.TestCase):
    def fixture(self, folder):
        from PIL import Image, ImageDraw
        source = folder / "source.jpg"
        image = Image.new("RGB", (64, 64), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((3, 8, 25, 23), fill="red")
        draw.rectangle((36, 35, 59, 60), fill="blue")
        exif = Image.Exif()
        exif[274] = 6
        image.save(source, quality=96, subsampling=0, exif=exif)
        return source

    def test_same_size_wrong_orientation_and_correct_control(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = self.fixture(folder)
            bad, good = folder / "bad.png", folder / "good.png"
            with Image.open(source) as im:
                raw = Image.frombytes("RGB", im.size, im.tobytes())
                raw.save(bad)
                raw.transpose(Image.Transpose.ROTATE_270).save(good)
            self.assertEqual(check(source, bad), {
                "jpeg_orientation": 6, "expected_size": [64, 64],
                "delivered_size": [64, 64], "exact_decoded_rgb": False,
            })
            self.assertTrue(check(source, good)["exact_decoded_rgb"])

    @unittest.skipUnless(MAGICK, "requires ImageMagick")
    def test_actual_converter_strip_vs_auto_orient(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = self.fixture(folder)
            for options, exact in (([], False), (["-auto-orient"], True)):
                out = folder / ("oriented.png" if exact else "stripped.png")
                subprocess.run([MAGICK, str(source), *options, "-strip",
                                "PNG24:" + str(out)], check=True, timeout=10)
                self.assertEqual(check(source, out)["exact_decoded_rgb"], exact)
