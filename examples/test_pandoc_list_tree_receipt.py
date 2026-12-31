import hashlib,json,subprocess,sys,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from examples.pandoc_list_tree_receipt import project,review

def plain(s):
    return {"t":"Plain","c":[{"t":"Str","c":s}]}
def ordered(start,style,items):
    return {"t":"OrderedList","c":[[start,{"t":style},{"t":"DefaultDelim"}],items]}
def document(start=3,style="LowerAlpha",lost=False):
    return {"blocks":[ordered(1,"DefaultStyle",[[plain("Parent"),plain("gamma") if lost else ordered(start,style,[[plain("gamma")]])]])]}
class ListTreeTests(unittest.TestCase):
    def test_tree_start_style_and_parentage(self):
        source=document()
        self.assertTrue(review(source,source)["match"])
        for actual in (document(2),document(style="LowerRoman"),document(lost=True)):
            self.assertFalse(review(source,actual)["match"])
        r=review(source,document(lost=True));self.assertEqual(r["expected"],{"lists":2,"items":2});self.assertEqual(r["observed"],{"lists":1,"items":1})
        with self.assertRaises(ValueError):project({"blocks":[{"t":"RawBlock","c":["html","<p>text</p>"]}]})
    def test_cli_pin_and_unchanged_files(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"source.json";q=Path(d)/"target.json";raw=json.dumps(document()).encode();p.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            for doc,code in ((document(),0),(document(lost=True),1)):
                data=json.dumps(doc).encode();q.write_bytes(data)
                cmd=[sys.executable,"-S","-B","-m","examples.pandoc_list_tree_receipt",str(p),str(q),"--approved-sha256"]
                self.assertEqual(subprocess.run(cmd+[pin],capture_output=True).returncode,code)
                self.assertEqual(subprocess.run(cmd+["0"*64],capture_output=True).returncode,2)
                self.assertEqual(p.read_bytes(),raw);self.assertEqual(q.read_bytes(),data)
