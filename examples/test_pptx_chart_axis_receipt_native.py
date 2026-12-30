import unittest,xml.etree.ElementTree as ET,zipfile,io,hashlib,tempfile,subprocess,sys
from pathlib import Path
from examples.pptx_chart_axis_receipt import review_xml,review,C
def root(x="10",y="20",cross="20",reference="20"):
    return ET.fromstring(f'<c:chartSpace xmlns:c="{C[1:-1]}"><c:chart><c:plotArea><c:barChart><c:axId val="{x}"/><c:axId val="{reference}"/></c:barChart><c:catAx><c:axId val="{x}"/><c:crossAx val="{cross}"/></c:catAx><c:valAx><c:axId val="{y}"/><c:crossAx val="{x}"/></c:valAx></c:plotArea></c:chart></c:chartSpace>')
class Tests(unittest.TestCase):
    def test_axis_graph(self):
        self.assertTrue(review_xml(root())["matches"])
        self.assertTrue(review_xml(root(" +00010 ","4294967295","4294967295","4294967295"))["matches"])
        for changes in ({"x":"-1"},{"y":"4294967296","cross":"4294967296","reference":"4294967296"},{"cross":"999"},{"reference":"10"},{"y":"10","cross":"10","reference":"10"}):
            self.assertFalse(review_xml(root(**changes))["matches"])
    def test_axisless(self):
        r=ET.fromstring(f'<c:chartSpace xmlns:c="{C[1:-1]}"><c:chart><c:plotArea><c:pieChart/></c:plotArea></c:chart></c:chartSpace>')
        self.assertFalse(review_xml(r)["applicable"])
    def test_cli_readonly(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"chart.pptx"
            for obj,code in ((root(),0),(root(x="-1"),1)):
                with zipfile.ZipFile(p,"w") as z:z.writestr("ppt/charts/chart1.xml",ET.tostring(obj))
                raw=p.read_bytes();pin=hashlib.sha256(raw).hexdigest()
                r=subprocess.run([sys.executable,"-m","examples.pptx_chart_axis_receipt",str(p),"--part","ppt/charts/chart1.xml","--require-sha256",pin],capture_output=True)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertEqual(p.read_bytes(),raw)
                with self.assertRaises(ValueError):review(p,"ppt/charts/chart1.xml","0"*64)
if __name__=="__main__":unittest.main()
