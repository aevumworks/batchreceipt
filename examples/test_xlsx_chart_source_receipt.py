import tempfile
import unittest
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

from examples.test_xlsx_chart_cache_receipt import write,write_minimal,pin,xlsxwriter,openpyxl
from examples.xlsx_chart_cache_receipt import review as compare
from examples.xlsx_chart_source_receipt import review
from examples.xlsx_merge_receipt import S,R

ROOT=Path(__file__).resolve().parents[1]


def with_literals(path,values,formula=False):
    write_minimal(path,values)
    with ZipFile(path) as z:members={n:z.read(n) for n in z.namelist()}
    rows="".join(f'<row r="{i}"><c r="A{i}" t="inlineStr"><is><t>{c}</t></is></c><c r="B{i}">{"<f>1+1</f>" if formula else ""}<v>{i*10}</v></c></row>' for i,c in enumerate("ABC",1))
    members["xl/worksheets/sheet1.xml"]=f'<worksheet xmlns="{S}" xmlns:r="{R}"><sheetData>{rows}</sheetData><drawing r:id="r1"/></worksheet>'.encode()
    with ZipFile(path,"w") as z:
        for name,raw in members.items():z.writestr(name,raw)


class ChartLiteralSourceTests(unittest.TestCase):
    def test_dependency_free_inline_literals_wrong_cache_and_formula_refusal(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"fixture.xlsx"
            with_literals(p,[10,20,30]);self.assertTrue(review(p,"Data",pin(p))["matches"])
            with_literals(p,[10,200,30]);self.assertTrue(compare(p,p,"Data",pin(p))["matches"])
            r=review(p,"Data",pin(p));self.assertFalse(r["matches"]);self.assertEqual(r["rows"][1]["mismatched_cells"],["B2"])
            with_literals(p,[10,20,30],formula=True)
            with self.assertRaisesRegex(ValueError,"formula source"):review(p,"Data",pin(p))
            proc=subprocess.run([sys.executable,"-S","-B","-m","examples.xlsx_chart_source_receipt",str(p),"--sheet","Data","--require-workbook-sha256",pin(p)],cwd=ROOT,capture_output=True)
            self.assertEqual(proc.returncode,2)

    @unittest.skipUnless(xlsxwriter and openpyxl,"requires native chart writer and reader")
    def test_native_shared_strings_cache_staleness_and_sparse(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"fixture.xlsx"
            for values,cats,expected in [([10,20,30],["Jan","Feb","Mar"],[]),([10,200,30],["Jan","Feb","Mar"],["B3"]),([10,20,30],["Jan","Other","Mar"],["A3"]),([10,None,30],["Jan","Feb","Mar"],["B3"])]:
                write(p,values,cats)
                actual=review(p,"Data",pin(p));bad=[c for row in actual["rows"] for c in row["mismatched_cells"]]
                self.assertEqual(bad,expected);self.assertEqual(actual["matches"],not expected)

if __name__=="__main__":unittest.main()
