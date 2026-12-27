import importlib.util
import io
import json
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import unittest

from examples.jpeg_orientation_receipt import compare


COLORS = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]
EXPECTED = [
    [0, 1, 2, 3], [1, 0, 3, 2], [3, 2, 1, 0], [2, 3, 0, 1],
    [0, 2, 1, 3], [2, 0, 3, 1], [3, 1, 2, 0], [1, 3, 0, 2],
]


def fixture():
    from PIL import Image
    image = Image.new("RGB", (40, 24))
    for color, box in zip(COLORS, ((0, 0, 20, 12), (20, 0, 40, 12),
                                   (0, 12, 20, 24), (20, 12, 40, 24))):
        image.paste(color, box)
    exif = Image.Exif(); exif[274] = 1
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=95, subsampling=0, exif=exif)
    return image, buf.getvalue(), exif.tobytes()


def quadrant_classes(shown):
    w, h = shown.size
    pixels = [shown.getpixel((x, y)) for x, y in
              [(w//4,h//4),(3*w//4,h//4),(w//4,3*h//4),(3*w//4,3*h//4)]]
    return [min(range(4), key=lambda i: sum((a-b)**2 for a,b in zip(p,COLORS[i])))
            for p in pixels]


@unittest.skipUnless(importlib.util.find_spec("PIL"), "optional Pillow")
class JPEGOrientationTests(unittest.TestCase):
    def test_native_metadata_only_orientation_changes_displayed_pixels(self):
        from PIL import Image, ImageOps
        # Pillow writes the actual JPEG/EXIF. Replace only the independently
        # serialized orientation metadata in the fictional fixture.
        image, original, first = fixture()
        self.assertEqual(original.count(first), 1)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); approved = root / "approved.jpg"; approved.write_bytes(original)
            for orientation in range(1, 9):
                with self.subTest(orientation=orientation):
                    e = Image.Exif(); e[274] = orientation
                    replacement = e.tobytes()
                    self.assertEqual(len(first), len(replacement))
                    data = original.replace(first, replacement)
                    self.assertEqual(data.replace(replacement, first), original)
                    candidate = root / f"{orientation}.jpg"; candidate.write_bytes(data)
                    raw = compare(approved, candidate, policy="raw")
                    oriented = compare(approved, candidate, policy="oriented")
                    self.assertTrue(raw["matches"])
                    self.assertEqual(oriented["matches"], orientation == 1)
                    self.assertEqual(raw["delivered"]["raw_size"], [40, 24])
                    self.assertEqual(raw["delivered"]["oriented_size"],
                                     [40, 24] if orientation <= 4 else [24, 40])
                    # independent expected quadrant permutation, tolerance
                    # only for the nearest-class JPEG color check
                    with Image.open(candidate) as decoded, ImageOps.exif_transpose(decoded) as shown:
                        self.assertEqual(quadrant_classes(shown), EXPECTED[orientation-1])
            for policy, code in (("raw", 0), ("oriented", 1)):
                result = subprocess.run([sys.executable, "-m", "examples.jpeg_orientation_receipt",
                                         str(approved), str(root/"6.jpg"), "--policy", policy],
                                        capture_output=True)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertEqual(json.loads(result.stdout)["matches"], code==0)
            invalid = Image.Exif(); invalid[274] = 9
            bad = root / "invalid.jpg"; bad.write_bytes(original.replace(first, invalid.tobytes()))
            result = subprocess.run([sys.executable, "-m", "examples.jpeg_orientation_receipt",
                                     str(approved), str(bad), "--policy", "oriented"], capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(approved.read_bytes(), original)
            # Unsupported formats/modes and decoded pixel budget fail closed.
            from unittest.mock import patch
            from examples.jpeg_orientation_receipt import inspect
            not_jpeg = root / "not-jpeg.png"; image.save(not_jpeg)
            grayscale = root / "grayscale.jpg"; image.convert("L").save(grayscale)
            for path in (not_jpeg, grayscale):
                with self.assertRaises(ValueError): inspect(path)
            with patch("examples.jpeg_orientation_receipt.MAX_PIXELS", 100):
                with self.assertRaisesRegex(ValueError, "pixel budget"): inspect(approved)


    @unittest.skipUnless(shutil.which("magick"), "optional ImageMagick 7 CLI")
    def test_native_imagemagick_quadrants(self):
        from PIL import Image
        _, original, first = fixture()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "orient.jpg"
            for orientation in range(1, 9):
                exif = Image.Exif(); exif[274] = orientation
                path.write_bytes(original.replace(first, exif.tobytes()))
                result = subprocess.run(["magick", str(path), "-auto-orient", "-depth", "8", "png:-"],
                                        capture_output=True, timeout=10, check=True)
                with Image.open(io.BytesIO(result.stdout)) as decoded, decoded.convert("RGB") as image:
                    self.assertEqual(image.size, (40, 24) if orientation <= 4 else (24, 40))
                    self.assertEqual(quadrant_classes(image), EXPECTED[orientation-1])
