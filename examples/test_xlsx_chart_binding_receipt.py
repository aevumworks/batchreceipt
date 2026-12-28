import tempfile
import hashlib
import contextlib
import io
import unittest
from pathlib import Path
from zipfile import ZipFile
from examples.xlsx_chart_binding_receipt import compare,read,main

try:
    import xlsxwriter
    import openpyxl
except ImportError:
    xlsxwriter=openpyxl=None

@unittest.skipUnless(xlsxwriter and openpyxl,"requires native chart writer and reader")
class ChartBindingTests(unittest.TestCase):
    def test_native_identical_worksheet_different_chart_binding(self):
        with tempfile.TemporaryDirectory() as d:
            def create(name,cat="A",val="B",kind="column",reverse=False,drop=False):
                p=Path(d)/(name+".xlsx")
                w=xlsxwriter.Workbook(p)
                s=w.add_worksheet("Data")
                for r,values in enumerate([["North",5,12,"East",32],["South",10,18,"West",14],["Central",12,25,"Other",6]]):
                    for c,v in enumerate(values):s.write(r,c,v)
                if not drop:
                    chart=w.add_chart({"type":kind})
                    cols=[val,"C"] if not reverse else ["C",val]
                    for col in cols:chart.add_series({"categories":f"=Data!${cat}$1:${cat}$3","values":f"=Data!${col}$1:${col}$3"})
                    s.insert_chart("F1",chart)
                w.close()
                return p
            approved=create("approved")
            alternatives=[create("same"),create("value",val="E"),create("category",cat="D"),create("order",reverse=True),create("kind",kind="line"),create("missing",drop=True)]
            # Native writer keeps all cell data, and native reader sees the chart independently.
            def values(p):
                with ZipFile(p) as z:
                    return z.read("xl/worksheets/sheet1.xml").split(b"<drawing")[0].split(b"<sheetData>")[1].split(b"</sheetData>")[0]
            observed=[]
            for p in alternatives:
                self.assertEqual(values(approved),values(p))
                row=compare(approved,p,"Data")
                observed.append(row["matches"])
                w=openpyxl.load_workbook(p)
                charts=w["Data"]._charts
                if p!=alternatives[-1]:
                    self.assertEqual(len(charts),1)
                    def native_ref(f):
                        return [c.replace("$","") for c in f.split("!")[1].split(":")]
                    self.assertEqual([ref["value"]["cells"] for ref in row["delivery"]["series"]],
                                     [native_ref(s.val.numRef.f) for s in charts[0].series])
                    self.assertEqual([ref["category"]["cells"] for ref in row["delivery"]["series"]],
                                     [native_ref((s.cat.strRef or s.cat.numRef).f) for s in charts[0].series])
                else:self.assertEqual(charts,[])
                w.close()
            self.assertEqual(observed,[True,False,False,False,False,False])

    def test_cli_and_ambiguous_native_charts(self):
        with tempfile.TemporaryDirectory() as d:
            def create(name,count):
                p=Path(d)/(name+".xlsx")
                w=xlsxwriter.Workbook(p)
                s=w.add_worksheet("Data")
                s.write_column("A1",[1,2]);s.write_column("B1",[3,4])
                for i in range(count):
                    c=w.add_chart({"type":"line"})
                    c.add_series({"categories":"=Data!$A$1:$A$2","values":"=Data!$B$1:$B$2"})
                    s.insert_chart(f"D{1+i*15}",c)
                w.close()
                return p
            approved=create("approved",1); missing=create("missing",0); ambiguous=create("ambiguous",2)
            with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main([str(approved),str(approved),"--sheet","Data"]),0)
                self.assertEqual(main([str(approved),str(missing),"--sheet","Data"]),1)
                with self.assertRaises(SystemExit) as cm:main([str(approved),str(ambiguous),"--sheet","Data"])
                self.assertEqual(cm.exception.code,2)
            with self.assertRaises(ValueError):read(ambiguous,"Data")

    def test_chart_and_print_scope_fixed_snapshot(self):
        from examples.xlsx_declaration_receipt import compare as composed
        with tempfile.TemporaryDirectory() as d:
            def create(name,value_col,print_end,chart_count=1):
                p=Path(d)/(name+".xlsx")
                with xlsxwriter.Workbook(p) as w:
                    s=w.add_worksheet("Report")
                    s.write_column("A1",[1,2]);s.write_column("B1",[3,4]);s.write_column("C1",[5,6])
                    s.print_area("A1:"+print_end)
                    for i in range(chart_count):
                        c=w.add_chart({"type":"line"})
                        c.add_series({"categories":"=Report!$A$1:$A$2","values":f"=Report!${value_col}$1:${value_col}$2"})
                        s.insert_chart(f"E{1+i*15}",c)
                return p
            approved=create("approved","B","C2")
            pin=hashlib.sha256(approved.read_bytes()).hexdigest()
            cases=[("same","B","C2",1,"match","match",0),
                   ("chart","C","C2",1,"different","match",1),
                   ("print","B","C1",1,"match","different",1),
                   ("both","C","C1",1,"different","different",1),
                   ("ambiguous","C","C1",2,"unavailable","different",2),
                   ("missing","B","C1",0,"different","different",1)]
            def data(p):
                with ZipFile(p) as z:return z.read("xl/worksheets/sheet1.xml").split(b"<sheetData>")[1].split(b"</sheetData>")[0]
            for n,v,p,c,chart,print_,code in cases:
                delivered=create(n,v,p,c)
                self.assertEqual(data(approved),data(delivered))
                delivery_hash=hashlib.sha256(delivered.read_bytes()).hexdigest()
                r,actual=composed(approved,delivered,"Report",["chart-binding","print-scope"],approved_sha256=pin)
                self.assertEqual(actual,code,(n,r))
                self.assertEqual(r["checks"]["chart-binding"]["status"],chart)
                self.assertEqual(r["checks"]["print-scope"]["status"],print_)
                self.assertEqual((r["approved_sha256"],r["delivered_sha256"]),(pin,delivery_hash))
                self.assertEqual(hashlib.sha256(delivered.read_bytes()).hexdigest(),delivery_hash)
            self.assertEqual(hashlib.sha256(approved.read_bytes()).hexdigest(),pin)
            with self.assertRaises(ValueError):composed(approved,approved,"Report",["chart-binding"])
            with self.assertRaises(ValueError):composed(approved,approved,"Report",["chart-binding"],approved_sha256="0"*64)
