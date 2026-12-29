import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

import openpyxl
import xlsxwriter

from examples.xlsx_chart_binding_receipt import compare
from examples.xlsx_chart_cache_receipt import review, numeric

ROOT=Path(__file__).resolve().parents[1]


def write(path,values=(10,20,30),cats=("Jan","Feb","Mar")):
    with xlsxwriter.Workbook(path) as w:
        ws=w.add_worksheet("Data");ws.write_row("A1",["Month","Amount"]);ws.write_column("A2",["Jan","Feb","Mar"]);ws.write_column("B2",[10,20,30]);c=w.add_chart({"type":"column"})
        c.add_series({"categories":"=Data!$A$2:$A$4","values":"=Data!$B$2:$B$4","values_data":list(values),"categories_data":list(cats)})
        ws.insert_chart("D2",c)


def worksheet(path):
    with ZipFile(path) as z:return z.read("xl/worksheets/sheet1.xml")


def pin(path):return hashlib.sha256(path.read_bytes()).hexdigest()


class ChartCacheTests(unittest.TestCase):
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
            root=Path(td);a=root/"a.xlsx";b=root/"b.xlsx";write(a);write(b,(10,200,30))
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

if __name__=="__main__":unittest.main()
