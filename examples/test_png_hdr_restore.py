import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from examples.png_hdr_restore import restore,chunks
from examples.png_hdr_receipt import review
from examples.test_png_hdr_receipt import chunk,png

class RestoreTest(unittest.TestCase):
    def test_restore_exact_chunk_only(self):
        a=png((10000001,0));b=png(None,1)
        c=restore(a,b)
        s,e=next((s,e) for s,e,k,_ in chunks(c) if k==b"cLLI")
        self.assertEqual(c[:s]+c[e:],b)
        self.assertTrue(review(a,c)["matched"])
        self.assertEqual(restore(a,c),c)
    def test_refusal(self):
        source=png((0,0));received=png(None)
        cicp=chunk(b"cICP",bytes([9,16,0,1]))
        wrong_cicp=received.replace(cicp,chunk(b"cICP",bytes([9,18,0,1])))
        other=received.replace(cicp,cicp+chunk(b"gAMA",(45455).to_bytes(4,"big")))
        # change pixel bytes through a valid re-encoding
        import struct,zlib
        pos,end=next((s,e) for s,e,k,_ in chunks(received) if k==b"IDAT")
        different=received[:pos]+chunk(b"IDAT",zlib.compress(b"\0"+b"\0"*12))+received[end:]
        for a,b in ((png(None),received),(source,png((1,0))),(source,wrong_cicp),(source,other),(source,different)):
            with self.assertRaises(ValueError):restore(a,b)
    def test_actual_cli_exclusive_and_pins(self):
        p=Path(__file__).resolve().parent/"png-hdr-demo"
        source=p/"source.png";received=p/"oiio-copy.png"
        raw=source.read_bytes();prior=received.read_bytes()
        with tempfile.TemporaryDirectory() as d:
            output=Path(d)/"recovered.png"
            args=[sys.executable,"-S","-B","-m","examples.png_hdr_restore",str(source),str(received),str(output),
                  "--source-sha256",hashlib.sha256(raw).hexdigest(),"--received-sha256",hashlib.sha256(prior).hexdigest()]
            bad=subprocess.run(args[:-1]+["0"*64],capture_output=True)
            self.assertEqual(bad.returncode,2);self.assertFalse(output.exists())
            good=subprocess.run(args,capture_output=True,text=True)
            self.assertEqual(good.returncode,0,good.stderr)
            self.assertTrue(json.loads(good.stdout)["inserted"])
            final=output.read_bytes()
            self.assertTrue(review(raw,final)["matched"])
            self.assertEqual(subprocess.run(args,capture_output=True).returncode,2)
            self.assertEqual(output.read_bytes(),final)
        self.assertEqual(source.read_bytes(),raw);self.assertEqual(received.read_bytes(),prior)
