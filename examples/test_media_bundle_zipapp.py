import hashlib,io,json,shutil,subprocess,sys,tempfile,unittest,zipfile
from pathlib import Path
from examples.build_media_bundle_zipapp import build
from examples.episode_bundle_preflight import compare,inventory

ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/"examples/media-bundle/media-bundle.pyz"
PIN="8f87b1359dae456ef647d40d3ae1799362b97f6651840b076dc60eae1ddcd2cd"

class TestPortable(unittest.TestCase):
    def test_deterministic_exact_source(self):
        data=APP.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(),PIN)
        self.assertEqual(build(),data)
        self.assertEqual(build(),data)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertEqual(z.namelist(),["LICENSE","__main__.py","examples/__init__.py",
                "examples/episode_bundle_preflight.py","examples/episode_name_preflight.py","examples/media_bundle_cli.py"])
            self.assertEqual(z.read("LICENSE"),(ROOT/"LICENSE").read_bytes())
            for name in z.namelist():
                if name.startswith("examples/") and not name.endswith("__init__.py"):
                    self.assertEqual(z.read(name),(ROOT/name).read_bytes())
    def test_isolated_real_tree(self):
        with tempfile.TemporaryDirectory(prefix="portable bundle ") as td:
            root=Path(td);app=root/"独立 app.pyz";shutil.copyfile(APP,app)
            library=root/"媒体库";season=library/"Demo"/"Season 05";season.mkdir(parents=True)
            names=["Season 05, Episode 01 One.mkv","Season 05, Episode 01 One.zh.forced.srt","S05E02 Two.mkv"]
            for name in names:(season/name).write_bytes(name.encode())
            before={p.name:p.read_bytes() for p in season.iterdir()}
            def run(*args):
                return subprocess.run([sys.executable,"-I","-S","-B",str(app),*map(str,args)],cwd=root,
                                      capture_output=True,encoding="utf-8",timeout=20)
            bad=run("scan",library,"--json")
            self.assertEqual(bad.returncode,1,bad.stderr)
            self.assertEqual(json.loads(bad.stdout),compare(*inventory(library)))
            self.assertEqual(before,{p.name:p.read_bytes() for p in season.iterdir()})
            human=run("scan",library)
            self.assertEqual(human.returncode,1)
            self.assertIn("Candidate only:",human.stdout)
            self.assertIn("S05E01 One.zh.forced.srt",human.stdout)
            demo=run("demo","--json")
            self.assertEqual(demo.returncode,0,demo.stderr)
            self.assertTrue(json.loads(demo.stdout)["invented_demo"])
            self.assertFalse(json.loads(demo.stdout)["before"]["matched"])
            self.assertTrue(json.loads(demo.stdout)["candidate_roster"]["matched"])
            self.assertEqual(run("scan",root/"missing").returncode,2)
            clean=root/"clean";s=clean/"Demo"/"Season 05";s.mkdir(parents=True)
            (s/"S05E01 One.mkv").write_bytes(b"mock")
            (s/"S05E01 One.zh.forced.srt").write_bytes(b"mock")
            good=run("scan",clean,"--json")
            self.assertEqual(good.returncode,0,good.stderr)
            self.assertEqual(json.loads(good.stdout),compare(*inventory(clean)))
