"""Source and zipapp parity for selected chart parts."""
import hashlib,json,subprocess,sys,tempfile,unittest,xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile
from scripts.build_zipapp import build
from examples.test_pptx_chart_axis_receipt_native import root
ROOT=Path(__file__).resolve().parent
class ChartAxisCliTests(unittest.TestCase):
    def test_source_zipapp_parity(self):
        with tempfile.TemporaryDirectory() as d:
            work=Path(d);app=work/"batchreceipt.pyz";app.write_bytes(build(ROOT))
            reports=[]
            for entry in (ROOT/"batchreceipt.py",app):
                entries=[]
                for i,(chart,code) in enumerate(((root(),0),(root(x="-1"),1),(root(cross="999"),1))):
                    file=work/f"chart-{i}.pptx"
                    with ZipFile(file,"w") as z:z.writestr("ppt/charts/chart1.xml",ET.tostring(chart))
                    raw=file.read_bytes();pin=hashlib.sha256(raw).hexdigest()
                    args=[sys.executable,"-I","-S",str(entry),"--verify-pptx-chart-axes",str(file),"--part","ppt/charts/chart1.xml","--require-sha256",pin]
                    p=subprocess.run(args,cwd=work,capture_output=True)
                    self.assertEqual(p.returncode,code,p.stderr)
                    report=json.loads(p.stdout);self.assertEqual(report["matches"],code==0)
                    entries.append(report);self.assertEqual(file.read_bytes(),raw)
                    stale=subprocess.run(args[:-1]+["0"*64],cwd=work,capture_output=True)
                    self.assertEqual(stale.returncode,2,stale.stderr)
                reports.append(entries)
            self.assertEqual(reports[0],reports[1])
if __name__=="__main__":unittest.main()
