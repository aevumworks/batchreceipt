import hashlib,io,json,struct,tempfile,subprocess,sys,unittest,zlib
from pathlib import Path
from examples.exif_transform_labels import review_saved_png,png_exif_payload
from examples.tiff_page_metadata_receipt import TIFF
try:from PIL import Image
except ImportError:Image=None
def hash_(b):return hashlib.sha256(b).hexdigest()
def chunk(kind,body):
    return struct.pack(">I",len(body))+kind+body+struct.pack(">I",zlib.crc32(kind+body)&0xffffffff)
def png(payload=None):
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))+(chunk(b"eXIf",payload) if payload is not None else b"")+chunk(b"IDAT",zlib.compress(b"\x00\x00\x00\x00"))+chunk(b"IEND",b"")
class Tests(unittest.TestCase):
    def test_missing_bad_crc_duplicate_and_animation(self):
        p=b'{"datetime_original":"2000:01:02 03:04:05"}'
        self.assertFalse(review_saved_png(png(),p,hash_(p))["matched"])
        raw=bytearray(png());raw[-1]^=1
        with self.assertRaises(ValueError):png_exif_payload(bytes(raw))
        for bad in (png(b"bad")+b"x",png()[:-1],png()[:33]+chunk(b"acTL",b"0"*8)+png()[33:],png(b"one")[:33]+chunk(b"eXIf",b"two")+png(b"one")[33:]):
            with self.assertRaises(ValueError):png_exif_payload(bad)
    @unittest.skipIf(Image is None,"optional Pillow")
    def test_native_selected_label_roundtrip(self):
        p=b'{"datetime_original":"2000:01:02 03:04:05"}';pin=hash_(p)
        cases=[]
        for mode,want in (("object",False),("bytes",True),("gps",False),("wrong-date",False)):
            e=Image.Exif();e.get_ifd(34665)[36867]="2001:01:02 03:04:05" if mode=="wrong-date" else "2000:01:02 03:04:05"
            if mode=="gps":e.get_ifd(34853)[29]="2000:01:02"
            out=io.BytesIO();Image.new("RGB",(4,4)).save(out,"PNG",exif=e if mode=="object" else e.tobytes())
            data=out.getvalue();r=review_saved_png(data,p,pin);self.assertEqual(r["matched"],want);cases.append((data,int(not want)))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);plan=root/"approved.json";plan.write_bytes(p);image=root/"received.png"
            for data,code in cases:
                image.write_bytes(data)
                r=subprocess.run([sys.executable,"-S","-B","-m","examples.exif_transform_labels",str(image),str(plan),"--require-plan-sha256",pin,"--format","png"],capture_output=True)
                self.assertEqual(r.returncode,code,r.stderr);self.assertEqual(image.read_bytes(),data)
if __name__=="__main__":unittest.main()
