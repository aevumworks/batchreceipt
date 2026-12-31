import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from examples import m4b_cover_receipt as receipt

class CoverTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path=Path(self.directory.name)/"book.m4b"
        self.path.write_bytes(b"test")
    def test_explicit_attached_picture_only(self):
        for attached in (0,1):
            row={"index":2,"codec_type":"video","width":1,"height":1,"disposition":{"attached_pic":attached}}
            with patch.object(receipt,"run",side_effect=[json.dumps({"streams":[row]}).encode(),b"\x00\xff\x00\xff"]) as run:
                result=receipt.inspect(self.path,True)
                self.assertEqual(result["count"],attached)
                self.assertEqual(run.call_count,1+attached)
    def test_duplicate_and_missing_cover(self):
        row={"index":2,"codec_type":"video","disposition":{"attached_pic":1}}
        for rows in ([],[row,row]):
            with patch.object(receipt,"run",return_value=json.dumps({"streams":rows}).encode()) as run:
                self.assertEqual(receipt.inspect(self.path,True),{"count":len(rows)})
                self.assertEqual(run.call_count,1)
    def test_same_rgba_but_geometry_differs(self):
        reports=[]
        for w,h in ((2,1),(1,2)):
            row={"index":2,"codec_type":"video","width":w,"height":h,"disposition":{"attached_pic":1}}
            with patch.object(receipt,"run",side_effect=[json.dumps({"streams":[row]}).encode(),bytes(8)]):
                reports.append(receipt.inspect(self.path,True))
        self.assertEqual(reports[0]["rgba_sha256"],reports[1]["rgba_sha256"])
        self.assertNotEqual(reports[0],reports[1])
    def test_invalid_pixel_count(self):
        row={"index":2,"codec_type":"video","width":999999,"height":999999,"disposition":{"attached_pic":1}}
        with patch.object(receipt,"run",return_value=json.dumps({"streams":[row]}).encode()) as run:
            with self.assertRaises(ValueError):receipt.inspect(self.path,True)
            self.assertEqual(run.call_count,1)
    def test_wrong_pin_never_calls_decoder(self):
        ref=self.path.with_suffix(".png");ref.write_bytes(b"approval")
        with patch.object(receipt,"inspect") as inspect,patch("builtins.print"):
            self.assertEqual(receipt.main([str(ref),str(self.path),"--require-approved-sha256","0"*64]),2)
            inspect.assert_not_called()
