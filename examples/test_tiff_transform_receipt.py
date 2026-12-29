import importlib.util
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.tiff_transform_receipt import review, sha


def save(img, fmt, exif):
    out = BytesIO()
    img.save(out, fmt, exif=exif)
    return out.getvalue()


@unittest.skipUnless(importlib.util.find_spec("PIL"), "optional Pillow")
class TiffTransformTests(unittest.TestCase):
    def test_native_transforms(self):
        from PIL import Image, ImageOps
        img = Image.new("RGB", (8, 4), "red")
        for x in range(4):
            for y in range(4):
                img.putpixel((x, y), (0, 0, 255))
        lost = 0
        for fmt in ("JPEG", "PNG", "WEBP", "TIFF"):
            for orientation in (1, 6):
                ex = Image.Exif()
                ex[271] = "Demo camera"
                ex[306] = "2026:01:01 12:00:00"
                ex[274] = orientation
                source = save(img, fmt, ex.tobytes())
                for name in ("copy", "resize", "transpose"):
                    with self.subTest(fmt=fmt, orientation=orientation, transform=name):
                        with Image.open(BytesIO(source)) as src:
                            new = {"copy": lambda: src.copy(),
                                   "resize": lambda: src.resize((4, 2)),
                                   "transpose": lambda: ImageOps.exif_transpose(src)}[name]()
                        old = save(new, fmt, new.getexif())
                        with Image.open(BytesIO(old)) as reopened:
                            missing = reopened.getexif().get(271) != ex[271] or reopened.getexif().get(306) != ex[306]
                            self.assertEqual(missing, fmt == "TIFF")
                            lost += int(missing)
                        if fmt != "TIFF":
                            continue
                        expected = (4, 2) if name == "resize" else ((4, 8) if orientation == 6 else (8, 4))
                        self.assertEqual(new.size, expected)
                        self.assertEqual(review(source, old, sha(source), *expected)["different_fields"],
                                         ["camera_make", "datetime"])
                        preserved = Image.Exif()
                        for tag in (271, 306):
                            preserved[tag] = ex[tag]
                        good = save(new, fmt, preserved)
                        self.assertTrue(review(source, good, sha(source), *expected)["matched"])
                        with Image.open(BytesIO(good)) as reread:
                            self.assertEqual(reread.tobytes(), new.tobytes())
                        preserved[274] = 6
                        wrong = save(new, fmt, preserved)
                        self.assertEqual(review(source, wrong, sha(source), *expected)["different_fields"], ["orientation"])
                        with Image.open(BytesIO(wrong)) as reread:
                            self.assertNotEqual(reread.size, new.size)
                        self.assertEqual(review(source, good, sha(source), 1, 1)["different_fields"], ["dimensions"])
        self.assertEqual(lost, 6)

    def test_cli(self):
        from PIL import Image
        ex = Image.Exif()
        ex[271] = "Example camera"
        source = save(Image.new("RGB", (8, 4)), "TIFF", ex)
        with tempfile.TemporaryDirectory() as directory:
            a, b = Path(directory)/"a.tif", Path(directory)/"b.tif"
            a.write_bytes(source)
            b.write_bytes(source)
            cmd = [sys.executable, "-S", "-B", "-m", "examples.tiff_transform_receipt",
                   str(a), str(b), "--width", "8", "--height", "4", "--require-approved-sha256"]
            for digest, code in ((sha(source), 0), ("0"*64, 2)):
                result = subprocess.run(cmd+[digest], capture_output=True)
                self.assertEqual(result.returncode, code)
                if code == 0:
                    self.assertTrue(json.loads(result.stdout)["matched"])
            b.write_bytes(save(Image.new("RGB", (8, 4)), "TIFF", Image.Exif()))
            self.assertEqual(subprocess.run(cmd+[sha(source)],capture_output=True).returncode,1)
