import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.batch_candidate_selection import select
from examples.batch_recovered_assembly import assemble

ROOT=Path(__file__).resolve().parents[1]


def pin(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def row(ident, value, state="completed"):
    return json.dumps({"custom_id":ident,"response":{"status_code":200,
                      "body":{"status":state,"value":value}},"error":None},
                      ensure_ascii=False).encode("utf8")


class RecoveredAssemblyTests(unittest.TestCase):
    def test_actual_selection_then_assembly_cli_and_wrong_sources(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            req,old,chosen,new,dest=[root/n for n in ("requests","old","selected","new","assembled")]
            req.write_bytes(b'{"custom_id":"a","url":"/v1/responses"}\r\n'
                            b'{"custom_id":"b","url":"/v1/responses","body":{"n":9007199254740993}}\r\n'
                            b'{"custom_id":"c","url":"/v1/responses"}')
            old.write_bytes(row("c","原版 c")+b"\n"+row("a","原版 a"))
            chosen_report=select(req,pin(req),old,pin(old),None,None,["unobserved"],chosen,
                                 require_responses_completed=True)
            self.assertEqual(chosen_report["selected_ids"],["b"])
            new.write_bytes(row("b","补件 b"))
            def cmd():
                args=[sys.executable,"-S","-B","-m","examples.batch_recovered_assembly"]
                for name,p in zip(("requests","original","candidates","recovered"),(req,old,chosen,new)):
                    args.extend(("--"+name,str(p),"--require-"+name+"-sha256",pin(p)))
                return subprocess.run(args+["--out",str(dest),"--require-responses-completed"],
                                      cwd=ROOT,capture_output=True,timeout=30)
            valid_new=new.read_bytes()
            for damaged in (row("a","must not overwrite"),row("b","duplicate")+b"\n"+row("b","overlap"),
                            row("b","partial","incomplete")):
                new.write_bytes(damaged)
                r=cmd()
                self.assertEqual(r.returncode,1,r.stderr)
                self.assertFalse(dest.exists())
            new.write_bytes(valid_new)
            valid_chosen=chosen.read_bytes()
            chosen.write_bytes(valid_chosen.replace(b"9007199254740993",b"9007199254740992"))
            self.assertEqual(cmd().returncode,1)
            self.assertFalse(dest.exists())
            chosen.write_bytes(valid_chosen)
            before={p:p.read_bytes() for p in (req,old,chosen,new)}
            r=cmd()
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(dest.read_bytes(),row("a","原版 a")+b"\n"+row("b","补件 b")+b"\n"+row("c","原版 c")+b"\n")
            self.assertEqual(json.loads(r.stdout)["assembled_sha256"],pin(dest))
            self.assertEqual(cmd().returncode,2)
            self.assertEqual(before,{p:p.read_bytes() for p in before})

    def test_prior_incomplete_is_not_overwritten(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);req,old,chosen,new,dest=[root/n for n in ("req","old","chosen","new","dest")]
            req.write_bytes(b'{"custom_id":"a","url":"/v1/responses"}\n{"custom_id":"b","url":"/v1/responses"}\n')
            old.write_bytes(row("a","partial","incomplete")+b"\n")
            chosen.write_bytes(b'{"custom_id":"b","url":"/v1/responses"}\n')
            new.write_bytes(row("b","complete")+b"\n")
            args=[v for p in (req,old,chosen,new) for v in (p,pin(p))]
            r=assemble(*args,dest,require_responses_completed=True)
            self.assertFalse(r["published"])
            self.assertFalse(dest.exists())
            args[-1]="0"*64
            with self.assertRaises(ValueError):assemble(*args,dest)

    def test_50000_requests_three_missing_recovered_exact_original_order(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);req,old,chosen,new,dest=[root/n for n in ("req","old","chosen","new","dest")]
            n=50000;missing={17,1999,49999}
            def request(i):return ('{"custom_id":"%05d","body":{"n":%d}}\n'%(i,i)).encode()
            def output(i):return row("%05d"%i,"result:"+str(i))+b"\n"
            req.write_bytes(b"".join(request(i) for i in range(n)))
            old.write_bytes(b"".join(output(i) for i in reversed(range(n)) if i not in missing))
            selected=select(req,pin(req),old,pin(old),None,None,["unobserved"],chosen)
            self.assertEqual(selected["selected_count"],3)
            new.write_bytes(b"".join(output(i) for i in sorted(missing,reverse=True)))
            args=[v for p in (req,old,chosen,new) for v in (p,pin(p))]
            report=assemble(*args,dest)
            self.assertEqual((report["original_success_count"],report["recovered_count"]),(49997,3))
            self.assertEqual(dest.read_bytes(),b"".join(output(i) for i in range(n)))
            self.assertEqual(report["assembled_sha256"],pin(dest))
