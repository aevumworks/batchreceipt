"""Run a real, fictional workbook delivery trial without touching user files."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

CHECKS = ("legacy-note","validation","print-scope")


def require(condition,message):
    if not condition:raise RuntimeError(message)

def trial(with_chart=False):
    import openpyxl as ox
    import pandas as pd
    from openpyxl.comments import Comment
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.chart import BarChart, Reference
    checks=CHECKS+("chart-binding",) if with_chart else CHECKS
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        approved=root/"reviewed.xlsx"
        w=ox.Workbook();s=w.active;s.title="Report"
        for row in [("ID","Amount"),("R01",10),("R02",20),("R03",30)]:
            s.append(row)
        if with_chart:
            for i,value in enumerate(("Region","North","South","West"),1):s.cell(i,3,value)
            chart=BarChart()
            chart.add_data(Reference(s,min_col=2,min_row=2,max_row=4))
            chart.set_categories(Reference(s,min_col=1,min_row=2,max_row=4))
            s.add_chart(chart,"E2")
        s["B2"].comment=Comment("reviewed","QA")
        s["B3"].comment=Comment("check source","QA")
        rule=DataValidation(type="whole",operator="between",formula1="1",formula2="100")
        s.add_data_validation(rule);rule.add("B2:B4")
        s.print_area="A1:B4"
        w.save(approved);w.close()
        original=approved.read_bytes()
        pin=hashlib.sha256(original).hexdigest()
        expected=pd.read_excel(approved,sheet_name="Report")
        cases=[]
        variants=[
            ("copy",("match","match","match")),
            ("note_loss",("different","match","match")),
            ("print_change",("match","match","different")),
            ("table_export",("different","different","different")),
        ]
        if with_chart:
            variants=[(label,wanted+(("different" if label=="table_export" else "match"),)) for label,wanted in variants]
            variants.insert(3,("chart_source_change",("match","match","match","different")))
        for label, wanted in variants:
            candidate=root/(label+".xlsx")
            if label=="table_export":
                expected.to_excel(candidate,sheet_name="Report",index=False,engine="openpyxl")
            else:
                w=ox.load_workbook(approved)
                if label=="note_loss":w["Report"]["B2"].comment=None
                if label=="print_change":w["Report"].print_area="A1:B3"
                if label=="chart_source_change":
                    sheet=w["Report"]
                    sheet._charts[0].set_categories(Reference(sheet,min_col=3,min_row=2,max_row=4))
                w.save(candidate);w.close()
            pd.testing.assert_frame_equal(expected,pd.read_excel(candidate,sheet_name="Report"))
            raw=candidate.read_bytes()
            cmd=[sys.executable,"-B","-m","examples.xlsx_declaration_receipt",str(approved),str(candidate),
                 "--sheet","Report","--note-range","A1:B4","--require-approved-sha256",pin]
            for check in checks:cmd.extend(["--check",check])
            q=subprocess.run(cmd,capture_output=True,timeout=25)
            require(q.returncode==int(label!="copy"),f"unexpected receipt exit: {label}")
            receipt=json.loads(q.stdout)
            states=tuple(receipt["checks"][c]["status"] for c in checks)
            require(states==wanted and receipt["approved_sha256"]==pin,f"unexpected receipt checks: {label}")
            require(receipt["delivered_sha256"]==hashlib.sha256(raw).hexdigest(),"delivery snapshot mismatch")
            require(candidate.read_bytes()==raw,"delivered workbook changed")
            cases.append({"candidate":label,"all_selected_table_values_equal":True,
                          "checks":dict(zip(checks,states)),"exit":q.returncode})
        require(approved.read_bytes()==original,"approved workbook changed")
        wrong=cmd.copy();wrong[wrong.index(pin)]="0"*64
        q=subprocess.run(wrong,capture_output=True,timeout=25)
        require(q.returncode==2,"wrong approval digest was not rejected")
        return {"cases":cases,"wrong_approval_pin_exit":q.returncode,"originals_preserved":True}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--json",action="store_true")
    p.add_argument("--with-chart",action="store_true",help="include native chart source and data-only export tests")
    a=p.parse_args()
    result=trial(a.with_chart)
    if a.json:print(json.dumps(result,sort_keys=True))
    else:
        print("All candidates preserve the selected table values.")
        for row in result["cases"]:
            print(row["candidate"]+": "+", ".join(f"{k}={v}" for k,v in row["checks"].items())+f"; exit={row['exit']}")
        print("Wrong approval pin refused; original workbooks unchanged.")
