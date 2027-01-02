import hashlib,struct,zlib,tempfile,unittest
from pathlib import Path
from examples.png_hdr_receipt import inspect,review,SIGNATURE
def chunk(t,d):
    return struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
def png(vals,mode=0):
    # One 2-pixel RGB16 row. Sub encoding is independently constructed.
    raw=bytes(range(12))
    encoded=raw if mode==0 else bytes((v-(raw[i-6] if i>=6 else 0))&255 for i,v in enumerate(raw))
    data=SIGNATURE+chunk(b"IHDR",struct.pack(">IIBBBBB",2,1,16,2,0,0,0))+chunk(b"cICP",bytes([9,16,0,1]))
    if vals is not None:data+=chunk(b"cLLI",struct.pack(">II",*vals))
    return data+chunk(b"IDAT",zlib.compress(bytes([mode])+encoded))+chunk(b"IEND",b"")
class HdrTest(unittest.TestCase):
    def test_pixel_decoding_and_metadata(self):
        a=png((10000001,4000001));b=png((10000001,4000001),1)
        self.assertEqual(inspect(a)["pixel_sha256"],hashlib.sha256(bytes(range(12))).hexdigest())
        self.assertTrue(review(a,b)["matched"])
        loss=review(a,png(None,1))
        self.assertTrue(loss["pixel_matches"]);self.assertFalse(loss["clli_matches"])
        self.assertFalse(review(png((0,0)),png(None))["matched"])
        self.assertFalse(review(a,png((10000000,4000001)))["matched"])
    def test_invalid(self):
        a=png((0,0))
        with self.assertRaises(ValueError):inspect(a[:-1])
        with self.assertRaises(ValueError):inspect(a.replace(b"cLLI",b"cLLJ"))
        marker=chunk(b"cLLI",struct.pack(">II",0,0))
        with self.assertRaises(ValueError):inspect(a.replace(marker,marker+marker))
    def test_actual_fixture_cli(self):
        import subprocess,sys
        p=Path(__file__).resolve().parent/"png-hdr-demo"
        source=p/"source.png";pin=hashlib.sha256(source.read_bytes()).hexdigest()
        for target,code in (("source.png",0),("oiio-copy.png",1)):
            args=[sys.executable,"-S","-B",str(Path(__file__).with_name("png_hdr_receipt.py")),str(source),str(p/target),"--source-sha256",pin]
            self.assertEqual(subprocess.run(args,capture_output=True).returncode,code)
            self.assertEqual(subprocess.run(args[:-1]+["0"*64],capture_output=True).returncode,2)
