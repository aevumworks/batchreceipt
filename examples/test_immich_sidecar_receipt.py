import json,unittest,hashlib
from pathlib import Path
from examples.immich_sidecar_receipt import check
D=Path(__file__).with_name("immich-sidecar-demo")
class SidecarTest(unittest.TestCase):
    def test_native_source_boundary(self):
        d=json.loads(Path(__file__).with_name("immich-sidecar-observed.json").read_text())
        self.assertEqual(len(d["observed"]),16)
        self.assertEqual(sum(not x["approvedMatches"] for x in d["observed"]),8)
        for x in d["observed"]:
            self.assertEqual(x["originalSha"],hashlib.sha256((D/f"moon.{x['extension']}").read_bytes()).hexdigest())
        wanted=[{"asset":n,"sidecar":n+".xmp"} for n in ("moon.jpg","moon.mp4")]
        for row,accepted in zip(d["sequence"],(False,False,True)):
            observed=[{"asset":n,"sidecar":v} for n,v in zip(("moon.jpg","moon.mp4"),row["chosen"])]
            self.assertEqual(check(wanted,observed)["accepted"],accepted)
        self.assertEqual([r["writes"] for r in d["sequence"]],[2,0,2])
    def test_roster(self):
        plan=[dict(asset="a",sidecar="a.xmp"),dict(asset="b",sidecar="b.xmp")]
        self.assertTrue(check(plan,plan)["accepted"])
        self.assertFalse(check(plan,[dict(asset="a",sidecar="b.xmp"),plan[1]])["accepted"])
        with self.assertRaises(ValueError):check(plan,plan[:1])
