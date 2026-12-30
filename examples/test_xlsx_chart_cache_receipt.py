import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

try:
    import openpyxl
    import xlsxwriter
except ImportError:
    openpyxl=xlsxwriter=None

from examples.xlsx_chart_binding_receipt import compare
from examples.xlsx_chart_cache_receipt import review, numeric
from examples.xlsx_merge_receipt import S,R,P
from examples.xlsx_chart_binding_receipt import C,X

ROOT=Path(__file__).resolve().parents[1]


def write(path,values=(10,20,30),cats=("Jan","Feb","Mar")):
    with xlsxwriter.Workbook(path) as w:
        ws=w.add_worksheet("Data");ws.write_row("A1",["Month","Amount"]);ws.write_column("A2",["Jan","Feb","Mar"]);ws.write_column("B2",[10,20,30]);c=w.add_chart({"type":"column"})
        c.add_series({"categories":"=Data!$A$2:$A$4","values":"=Data!$B$2:$B$4","values_data":list(values),"categories_data":list(cats)})
        ws.insert_chart("D2",c)


def worksheet(path):
    with ZipFile(path) as z:return z.read("xl/worksheets/sheet1.xml")


def pin(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def write_minimal(path, cache):
    # Dependency-free selected OOXML parts; not a full office-renderable workbook.
    with ZipFile(path,"w") as z:
        z.writestr("xl/workbook.xml",f'<workbook xmlns="{S}" xmlns:r="{R}"><sheets><sheet name="Data" r:id="r1"/></sheets></workbook>')
        def rel(part,kind,target):
            z.writestr(part,f'<Relationships xmlns="{P}"><Relationship Id="r1" Type="{R}/{kind}" Target="{target}"/></Relationships>')
        rel("xl/_rels/workbook.xml.rels","worksheet","worksheets/sheet1.xml")
        z.writestr("xl/worksheets/sheet1.xml",f'<worksheet xmlns="{S}" xmlns:r="{R}"><drawing r:id="r1"/></worksheet>')
        rel("xl/worksheets/_rels/sheet1.xml.rels","drawing","../drawings/drawing1.xml")
        z.writestr("xl/drawings/drawing1.xml",f'<xdr:wsDr xmlns:xdr="{X}" xmlns:c="{C}" xmlns:r="{R}"><c:chart r:id="r1"/></xdr:wsDr>')
        rel("xl/drawings/_rels/drawing1.xml.rels","chart","../charts/chart1.xml")
        points="".join(f'<c:pt idx="{i}"><c:v>{v}</c:v></c:pt>' for i,v in enumerate(cache))
        z.writestr("xl/charts/chart1.xml",f'<c:chartSpace xmlns:c="{C}"><c:chart><c:plotArea><c:barChart><c:ser><c:order val="0"/><c:cat><c:strRef><c:f>Data!$A$1:$A$3</c:f><c:strCache><c:ptCount val="3"/><c:pt idx="0"><c:v>A</c:v></c:pt><c:pt idx="1"><c:v>B</c:v></c:pt><c:pt idx="2"><c:v>C</c:v></c:pt></c:strCache></c:strRef></c:cat><c:val><c:numRef><c:f>Data!$B$1:$B$3</c:f><c:numCache><c:ptCount val="3"/>{points}</c:numCache></c:numRef></c:val></c:ser></c:barChart></c:plotArea></c:chart></c:chartSpace>')


class ChartCacheTests(unittest.TestCase):
    @unittest.skipUnless(openpyxl and xlsxwriter,"requires native chart writer and reader")
    def test_native_equal_worksheet_and_binding_but_wrong_caches(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);a=root/"reference.xlsx";write(a);ref=worksheet(a)
            cases=[("same",(10,20,30),("Jan","Feb","Mar"),True),
                   ("wrong-number",(10,200,30),("Jan","Feb","Mar"),False),
                   ("wrong-label",(10,20,30),("Jan","Other","Mar"),False),
                   ("reordered-numbers",(30,20,10),("Jan","Feb","Mar"),False),
                   ("sparse-number",(10,None,30),("Jan","Feb","Mar"),False)]
            for name,values,cats,expected in cases:
                with self.subTest(name=name):
                    p=root/(name+".xlsx");write(p,values,cats)
                    self.assertEqual(worksheet(p),ref);self.assertTrue(compare(a,p,"Data")["matches"])
                    native=openpyxl.load_workbook(p)
                    try:
                        series=native["Data"]._charts[0].series[0]
                        self.assertEqual(series.val.numRef.f,"Data!$B$2:$B$4")
                        self.assertEqual([(v.idx,v.v) for v in series.val.numRef.numCache.pt],[(i,v) for i,v in enumerate(values) if v is not None])
                        self.assertEqual([(v.idx,v.v) for v in series.cat.strRef.strCache.pt],list(enumerate(cats)))
                    finally:native.close()
                    self.assertEqual(review(a,p,"Data",pin(a))["matches"],expected)

    def test_cli_pin_and_changed_cache(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);a=root/"a.xlsx";b=root/"b.xlsx";write_minimal(a,(10,20,30));write_minimal(b,(10,200,30))
            def run(target,approval):
                return subprocess.run([sys.executable,"-S","-B","-m","examples.xlsx_chart_cache_receipt",str(a),str(target),"--sheet","Data","--require-approved-sha256",approval],cwd=ROOT,capture_output=True)
            self.assertEqual(run(a,pin(a)).returncode,0);self.assertEqual(run(b,pin(a)).returncode,1);self.assertEqual(run(a,"0"*64).returncode,2)

    def test_decimal_no_rounding_or_float_alias(self):
        self.assertEqual(numeric("1.0e1"),numeric("10.000"))
        self.assertEqual(numeric("-0.00"),"0")
        self.assertNotEqual(numeric("9007199254740992"),numeric("9007199254740993"))
        self.assertNotEqual(numeric("1.1234567890123456789012345678901"),numeric("1.1234567890123456789012345678902"))
        with self.assertRaises(ValueError):numeric("nan")
        with self.assertRaises(ValueError):numeric("1e9999")


    def test_bounded_cache_reuse_keeps_point_identity_and_late_validation(self):
        import xml.etree.ElementTree as ET
        from examples.xlsx_chart_cache_receipt import cache_values,tag
        for mode in ("repeated","distinct"):
            ref=ET.Element(tag(C,"numRef"))
            cache=ET.SubElement(ref,tag(C,"numCache"))
            ET.SubElement(cache,tag(C,"ptCount"),{"val":"4096"})
            expected=[]
            for i in reversed(range(4096)):
                n=i%10 if mode=="repeated" else i
                point=ET.SubElement(cache,tag(C,"pt"),{"idx":str(i)})
                ET.SubElement(point,tag(C,"v")).text=str(n)+".0000e-2"
                expected.append([i,numeric(str(n)+".0000e-2")])
            plan={"cells":["A1","A4096"]}
            self.assertEqual(cache_values(ref,plan),{"status":"complete","count":4096,
                             "kind":"numeric","points":expected[::-1]})
            cache[-1].find(tag(C,"v")).text="NaN"
            with self.assertRaises(ValueError):cache_values(ref,plan)
            cache[-1].find(tag(C,"v")).text="0"
            cache[-1].set("idx","1")
            with self.assertRaises(ValueError):cache_values(ref,plan)


    @unittest.skipUnless(openpyxl and xlsxwriter,"requires native chart writer and reader")
    def test_native_maximum_cache_with_one_late_difference(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);a=root/"a.xlsx";b=root/"b.xlsx"
            original=[i%10 for i in range(4096)]
            for path,values in ((a,original),(b,original[:-1]+[999])):
                with xlsxwriter.Workbook(path) as w:
                    ws=w.add_worksheet("Data")
                    ws.write_column("A1",list(range(4096)))
                    ws.write_column("B1",original)
                    c=w.add_chart({"type":"column"})
                    c.add_series({"categories":"=Data!$A$1:$A$4096","values":"=Data!$B$1:$B$4096",
                                  "values_data":values,"categories_data":list(range(4096))})
                    ws.insert_chart("D2",c)
                native=openpyxl.load_workbook(path)
                try:
                    points=native["Data"]._charts[0].series[0].val.numRef.numCache.pt
                    self.assertEqual([(v.idx,v.v) for v in points],list(enumerate(values)))
                finally:native.close()
            self.assertEqual(worksheet(a),worksheet(b))
            self.assertTrue(review(a,a,"Data",pin(a))["matches"])
            self.assertFalse(review(a,b,"Data",pin(a))["matches"])

if __name__=="__main__":unittest.main()
