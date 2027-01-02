import hashlib,json,os,shutil,tempfile,unittest,subprocess,sys
from pathlib import Path
from examples.immich_media_delivery import review
D=Path(__file__).with_name("immich-media-delivery-demo")
class MediaDeliveryTest(unittest.TestCase):
    def test_real_fixture(self):
        p=json.loads((D/"approved.json").read_bytes());old=json.loads((D/"stale-catalog.json").read_bytes());new=json.loads((D/"updated-catalog.json").read_bytes())
        bad=review(D,p,old);good=review(D,p,new)
        self.assertFalse(bad["accepted"]);self.assertTrue(good["accepted"])
        self.assertTrue(all(r["media_matches"] and r["sidecar_matches"] for r in bad["files"]))
        self.assertEqual(good["legacy_candidates"],[{"path":"moon.xmp","assets":["moon.jpg","moon.mp4"]}])
    def test_cli_pins_and_status(self):
        plan=D/"approved.json";pin=hashlib.sha256(plan.read_bytes()).hexdigest()
        for name,expected in (("stale-catalog.json",1),("updated-catalog.json",0)):
            args=[sys.executable,"-S","-B","-m","examples.immich_media_delivery",str(D),str(plan),str(D/name),"--sha256",pin]
            actual=subprocess.run(args,capture_output=True)
            self.assertEqual(actual.returncode,expected,actual.stderr)
            self.assertEqual(json.loads(actual.stdout)["exit"],expected)
        args[-1]="0"*64
        self.assertEqual(subprocess.run(args,capture_output=True).returncode,2)
    def test_mutated_copy(self):
        p=json.loads((D/"approved.json").read_bytes());new=json.loads((D/"updated-catalog.json").read_bytes())
        before={x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in D.iterdir()}
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/"copy";shutil.copytree(D,root)
            (root/"moon.jpg.xmp").write_bytes((root/"moon.mp4.xmp").read_bytes())
            r=review(root,p,new);self.assertFalse(r["accepted"]);self.assertTrue(r["catalog"]["accepted"])
            self.assertFalse(r["files"][0]["sidecar_matches"])
            (root/"moon.jpg.xmp").write_bytes((D/"moon.jpg.xmp").read_bytes())
            (root/"moon.mp4").unlink()
            self.assertFalse(review(root,p,new)["accepted"])
        self.assertEqual(before,{x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in D.iterdir()})
    def test_alias(self):
        p=json.loads((D/"approved.json").read_bytes());new=json.loads((D/"updated-catalog.json").read_bytes())
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/"copy";shutil.copytree(D,root)
            side=root/"moon.jpg.xmp";side.unlink()
            try:os.link(root/"moon.mp4.xmp",side)
            except OSError:self.skipTest("local hardlinks unavailable")
            r=review(root,p,new)
            self.assertFalse(r["accepted"]);self.assertTrue(all(x["shared_physical_identity"] for x in r["files"]))
