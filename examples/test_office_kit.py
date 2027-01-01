import hashlib,json,subprocess,sys,tempfile,unittest,zipfile,io
from pathlib import Path
from scripts.build_office_kit import build,RUNTIME,DEMO

ROOT=Path(__file__).resolve().parents[1]
PIN='b6f927c163dba7427295a49edaa58d64eaec628539640cb886ef7d308bac6709'
PLAN='a1f17cc36291d8fc3b1b2d354488aae71f040b5f695d8e6d10bded66d3f1d836'

class OfficeKitTests(unittest.TestCase):
    def test_build_inventory_and_line_endings(self):
        raw=build(ROOT);self.assertEqual(len(raw),207735);self.assertEqual(hashlib.sha256(raw).hexdigest(),PIN)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            self.assertEqual(set(z.namelist()),{'__main__.py','examples/__init__.py',*RUNTIME,*('demo/'+n for n in DEMO)})
            self.assertTrue(all(i.date_time==(1980,1,1,0,0,0) for i in z.infolist()))
        with tempfile.TemporaryDirectory() as td:
            clone=Path(td)
            for name in RUNTIME:
                p=clone/name;p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes((ROOT/name).read_bytes().replace(b'\r\n',b'\n').replace(b'\n',b'\r\n'))
            for name in DEMO:
                p=clone/'examples/office-delivery-demo'/name;p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes((ROOT/'examples/office-delivery-demo'/name).read_bytes())
            self.assertEqual(build(clone),raw)
    def test_isolated_archive_equals_source_cli(self):
        demo=ROOT/'examples/office-delivery-demo'
        args=['--stage',str(demo/'delivered'),'--plan',str(demo/'plan.json'),'--plan-sha256',PLAN]
        before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (demo/'delivered').iterdir()}
        source=subprocess.run([sys.executable,'-S','-B','-m','examples.office_delivery_review',*args],cwd=ROOT,capture_output=True,timeout=15)
        self.assertEqual(source.returncode,1)
        with tempfile.TemporaryDirectory(prefix='office kit 中文 ') as td:
            root=Path(td);kit=root/'office kit.pyz'
            maker=[sys.executable,'-I','-S',str(ROOT/'scripts/build_office_kit.py'),'--out',str(kit)]
            self.assertEqual(subprocess.run(maker,cwd=root,capture_output=True,timeout=15).returncode,0)
            payload=kit.read_bytes();self.assertEqual(hashlib.sha256(payload).hexdigest(),PIN)
            self.assertNotEqual(subprocess.run(maker,cwd=root,capture_output=True,timeout=15).returncode,0)
            for options in (['--demo'],args):
                portable=subprocess.run([sys.executable,'-I','-S',str(kit),*options],cwd=root,capture_output=True,timeout=15)
                self.assertEqual(portable.returncode,1,portable.stderr)
                self.assertEqual(json.loads(portable.stdout),json.loads(source.stdout))
            self.assertEqual(kit.read_bytes(),payload);self.assertEqual(list(root.iterdir()),[kit])
        self.assertEqual({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (demo/'delivered').iterdir()},before)
if __name__=='__main__':unittest.main()
