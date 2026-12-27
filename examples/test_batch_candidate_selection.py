import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.batch_candidate_selection import select

ROOT = Path(__file__).resolve().parents[1]


def pin(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def result(ident, status="completed"):
    return json.dumps({"custom_id": ident, "response": {"status_code": 200,
                       "body": {"status": status}}, "error": None}).encode() + b"\n"


class BatchSelectionTests(unittest.TestCase):
    def test_exact_cli_original_order_and_bytes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            req, out, err, dest = [root / x for x in ("requests", "output", "errors", "candidate")]
            rows = [('{ "custom_id": "'+i+'", "url":"/v1/responses", "body":{"text":"中文","n":9007199254740993}}').encode()
                    for i in ("c", "a", "b", "d")]
            original = b"\r\n".join(rows)
            req.write_bytes(original)
            out.write_bytes(result("a")+result("b", "incomplete"))
            err.write_bytes(b'{"custom_id":"c","error":{"code":"fictional"}}\n')
            args = [sys.executable,"-S","-B","-m","examples.batch_candidate_selection", str(req),
                    "--require-requests-sha256",pin(req),"--output",str(out),"--require-output-sha256",pin(out),
                    "--errors",str(err),"--require-errors-sha256",pin(err), "--require-responses-completed",
                    "--reason","recorded_failures","--reason","unobserved","--reason","responses_not_completed",
                    "--out",str(dest)]
            proc=subprocess.run(args,cwd=ROOT,capture_output=True,timeout=30)
            self.assertEqual(proc.returncode,0,proc.stderr)
            report=json.loads(proc.stdout)
            self.assertEqual(report["selected_ids"],["c","b","d"])
            self.assertEqual(dest.read_bytes(),b"\r\n".join([rows[0],rows[2],rows[3]]))
            self.assertEqual(report["selected_sha256"],pin(dest))
            self.assertFalse(report["retry_authorized"])
            self.assertEqual(req.read_bytes(),original)
            self.assertEqual(subprocess.run(args,cwd=ROOT,capture_output=True,timeout=30).returncode,2)

    def test_ambiguous_wrong_pin_and_empty_never_create(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            req,out,dest=[root/x for x in ("request","output","candidate")]
            req.write_bytes(b'{"custom_id":"a"}\n{"custom_id":"b"}\n')
            def run():
                return select(req,pin(req),out,pin(out),None,None,["unobserved"],dest)
            for data in (result("a")+result("a"), result("x"), b'{"custom_id":"a","error":null}\n'):
                out.write_bytes(data)
                self.assertTrue(run()["selection_blocked"])
                self.assertFalse(dest.exists())
            out.write_bytes(result("a")+result("b"))
            self.assertFalse(run()["output_created"])
            with self.assertRaises(ValueError):
                select(req,pin(req),out,"0"*64,None,None,["unobserved"],dest)
            self.assertFalse(dest.exists())

    def test_scale_exact_selection_from_50000_requests(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);req,out,dest=[root/x for x in ("req","out","selected")]
            n=50000
            omitted={17,1999,49999}
            def line(i):return ('{"custom_id":"%05d","body":{"n":%d}}\n'%(i,i)).encode()
            req.write_bytes(b"".join(line(i) for i in range(n)))
            out.write_bytes(b"".join(result("%05d"%i) for i in reversed(range(n)) if i not in omitted))
            r=select(req,pin(req),out,pin(out),None,None,["unobserved"],dest)
            self.assertEqual(r["selected_count"],len(omitted))
            self.assertEqual(dest.read_bytes(),b"".join(line(i) for i in sorted(omitted)))
            self.assertFalse(r["retry_authorized"])
