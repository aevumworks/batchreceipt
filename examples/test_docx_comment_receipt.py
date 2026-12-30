import hashlib,importlib.util,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from examples.docx_comment_receipt import compare

@unittest.skipUnless(importlib.util.find_spec("docx"),"optional native writer required")
class ClassicCommentTests(unittest.TestCase):
    def test_native_rewrite_keeps_body_and_orphans_comment(self):
        from examples.docx_comment_replay import run
        rows=run()["cases"]
        self.assertEqual([x["matches"] for x in rows],[True,False,False,False,False])
        self.assertEqual([x["literal_equal"] for x in rows],[True,True,True,True,False])
        self.assertEqual([x["delivered_incomplete"] for x in rows],[0,0,0,1,0])
        self.assertEqual(rows[1]["changes"][0]["fields"],["range_start","range_end","reference","anchored_text"])
        self.assertEqual(rows[2]["changes"][0]["fields"],["literal_comment"])
        self.assertEqual(rows[4]["changes"][0]["fields"],["anchored_text"])

    def test_cli_exact_mismatch_and_invalid_approval(self):
        from examples.docx_comment_replay import fixture
        with tempfile.TemporaryDirectory(prefix="评审 comment ") as d:
            a,b=Path(d)/"approved.docx",Path(d)/"delivered.docx"
            raw=fixture("exact");a.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            cmd=[sys.executable,"-S","-B","-m","examples.docx_comment_receipt",str(a),str(b),"--require-approved-sha256",pin]
            for mode,code in (("exact",0),("moved",1),("rewrite",1)):
                candidate=fixture(mode);b.write_bytes(candidate)
                q=subprocess.run(cmd,capture_output=True);self.assertEqual(q.returncode,code,q.stderr)
                self.assertEqual(json.loads(q.stdout),compare(raw,candidate,pin))
                self.assertEqual(b.read_bytes(),candidate)
            self.assertEqual(subprocess.run(cmd[:-1]+["0"*64],capture_output=True).returncode,2)
            self.assertEqual(a.read_bytes(),raw)

if __name__=="__main__":unittest.main()
