import hashlib,io,json,subprocess,sys,tempfile,unittest,xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile
from batchreceipt import pptx_chart_roster_review
from scripts.build_zipapp import build
from examples.test_pptx_chart_axis_receipt_native import root

P="http://schemas.openxmlformats.org/presentationml/2006/main"
R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL="http://schemas.openxmlformats.org/package/2006/relationships"
C="http://schemas.openxmlformats.org/drawingml/2006/chart"
ROOT=Path(__file__).resolve().parent

def package(*,orphan=False,invalid=False,unused=False,missing=False,empty=False,style=False):
    b=io.BytesIO()
    with ZipFile(b,"w") as z:
        z.writestr("ppt/presentation.xml",f'<p:presentation xmlns:p="{P}" xmlns:r="{R}"><p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst></p:presentation>')
        z.writestr("ppt/_rels/presentation.xml.rels",f'<Relationships xmlns="{REL}"><Relationship Id="rId1" Type="{R}/slide" Target="slides/slide1.xml"/></Relationships>')
        node="" if empty else '<c:chart r:id="rId2"/>'
        z.writestr("ppt/slides/slide1.xml",f'<p:sld xmlns:p="{P}" xmlns:r="{R}" xmlns:c="{C}">{node}</p:sld>')
        if not empty:
            extra=f'<Relationship Id="rId3" Type="{R}/chart" Target="../charts/chart1.xml"/>' if unused else ""
            z.writestr("ppt/slides/_rels/slide1.xml.rels",f'<Relationships xmlns="{REL}"><Relationship Id="rId2" Type="{R}/chart" Target="../charts/chart1.xml"/>{extra}</Relationships>')
            if not missing:z.writestr("ppt/charts/chart1.xml",ET.tostring(root(x="-1") if invalid else root()))
        if style:z.writestr("ppt/charts/style1.xml",'<style xmlns="urn:synthetic-chart-style"/>')
        if orphan:z.writestr("ppt/charts/chart2.xml",ET.tostring(root()))
    return b.getvalue()

class ChartRosterTests(unittest.TestCase):
    def test_source_and_zipapp_parity(self):
        cases=[({},0),({"invalid":True},1),({"orphan":True},1),({"unused":True},1),
               ({"missing":True},2),({"empty":True},2),({"style":True},0)]
        with tempfile.TemporaryDirectory() as d:
            work=Path(d);app=work/"batchreceipt.pyz";app.write_bytes(build(ROOT))
            all_reports=[]
            for entry in (ROOT/"batchreceipt.py",app):
                reports=[]
                for i,(opts,code) in enumerate(cases):
                    raw=package(**opts);file=work/f"图表 {i}.pptx";file.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
                    args=[sys.executable,"-I","-S",str(entry),"--verify-pptx-chart-roster",str(file),"--require-sha256",pin]
                    p=subprocess.run(args,cwd=work,capture_output=True)
                    self.assertEqual(p.returncode,code,p.stderr)
                    reports.append(json.loads(p.stdout) if p.stdout else None)
                    self.assertEqual(file.read_bytes(),raw)
                    self.assertEqual(subprocess.run(args[:-1]+["0"*64],cwd=work,capture_output=True).returncode,2)
                all_reports.append(reports)
            self.assertEqual(*all_reports)
            self.assertEqual(all_reports[0][2]["orphan_chart_parts"],["ppt/charts/chart2.xml"])
            self.assertEqual(all_reports[0][3]["unused_chart_relationships"],[{"slide_id":"256","relationship_id":"rId3"}])
    def test_orphan_only_does_not_pass(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"orphan.pptx";raw=package(empty=True,orphan=True);p.write_bytes(raw)
            r=pptx_chart_roster_review(p,hashlib.sha256(raw).hexdigest())
            self.assertTrue(r["applicable"]);self.assertFalse(r["matches"])
            self.assertEqual(r["bindings"],[])
