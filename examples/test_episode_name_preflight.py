import unittest
import json
from pathlib import Path
from examples.episode_name_preflight import review
class TestEpisode(unittest.TestCase):
    def test_roster(self):
        paths=["Demo/Season 05/Season 05, Episode 01 One.mkv",
               "Demo/Season 05/Season 05, Episode 02 Two.mkv",
               "Demo/Season 05/S05E03 Three.mkv",
               "Demo/Season 05/Season 06 Episode 04 Wrong.mkv",
               "Demo/Season 05/unrecognized.mkv"]
        rows=review(paths)["rows"]
        self.assertEqual(rows[0]["candidate"],"Demo/Season 05/S05E01 One.mkv")
        self.assertEqual(rows[1]["episode"],2)
        self.assertEqual(rows[2]["issues"],[])
        self.assertIn("folder_season_disagrees",rows[3]["issues"])
        self.assertIn("unassessed_name",rows[4]["issues"])
    def test_collisions(self):
        rows=review(["剧集/Season 01/Season 1, Episode 1 Café.mkv",
                     "剧集/Season 01/s01e01 Cafe\u0301.MKV"])["rows"]
        for row in rows:
            self.assertIn("candidate_name_collision",row["issues"])
            self.assertIn("duplicate_episode_identity",row["issues"])
    def test_invalid(self):
        for paths in [[],["a/../b.mkv"],["C:/a.mkv"],["/a.mkv"],["a/b","a/b"],[42]]:
            with self.subTest(paths=paths),self.assertRaises(ValueError):review(paths)
    def test_native_observations(self):
        rows=json.loads((Path(__file__).parent/"jellyfin-episode-regex-observed.json").read_text())
        self.assertEqual(len(rows),27)
        self.assertEqual(sum(int(r["parsed"])!=r["episode"] for r in rows),8)
        self.assertTrue(all(r["kind"]=="comma" for r in rows if int(r["parsed"])!=r["episode"]))
    def test_realistic_roster(self):
        paths=[f"Show/Season {s:02d}/Season {s:02d}, Episode {e:02d} Title {e}.mkv" for s in range(1,12) for e in range(1,16)]
        rows=review(paths)["rows"]
        self.assertEqual(len(rows),165)
        self.assertTrue(all(row["issues"]==["comma_between_explicit_labels"] for row in rows))
        fixed=review([row["candidate"] for row in rows])
        self.assertTrue(fixed["matched"])
        self.assertEqual([(r["season"],r["episode"]) for r in rows],[(r["season"],r["episode"]) for r in fixed["rows"]])
