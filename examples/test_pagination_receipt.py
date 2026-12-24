import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from pagination_receipt import check, read_json


def page(request, next_cursor, more, ids):
    return {"request": request, "next": next_cursor, "has_more": more, "ids": ids}


class PaginationReceiptTests(unittest.TestCase):
    def setUp(self):
        self.trace = [page(None,"c1",True,["first"]), page("c1","c2",True,[]),
                      page("c2",None,False,["last"])]

    def test_empty_intermediate_page_requires_following_cursor(self):
        self.assertTrue(check(self.trace, ["first","last"])["matched"])
        r = check(self.trace[:2], ["first"])
        self.assertFalse(r["matched"])
        self.assertEqual(r["trace_problems"], [{"page":2,"reason":"trace_ended_before_terminal"}])
        self.assertFalse(check([self.trace[0],self.trace[2]], ["first","last"])["matched"])

    def test_terminal_marker_not_item_count_or_leftover_cursor(self):
        self.assertTrue(check([page(None,None,False,[])],[])["matched"])
        self.assertTrue(check([page(None,"unused",False,[])],[])["matched"])
        self.assertFalse(check([page(None,None,True,[])],[])["matched"])
        self.assertFalse(check([page(None,"unused",False,[]),self.trace[2]],["last"])["matched"])

    def test_loop_duplicate_and_same_count_swap(self):
        self.assertFalse(check([page(None,"a",True,[]),page("a","a",True,[])],[])["matched"])
        self.assertFalse(check([page(None,"a",True,["x"]),page("a",None,False,["x"])],["x","x"])["matched"])
        r = check(self.trace,["last","first"])
        self.assertEqual(r["different_export_positions"], [1,2])
        self.assertFalse(r["matched"])
        self.assertFalse(check(self.trace,["first"])["matched"])

    def test_invalid_trace_and_cli_exit_codes(self):
        with self.assertRaises(ValueError): check([],[])
        with self.assertRaises(ValueError): check([page(None,None,None,[])],[])
        with TemporaryDirectory() as tmp:
            t,e = Path(tmp)/"trace.json", Path(tmp)/"export.json"
            e.write_text(json.dumps(["first","last"]),encoding="utf-8")
            script = str(Path(__file__).with_name("pagination_receipt.py"))
            for trace,code in ((self.trace,0),(self.trace[:2],1),([],2)):
                t.write_text(json.dumps(trace),encoding="utf-8")
                p = subprocess.run([sys.executable,script,str(t),str(e)],capture_output=True,text=True)
                self.assertEqual(p.returncode,code,p.stderr)
            t.write_text('[{"request":null,"request":"x"}]',encoding="utf-8")
            with self.assertRaises(ValueError): read_json(t)
