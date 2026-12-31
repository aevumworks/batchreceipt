import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from examples import m4b_delivery_receipt as r

CONTRACT={"audio":{"count":1,"sample_rate":16000,"channels":1,"pcm_s16le_sha256":"a"*64},
          "cover":{"count":1,"width":32,"height":32,"rgba_sha256":"b"*64},
          "chapters":[{"title":"Intro","start_us":0,"end_us":1000000}]}
CHAPTER={"chapters":[{"start":0,"end":1000,"time_base":"1/1000","tags":{"title":"Intro"}}]}

class Tests(unittest.TestCase):
    def test_axes_do_not_mask_each_other(self):
        import itertools
        for a,b,c in itertools.product((True,False),repeat=3):
            with patch.object(r,"audio",return_value=CONTRACT["audio"] if a else {"count":0}),patch.object(r,"inspect",return_value=CONTRACT["cover"] if b else {"count":0}),patch.object(r,"probe",return_value=CHAPTER if c else {"chapters":[]}):
                result=r.verify(Path("unused"),CONTRACT)
            self.assertEqual(result["axes"],{"audio":a,"cover":b,"chapters":c})
            self.assertEqual(result["matched"],a and b and c)
    def test_contract_requires_every_axis_exactly(self):
        for key in CONTRACT:
            with self.assertRaises(ValueError):r.check_contract({k:v for k,v in CONTRACT.items() if k!=key})
        c=copy.deepcopy(CONTRACT);c["audio"]["count"]=True
        with self.assertRaises(ValueError):r.check_contract(c)
    def test_rate_and_channel_are_distinct_from_pcm_hash(self):
        for key,v in (("sample_rate",8000),("channels",2)):
            audio=copy.deepcopy(CONTRACT["audio"]);audio[key]=v
            with patch.object(r,"audio",return_value=audio),patch.object(r,"inspect",return_value=CONTRACT["cover"]),patch.object(r,"probe",return_value=CHAPTER):
                self.assertFalse(r.verify(Path("unused"),CONTRACT)["axes"]["audio"])
    def test_wrong_contract_pin_never_probes(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"contract.json";p.write_text("{}")
            with patch.object(r,"verify") as verify,patch("builtins.print"):
                self.assertEqual(r.main(["verify",str(p),"missing.m4b","--require-contract-sha256","0"*64]),2)
                verify.assert_not_called()
