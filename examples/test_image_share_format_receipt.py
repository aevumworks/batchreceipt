import io,tempfile,unittest,struct,subprocess,sys
from pathlib import Path
from examples.image_share_format_receipt import review,batch,signature
try:from PIL import Image
except ImportError:Image=None

class SignatureTests(unittest.TestCase):
    def test_bounded_signature_semantics(self):
        raw=b"RIFF"+struct.pack("<I",14)+b"WEBPVP8 "+struct.pack("<I",2)+b"ab"
        self.assertEqual(signature(raw),"WEBP")
        self.assertIsNone(signature(raw[:-1]))
        self.assertEqual(review(raw,".jpg",decode=False)["status"],"review")
        self.assertEqual(review(raw,".WEBP",decode=False)["status"],"pass")
        self.assertEqual(review(raw,".unknown",decode=False)["status"],"unavailable")
    def test_batch_keeps_known_mismatch_and_missing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d,"preview.png");raw=bytes.fromhex("ffd8ff")+b"dummy";p.write_bytes(raw)
            r=batch([p,Path(d,"absent.jpg")],decode=False)
            self.assertEqual(r["outcome"],"unavailable");self.assertTrue(r["known_mismatch"])
            self.assertEqual([x["status"] for x in r["files"]],["review","unavailable"])
            cmd=[sys.executable,"-S","-B","-m","examples.image_share_format_receipt","--signature-only",str(p)]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)
            self.assertEqual(p.read_bytes(),raw)
    def test_fixed_real_files(self):
        root=Path(__file__).with_name("image-share-format-demo")
        paths=[root/n for n in ("preview.jpg","preview.webp","original.jpg")]
        r=batch(paths,decode=False)
        self.assertEqual([f["status"] for f in r["files"]],["review","pass","pass"])
        self.assertEqual([f["sha256"] for f in r["files"]],['0d38bc03daf0ccbedc1071cf0380282182684f261d0fdf820b38faec1bfd5394', '0d38bc03daf0ccbedc1071cf0380282182684f261d0fdf820b38faec1bfd5394', 'e5bde5ce4068b13cbec2cafc39f38187c12cd5f8b6a76ffbd1d7b107d6730026'])
        self.assertEqual(paths[0].read_bytes(),paths[1].read_bytes())
    @unittest.skipIf(Image is None,"optional Pillow")
    def test_real_native_png_and_wrong_suffix(self):
        a=io.BytesIO();Image.new("RGB",(8,8),(90,120,150)).save(a,format="PNG");raw=a.getvalue()
        self.assertEqual(review(raw,".jpg")["status"],"review");self.assertTrue(review(raw,".png")["decoded"])
        truncated=review(raw[:8],".jpg")
        self.assertEqual(truncated["status"],"unavailable");self.assertTrue(truncated["signature_mismatch"])
if __name__=="__main__":unittest.main()
