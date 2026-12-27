import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from examples.batch_download_gate import receive


def row(ident):
    return json.dumps({"custom_id": ident, "response": {"status_code": 200},
                       "error": None}).encode() + b"\n"


class DownloadGateTests(unittest.TestCase):
    def test_exclusive_publication_and_identity(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            requests = root / "requests.jsonl"
            requests.write_bytes(b'{"custom_id":"a"}\n{"custom_id":"b"}\n')
            pin = hashlib.sha256(requests.read_bytes()).hexdigest()
            dest = root / "result.jsonl"
            for data in (row("a"), row("a") + row("a"), row("a") + row("x")):
                result = receive(requests, pin, [data], dest)
                self.assertFalse(result["published"])
                self.assertFalse(dest.exists())
            data = row("b") + row("a")
            result = receive(requests, pin, [data[:11], data[11:]], dest)
            self.assertTrue(result["published"])
            self.assertEqual(dest.read_bytes(), data)
            with self.assertRaises(FileExistsError):
                receive(requests, pin, [row("a")], dest)
            self.assertEqual(dest.read_bytes(), data)

    def test_failed_transfer_limit_pin_and_race_leave_no_replacement(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            requests = root / "requests.jsonl"
            requests.write_bytes(b'{"custom_id":"a"}\n')
            pin = hashlib.sha256(requests.read_bytes()).hexdigest()
            dest = root / "result.jsonl"
            def interrupted():
                yield row("a")
                raise OSError("fictional connection lost after a valid row")
            with self.assertRaises(OSError):
                receive(requests, pin, interrupted(), dest)
            with self.assertRaises(ValueError):
                receive(requests, pin, [row("a")], dest, max_bytes=1)
            with self.assertRaises(ValueError):
                receive(requests, "0"*64, [row("a")], dest)
            self.assertFalse(dest.exists())
            def competing():
                yield row("a")
                dest.write_bytes(b"existing producer")
            with self.assertRaises(FileExistsError):
                receive(requests, pin, competing(), dest)
            self.assertEqual(dest.read_bytes(), b"existing producer")
            self.assertEqual(set(root.iterdir()), {requests, dest})

    def test_native_sdk_loopback_when_installed(self):
        import importlib.util
        if not (importlib.util.find_spec("openai") and importlib.util.find_spec("httpx2")):
            self.skipTest("native SDK not installed")
        from examples.batch_download_native_replay import replay
        expected = json.loads(Path(__file__).with_name("batch-download-observed.json").read_text())
        self.assertEqual(replay(), expected)
