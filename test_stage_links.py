"""Artifact paths in an ordinary stage must not traverse links or junctions."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from batchreceipt import inspect_artifact

PROGRAM = Path(__file__).resolve().with_name("batchreceipt.py")


class StageLinkTests(unittest.TestCase):
    def test_reparse_metadata_is_checked_even_without_expected_digest(self):
        # Model only Windows metadata on a regular local directory. The
        # separate native Windows test below exercises a real junction.
        with tempfile.TemporaryDirectory() as td:
            stage = Path(td)
            folder = stage / "nested"
            folder.mkdir()
            (folder / "a.json").write_bytes(b'{}')
            original = Path.lstat

            class ReparseDirectory:
                st_file_attributes = 0x400
                st_mode = stat.S_IFDIR | 0o700

            def lstat(path):
                return ReparseDirectory() if path == folder else original(path)

            art = {"path": "nested/a.json", "kind": "json"}
            self.assertEqual(inspect_artifact(stage, art, "a"), ("ok", 2))
            with patch.object(Path, "lstat", lstat), patch.object(
                    stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400, create=True):
                for digest in (None, hashlib.sha256(b'{}').hexdigest()):
                    spec = {**art, **({"expected_sha256": digest} if digest else {})}
                    with self.subTest(pinned=bool(digest)):
                        self.assertEqual(inspect_artifact(stage, spec, "a"),
                                         ("symlink", None))

    @unittest.skipUnless(os.name == "nt", "requires a real Windows junction")
    def test_native_windows_junction_is_not_a_delivered_artifact(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            outside = root / "separate-fixture"
            outside.mkdir()
            original = b'{"id":"a"}'
            (outside / "a.json").write_bytes(original)
            contract = root / "contract.json"
            for linked in (False, True):
                for pinned in (False, True):
                    stage = root / f"stage-{linked}-{pinned}"
                    art = {"path": "nested/a.json", "kind": "json", "identity_key": "id"}
                    if pinned:
                        art["expected_sha256"] = hashlib.sha256(original).hexdigest()
                    contract.write_text(json.dumps({"version": 1, "inputs": [
                        {"id": "a", "artifacts": [art]}]}), encoding="utf-8")
                    producer = (
                        "import subprocess,sys;from pathlib import Path;"
                        "s=Path(sys.argv[1]);d=s/'nested';"
                        "subprocess.run(['cmd','/c','mklink','/J',str(d),sys.argv[2]],check=True)"
                        if linked else
                        "import sys;from pathlib import Path;"
                        "d=Path(sys.argv[1])/'nested';d.mkdir();"
                        f"(d/'a.json').write_bytes({original!r})")
                    try:
                        result = subprocess.run(
                            [sys.executable, str(PROGRAM), "--contract", str(contract),
                             "--stage", str(stage), "--", sys.executable, "-c", producer,
                             "{out}", str(outside)], capture_output=True, text=True, timeout=20)
                        report = json.loads(result.stdout)
                        self.assertEqual(report["producer_exit"], 0, result.stderr)
                        if linked:
                            link = stage / "nested"
                            self.assertTrue(link.lstat().st_file_attributes
                                            & stat.FILE_ATTRIBUTE_REPARSE_POINT)
                            # The old unpinned predicate sees an ordinary file
                            # through this junction even though it is not delivered.
                            self.assertFalse(link.is_symlink())
                            self.assertTrue((link / "a.json").is_file())
                        self.assertEqual(result.returncode, int(linked), result.stderr)
                        self.assertEqual(report["inputs"][0]["artifacts"][0]["status"],
                                         "symlink" if linked else "ok")
                        self.assertEqual((outside / "a.json").read_bytes(), original)
                    finally:
                        if linked and (stage / "nested").exists():
                            os.rmdir(stage / "nested")
