import hashlib,importlib.util,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from examples.photo_preview_batch_receipt import assess,validate

PIN="0"*64
def row(i=1,source="源 图.jpg",preview="预览.webp",pin=PIN):
    return {"id":i,"source":source,"preview":preview,"source_sha256":pin}
def plan(*rows):return {"version":1,"pairs":list(rows)}

class BatchPreviewTests(unittest.TestCase):
    def test_invalid_roster(self):
        for x in [plan(row(source="../source")),plan(row(preview="/root")),plan(row(source="G:/p")),plan(row(),row(2)),plan(row(),row(preview="other.png"))]:
            with self.assertRaises(ValueError):validate(x)
    def test_header_finding_kept_when_source_unavailable(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/"预览.jpg";raw=bytes.fromhex("89504e470d0a1a0a");p.write_bytes(raw)
            r=assess(root,plan(row(preview=p.name)))
            self.assertTrue(r["known_mismatch"]);self.assertEqual(r["outcome"],"unavailable");self.assertEqual(p.read_bytes(),raw)
    @unittest.skipUnless(importlib.util.find_spec("PIL"),"optional Pillow")
    def test_actual_native_receipt(self):
        from examples.photo_preview_batch_native import replay
        expected=json.loads(Path(__file__).with_name("photo-preview-batch-observed.json").read_text())
        self.assertEqual(replay(),expected)
    @unittest.skipUnless(importlib.util.find_spec("PIL"),"optional Pillow")
    def test_jpeg_signal_and_actual_cli(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);src=root/"源 图.jpg";pv=root/"预览.webp"
            Image.new("RGB",(8,8),(180,80,20)).save(src);Image.new("RGB",(4,4),(180,80,20)).save(pv)
            pin=hashlib.sha256(src.read_bytes()).hexdigest();p=root/"plan.json";p.write_text(json.dumps(plan(row(pin=pin))),encoding="utf-8")
            planpin=hashlib.sha256(p.read_bytes()).hexdigest();cmd=[sys.executable,"-B","-m","examples.photo_preview_batch_receipt",str(root),str(p),"--require-plan-sha256",planpin]
            r=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stdout)["pairs"][0]["signal"]["outcome"],"pass")
            self.assertEqual(subprocess.run(cmd[:-1]+["0"*64],capture_output=True).returncode,2)
    @unittest.skipUnless(importlib.util.find_spec("PIL"),"optional Pillow")
    def test_fixed_demo(self):
        root=Path(__file__).with_name("photo-preview-batch-demo");p=root/"plan.json";pin="c2bf06efba3bbfd50a41ac256fca33abfc23abd5dc6917cd57924014e021a50d"
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),pin)
        cmd=[sys.executable,"-B","-m","examples.photo_preview_batch_receipt",str(root),str(p),"--require-plan-sha256",pin]
        r=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(r.returncode,2)
        self.assertEqual(json.loads(r.stdout),json.loads((root/"receipt.json").read_text()))
if __name__=="__main__":unittest.main()
