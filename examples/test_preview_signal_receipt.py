import hashlib,io,unittest,subprocess,sys,tempfile,random
from pathlib import Path
try:
    from PIL import Image
except ImportError:
    Image=None
from examples.preview_signal_receipt import review,signal
def png(color,mode="RGB",size=(16,16)):
    b=io.BytesIO();Image.new(mode,size,color).save(b,format="PNG");return b.getvalue()
@unittest.skipIf(Image is None,"optional Pillow integration")
class PreviewSignalTests(unittest.TestCase):
    def test_solid_dark_and_transparency(self):
        source=png((55,1,0));pin=hashlib.sha256(source).hexdigest()
        self.assertEqual(review(source,png((2,2,2)),pin)["outcome"],"review")
        self.assertEqual(review(source,png((3,0,0)),pin)["outcome"],"pass")
        with self.assertRaises(ValueError):review(source,png((0,0,0,0),"RGBA"),pin)
        with self.assertRaises(ValueError):review(source,png((0,0,0)),"0"*64)
        dark=png((0,0,0));self.assertEqual(review(dark,dark,hashlib.sha256(dark).hexdigest())["outcome"],"not_assessed")
    def test_quarter_threshold(self):
        im=Image.new("L",(4,4));b=io.BytesIO()
        for n,status in [(3,"not_assessed"),(4,"review")]:
            im.putdata([33]*n+[0]*(16-n));b=io.BytesIO();im.save(b,format="PNG");source=b.getvalue()
            self.assertEqual(review(source,png((0,0,0)),hashlib.sha256(source).hexdigest())["outcome"],status)
    def test_tile_boundary_parity(self):
        from PIL import ImageChops
        rng=random.Random(15215)
        sizes=[(1,1),(1,129),(4097,1),(4097,129),(4096,128),(17,257)]
        sizes += [(rng.randrange(1,80),rng.randrange(1,80)) for _ in range(32)]
        for mode in ("L","RGB","RGBA"):
            for width,height in sizes:
                rgb=Image.frombytes("RGB",(width,height),rng.randbytes(width*height*3))
                im=rgb.convert(mode)
                raw=io.BytesIO();im.save(raw,format="PNG")
                r,g,b=im.convert("RGB").split()
                hist=ImageChops.lighter(ImageChops.lighter(r,g),b).histogram()
                expected={"dimensions":[width,height],"pixels":width*height,"above_32":sum(hist[33:]),"max_channel":max(i for i,v in enumerate(hist) if v)}
                self.assertEqual(signal(raw.getvalue()),expected,(mode,width,height))
        for point in ((0,0),(4096,128),(4095,127)):
            im=Image.new("RGBA",(4097,129),(55,66,77,255))
            im.putpixel(point,(55,66,77,254))
            raw=io.BytesIO();im.save(raw,format="PNG")
            with self.assertRaises(ValueError):signal(raw.getvalue())
    def test_transparency_metadata_rejected(self):
        for mode,color in (("L",42),("RGB",(42,66,90))):
            raw=io.BytesIO();Image.new(mode,(8,8),color).save(raw,format="PNG",transparency=color)
            with self.assertRaises(ValueError):signal(raw.getvalue())
    def test_cli_observations(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d,"approved.png");dst=Path(d,"thumbnail.png");raw=png((80,100,120));src.write_bytes(raw)
            pin=hashlib.sha256(raw).hexdigest()
            cmd=[sys.executable,"-B","-m","examples.preview_signal_receipt",str(src),str(dst),"--require-source-sha256",pin]
            for color,expected in [((0,0,0),1),((80,100,120),0)]:
                dst.write_bytes(png(color));self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,expected)
                self.assertEqual(src.read_bytes(),raw)
            self.assertEqual(subprocess.run(cmd[:-1]+["0"*64],capture_output=True).returncode,2)
            dst.unlink();self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
class DependencyFreeTests(unittest.TestCase):
    def test_missing_pillow_returns_unavailable(self):
        result=subprocess.run([sys.executable,"-S","-B","-m","examples.preview_signal_receipt","absent","absent","--require-source-sha256","0"*64],capture_output=True)
        self.assertEqual(result.returncode,2)
if __name__=="__main__":unittest.main()
