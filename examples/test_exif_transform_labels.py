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

    def test_independent_saved_tiff_gate(self):
        import subprocess,sys,tempfile
        from pathlib import Path
        from PIL import Image
        from examples.exif_transform_labels import review_saved_tiff
        from examples.exif_transform_labels_replay import source,PLAN,PIN
        def saved(exif, *, multi=False):
            im=Image.new("RGB",(8,8));out=BytesIO()
            im.save(out,"TIFF",exif=exif.tobytes(),save_all=multi,
                    append_images=[im] if multi else [])
            return out.getvalue()
        original=source("TIFF")
        with Image.open(BytesIO(original)) as img:
            ex=Image.Exif();ex.load(selected_exif(img,PLAN,PIN))
        good=saved(ex)
        self.assertTrue(review_saved_tiff(good,PLAN,PIN)["matched"])
        self.assertEqual([x["field"] for x in review_saved_tiff(original,PLAN,PIN)["different_fields"]],["main_gps_pointer"])
        ex[274]=6;turned=saved(ex);self.assertFalse(review_saved_tiff(turned,PLAN,PIN)["matched"])
        ex[274]=1;self.assertTrue(review_saved_tiff(saved(ex),PLAN,PIN)["matched"])
        del ex[274]
        ex[271]="Unapproved camera";wrong=saved(ex)
        self.assertFalse(review_saved_tiff(wrong,PLAN,PIN)["matched"])
        del ex[271];missing=saved(ex)
        self.assertFalse(review_saved_tiff(missing,PLAN,PIN)["matched"])
        subset=b'{"datetime_original":"2020:01:02 03:04:05"}'
        self.assertTrue(review_saved_tiff(missing,subset,hashlib.sha256(subset).hexdigest())["matched"])
        self.assertFalse(review_saved_tiff(good,subset,hashlib.sha256(subset).hexdigest())["matched"])
        with self.assertRaises(ValueError):review_saved_tiff(saved(ex,multi=True),PLAN,PIN)
        with self.assertRaises(ValueError):review_saved_tiff(good,PLAN,"0"*64)
        with tempfile.TemporaryDirectory() as d:
            plan=Path(d)/"approved.json";plan.write_bytes(PLAN)
            delivery=Path(d)/"delivery.tif"
            for raw,pin,expected in ((good,PIN,0),(original,PIN,1),(turned,PIN,1),
                                     (wrong,PIN,1),(missing,PIN,1),(good,"0"*64,2),(b"bad",PIN,2)):
                delivery.write_bytes(raw)
                call=subprocess.run([sys.executable,"-S","-B","-m","examples.exif_transform_labels",
                    str(delivery),str(plan),"--require-plan-sha256",pin],capture_output=True)
                self.assertEqual(call.returncode,expected,call.stderr)
                self.assertEqual(delivery.read_bytes(),raw)
                self.assertEqual(plan.read_bytes(),PLAN)
