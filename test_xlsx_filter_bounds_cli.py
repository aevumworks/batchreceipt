"""Source/zipapp parity for a minimal synthetic worksheet declaration."""
import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from zipfile import ZipFile
from scripts.build_zipapp import build
ROOT=Path(__file__).resolve().parent

def fixture(path,ref):
    ns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    p="http://schemas.openxmlformats.org/package/2006/relationships"
    with ZipFile(path,"w") as z:
        z.writestr("xl/workbook.xml",f'<workbook xmlns="{ns}" xmlns:r="{r}"><sheets><sheet name="Report" r:id="r1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels",f'<Relationships xmlns="{p}"><Relationship Id="r1" Type="{r}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        filter_node=f'<autoFilter ref="{ref}"/>' if ref else ""
        z.writestr("xl/worksheets/sheet1.xml",f'<worksheet xmlns="{ns}">{filter_node}</worksheet>')

class FilterBoundsCliTests(unittest.TestCase):
    def test_source_zipapp_parity(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);archive=root/"batchreceipt.pyz";archive.write_bytes(build(ROOT))
            plan=root/"approved.json";raw=b'{"sheet":"Report","start_row":0,"start_col":0,"data_rows":1,"columns":27}'
            plan.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            rows=[]
            for entry in (ROOT/"batchreceipt.py",archive):
                results=[]
                for i,(ref,wanted) in enumerate((("A1:AA2","matched"),("A1:BA2","different"),("XFD1:XFE2","invalid"),(None,"missing"))):
                    x=root/f"case-{i}.xlsx";fixture(x,ref);before=x.read_bytes()
                    args=[sys.executable,"-I","-S",str(entry),"--verify-xlsx-filter-bounds",
                          str(x),str(plan),"--require-plan-sha256",pin]
                    p=subprocess.run(args,cwd=root,capture_output=True)
                    self.assertEqual(p.returncode,int(wanted!="matched"),p.stderr)
                    result=json.loads(p.stdout)
                    self.assertEqual(result["range_status"],wanted)
                    self.assertEqual(x.read_bytes(),before);self.assertEqual(plan.read_bytes(),raw)
                    results.append(result)
                stale=subprocess.run(args[:-1]+["0"*64],cwd=root,capture_output=True)
                self.assertEqual(stale.returncode,2,stale.stderr);self.assertFalse(stale.stdout)
                rows.append(results)
            self.assertEqual(rows[0],rows[1])
