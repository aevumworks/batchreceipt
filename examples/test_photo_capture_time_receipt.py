import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from examples.photo_capture_time_receipt import TAG,instant,read_fields,read_container_fields,review
try:
    from PIL import Image
except ImportError:
    Image=None

PLAN={"datetime_original":"2026:12:31 23:59:59","offset_time_original":"+08:00","subsec_time_original":"123456789"}
CONTROLS={
    "exact":PLAN,
    "date_only":{**PLAN,"offset_time_original":None,"subsec_time_original":None},
    "shift":{**PLAN,"offset_time_original":"-05:00"},
    "precision_loss":{**PLAN,"subsec_time_original":"123456"},
    "utc_rewrite":{**PLAN,"datetime_original":"2026:12:31 15:59:59","offset_time_original":"+00:00"},
    "fraction_removed":{**PLAN,"subsec_time_original":None},
}
class CaptureTimeTest(unittest.TestCase):
    def test_clock_and_literal_declarations(self):
        reference=instant(PLAN)
        self.assertEqual(reference["epoch_ns"]%10**9,123456789)
        self.assertEqual(instant(CONTROLS["shift"])["epoch_ns"]-reference["epoch_ns"],13*3600*10**9)
        self.assertIsNone(instant(CONTROLS["date_only"]))
        r=review(PLAN,CONTROLS["utc_rewrite"])
        self.assertTrue(r["same_declared_instant"]);self.assertFalse(r["match"])
        self.assertEqual(instant({"datetime_original":"1969:12:31 23:59:59","offset_time_original":"+00:00","subsec_time_original":"5"})["epoch_ns"],-500000000)

    def test_invalid_declarations(self):
        for field,value in [("offset_time_original","-00:00"),("offset_time_original","+14:01"),
                            ("datetime_original","2026:02:30 12:00:00"),("subsec_time_original","1234567890")]:
            with self.subTest(field=field,value=value),self.assertRaises(ValueError):instant({**PLAN,field:value})

    def test_no_install_demo(self):
        root=Path(__file__).with_name("photo-time-demo")
        pin="0a48883eb03202cee69ece43e77c2ee07ae109fab388a70c48252e52365f82f0"
        p=root/"plan.json"
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),pin)
        for name in ("exact","date_only","shift"):
            f=root/(name+".png")
            self.assertEqual(read_container_fields(f),CONTROLS[name])
            proc=subprocess.run([sys.executable,"-S","-B","-m","examples.photo_capture_time_receipt",str(f),str(p),"--require-plan-sha256",pin,"--reader","container"],capture_output=True,timeout=8)
            self.assertEqual(proc.returncode,0 if name=="exact" else 1,proc.stderr)

    @unittest.skipIf(Image is None,"Pillow unavailable")
    def test_native_24_images_and_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory);p=d/"plan.json";p.write_text(json.dumps(PLAN),encoding="utf8");pin=hashlib.sha256(p.read_bytes()).hexdigest()
            count=0
            for fmt in ("JPEG","PNG","TIFF","WEBP"):
                hashes=set()
                for name,fields in CONTROLS.items():
                    f=d/(fmt+"-"+name);exif=Image.Exif();exif[34665]={TAG[k]:v for k,v in fields.items() if v is not None}
                    Image.new("RGB",(16,16),(60,120,180)).save(f,format=fmt,exif=exif.tobytes())
                    data=f.read_bytes()
                    with Image.open(f) as im:hashes.add(hashlib.sha256(im.tobytes()).hexdigest())
                    self.assertEqual(read_fields(f),fields)
                    result=review(PLAN,read_fields(f))
                    self.assertEqual(result["match"],name=="exact")
                    proc=subprocess.run([sys.executable,"-B","-m","examples.photo_capture_time_receipt",str(f),str(p),"--require-plan-sha256",pin],capture_output=True,timeout=8)
                    self.assertEqual(proc.returncode,0 if name=="exact" else 1,proc.stderr)
                    self.assertEqual(json.loads(proc.stdout),result)
                    if fmt in ("PNG","TIFF"):
                        self.assertEqual(read_container_fields(f),fields)
                        independent=subprocess.run([sys.executable,"-S","-B","-m","examples.photo_capture_time_receipt",str(f),str(p),"--require-plan-sha256",pin,"--reader","container"],capture_output=True,timeout=8)
                        self.assertEqual(independent.returncode,proc.returncode,independent.stderr)
                        self.assertEqual(json.loads(independent.stdout),result)
                    self.assertEqual(f.read_bytes(),data);count+=1
                self.assertEqual(len(hashes),1)
            self.assertEqual(count,24)
            proc=subprocess.run([sys.executable,"-B","-m","examples.photo_capture_time_receipt",str(f),str(p),"--require-plan-sha256","0"*64],capture_output=True,timeout=8)
            self.assertEqual(proc.returncode,2)
