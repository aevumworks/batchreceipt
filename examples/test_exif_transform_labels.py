import hashlib,importlib.util,json,unittest
from io import BytesIO
from examples.exif_transform_labels import selected_exif

@unittest.skipUnless(importlib.util.find_spec("PIL"),"optional Pillow")
class ExifLabelTests(unittest.TestCase):
    def test_approved_labels_only(self):
        from PIL import Image
        from examples.exif_transform_labels_replay import source
        with Image.open(BytesIO(source("TIFF"))) as img:
            plan=b'{"make":"Synthetic camera"}';pin=hashlib.sha256(plan).hexdigest()
            raw=selected_exif(img,plan,pin);ex=Image.Exif();ex.load(raw)
            self.assertEqual(ex.get(271),"Synthetic camera")
            self.assertNotIn(274,ex);self.assertFalse(ex.get_ifd(34853));self.assertFalse(ex.get_ifd(34665))
            self.assertTrue(img.getexif().get_ifd(34853))
            for bad in (b'{"make":"wrong"}',b'{"gps":"N"}',b'{"make":"Synthetic camera","make":"Synthetic camera"}'):
                with self.assertRaises(ValueError):selected_exif(img,bad,hashlib.sha256(bad).hexdigest())
            with self.assertRaises(ValueError):selected_exif(img,plan,"0"*64)
    def test_native_transform_and_independent_tiff(self):
        from PIL import __version__,features
        if __version__!="13.0.0" or not features.check("webp"):self.skipTest("pinned Pillow 13.0.0 and WebP")
        from examples.exif_transform_labels_replay import replay
        r=replay();selected=[c for c in r["cases"] if c["mode"]=="selected_before"]
        self.assertEqual(len(selected),12)
        for c in selected:
            self.assertEqual(c["received"],{"make":True,"datetime_original":True,"gps_present":False,"orientation_present":False})
            self.assertTrue(c["dimensions_match"])
            if c["format"] in ("TIFF","PNG"):self.assertTrue(c["lossless_pixel_match"])
            if c["format"]=="TIFF":self.assertEqual(c["independent_tiff"],
                {"make":"present","datetime_original":"present","gps_date":"absent"})
