import hashlib,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from examples.mux_role_stage import generate,file_digest
class StageTests(unittest.TestCase):
    def test_existing_destination(self):
        with tempfile.TemporaryDirectory() as d:
            s=Path(d)/"s.mkv";s.write_bytes(b"source")
            t=Path(d)/"t.mkv";t.write_bytes(b"old")
            with self.assertRaises(ValueError):generate(s,[],t,file_digest(s))
            self.assertEqual(t.read_bytes(),b"old")
    def test_stale_source_pin(self):
        with tempfile.TemporaryDirectory() as d:
            s=Path(d)/"s.mkv";s.write_bytes(b"source");t=Path(d)/"t.mkv"
            with patch("examples.mux_role_stage.capture") as call:
                with self.assertRaises(ValueError):generate(s,[],t,"0"*64)
                call.assert_not_called()
            self.assertFalse(t.exists())
    def test_same_path(self):
        with tempfile.TemporaryDirectory() as d:
            s=Path(d)/"s.mkv";s.write_bytes(b"source")
            with self.assertRaises(ValueError):generate(s,[],s,file_digest(s))
            self.assertEqual(s.read_bytes(),b"source")
if __name__=="__main__":unittest.main()
