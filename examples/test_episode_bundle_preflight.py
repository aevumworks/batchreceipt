import hashlib
import tempfile
from pathlib import Path
import unittest
from examples.episode_bundle_preflight import inventory,compare

class TestBundle(unittest.TestCase):
    def test_actual_tree(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);season=root/"动画"/"Season 05";season.mkdir(parents=True)
            names=["Season 05, Episode 01 One.mkv","Season 05, Episode 01 One.zh.forced.ass",
                   "Season 05, Episode 01 One.commentary.ja.aac","Season 05, Episode 02 Two.mkv",
                   "Season 05, Episode 02 Two.en.srt","S05E03 Three.mkv","S05E03 Three.en.srt",
                   "orphan.en.srt"]
            for name in names:(season/name).write_bytes(name.encode())
            (season/"S05E01 One.zh.forced.ass").mkdir()
            def snapshots():
                return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}
            before=snapshots();r=compare(*inventory(root))
            self.assertEqual(r["video_count"],3)
            self.assertEqual(r["sidecar_count"],5)
            side={Path(x["path"]).name:x for x in r["sidecars"]}
            a=side[names[1]]
            self.assertEqual(a["candidate"],"动画/Season 05/S05E01 One.zh.forced.ass")
            self.assertIn("occupied_candidate",a["issues"])
            self.assertEqual(side[names[2]]["candidate"],"动画/Season 05/S05E01 One.commentary.ja.aac")
            self.assertEqual(side[names[6]]["issues"],[])
            self.assertEqual(side[names[7]]["issues"],["unassociated_sidecar"])
            self.assertFalse(r["matched"])
            self.assertEqual(before,snapshots())
    def test_ambiguity_and_collision(self):
        a="Show/Season 1/Season 1, Episode 1 A"
        b=a+".v2"
        rows=[a+".mkv",b+".mkv",b+".en.srt"]
        out=compare(rows,rows)
        self.assertEqual(out["sidecars"][0]["issues"],["ambiguous_sidecar_owner"])
        self.assertTrue(all("ambiguous_sidecar_owner" in x["issues"] for x in out["videos"]))
        self.assertNotIn("candidate",out["sidecars"][0])
    def test_165_actual_bundle_paths(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            for season in range(1,12):
                folder=root/"Show"/f"Season {season:02d}";folder.mkdir(parents=True)
                for episode in range(1,16):
                    stem=f"Season {season:02d}, Episode {episode:02d} 标题 {episode}"
                    for suffix in (".mkv",".zh.forced.srt",".en.sdh.ass",".commentary.ja.aac"):
                        (folder/(stem+suffix)).write_bytes(b"synthetic archive control")
            files,occupied,skipped=inventory(root)
            result=compare(files,occupied,skipped)
            self.assertEqual((result["video_count"],result["sidecar_count"]),(165,495))
            self.assertTrue(all("candidate" in row for row in result["videos"]+result["sidecars"]))
            candidates=[row["candidate"] for row in result["videos"]+result["sidecars"]]
            fixed=compare(candidates,candidates)
            self.assertTrue(fixed["matched"])
            self.assertEqual(inventory(root),(files,occupied,skipped))
    def test_clean(self):
        names=["Demo/Season 01/S01E01 One.mkv","Demo/Season 01/S01E01 One.ja.forced.srt"]
        self.assertTrue(compare(names,names)["matched"])
        self.assertFalse(compare(names,names,["skip"])["matched"])
    def test_link(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/"other").mkdir()
            try:(root/"alias").symlink_to(root/"other",target_is_directory=True)
            except OSError:self.skipTest("symlink unavailable")
            self.assertEqual(inventory(root)[2],["alias"])
