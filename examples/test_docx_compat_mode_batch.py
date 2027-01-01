import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import subprocess
import sys
from examples.docx_compat_mode_batch import audit, SCHEMA
from examples.test_docx_compat_mode_receipt import fixture


def exercise(make):
    """Use both modes, with swapped deliveries and missing files."""
    with TemporaryDirectory() as td:
        root = Path(td)
        approved, stage = root/"approved", root/"stage"
        approved.mkdir()
        stage.mkdir()
        jobs = []
        for mode in ("14", "15"):
            name = f"{mode}.docx"
            raw = make(mode)
            (approved/name).write_bytes(raw)
            (stage/name).write_bytes(raw)
            jobs.append(dict(id=mode, approved=name, file=name,
                             approved_sha256=hashlib.sha256(raw).hexdigest()))
        data = json.dumps(dict(schema=SCHEMA, jobs=jobs)).encode()
        plan = root/"plan.json"
        plan.write_bytes(data)
        pin = hashlib.sha256(data).hexdigest()
        def check():
            result, code = audit(approved, stage, plan, pin)
            return code, [j["status"] for j in result["jobs"]]
        results = [check()]
        (stage/"14.docx").write_bytes(make("15"))
        (stage/"15.docx").write_bytes(make("14"))
        results.append(check())
        (stage/"14.docx").unlink()
        results.append(check())
        (stage/"15.docx").write_bytes(b"broken")
        results.append(check())
        (approved/"14.docx").write_bytes(make("15"))
        try:
            check()
        except ValueError:
            results.append("source pin rejected")
        return results


class BatchTest(unittest.TestCase):
    def test_cli(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            a, s = root/"approved", root/"stage"
            a.mkdir(); s.mkdir()
            raw = fixture(["15"])
            (a/"one.docx").write_bytes(raw)
            (s/"out.docx").write_bytes(raw)
            plan = root/"plan.json"
            data = json.dumps({"schema": SCHEMA, "jobs": [
                {"id":"one", "approved":"one.docx", "file":"out.docx",
                 "approved_sha256":hashlib.sha256(raw).hexdigest()}]}).encode()
            plan.write_bytes(data)
            args = [sys.executable, "-S", "-B", "-m", "examples.docx_compat_mode_batch",
                    "--approved", str(a), "--stage", str(s), "--plan", str(plan),
                    "--require-plan-sha256", hashlib.sha256(data).hexdigest()]
            for delivered, expected in [(raw, 0), (fixture(["14"]), 1), (b"bad", 2)]:
                (s/"out.docx").write_bytes(delivered)
                p = subprocess.run(args, capture_output=True, text=True, timeout=10)
                self.assertEqual(p.returncode, expected, p.stderr)
                self.assertEqual(json.loads(p.stdout)["jobs"][0]["id"], "one")

    def test_batch(self):
        self.assertEqual(exercise(lambda mode: fixture([mode])),
                         [(0, ["match", "match"]),
                          (1, ["different", "different"]),
                          (1, ["missing", "different"]),
                          (2, ["missing", "unavailable"]),
                          "source pin rejected"])


if __name__ == "__main__":
    unittest.main()
