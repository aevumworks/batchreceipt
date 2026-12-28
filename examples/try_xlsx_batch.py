"""Try pinned workbook batch acceptance using included original XLSX fixtures."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/"examples/xlsx-batch-demo"
PINS={
    "approved-cells.csv":"9dc872bed7d62a5fc68a5ae41ddeee29d2526363e6965551a5bda7d08ed1f271",
    "approved.xlsx":"fbab09947f19ceed739f1969e6f8c09c1b281853730a28864c469932d4f598f2",
    "changed-b.xlsx":"ac7036f448690068ec4231ff858c719de071af06ac9fe5dece4d2c92161a70e0",
    "good-b.xlsx":"4622de847a5c330a58434551335b220737f10659ef3e2c54ef509a606027bdaa",
}

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def require(condition,message):
    if not condition:raise ValueError(message)

def verify_pins():
    require(all(sha(ASSETS/name)==pin for name,pin in PINS.items()),"included fixture digest differs")

def invoke(module,args,expected,stdlib=False):
    command=[sys.executable,"-E","-B"]
    if sys.flags.optimize:command.append("-O")
    if stdlib:command.append("-S")
    p=subprocess.run(command+["-m",module,*map(str,args)],cwd=ROOT,capture_output=True,timeout=30)
    require(p.returncode==expected,"unexpected demo CLI status")
    return json.loads(p.stdout)

def trial():
    import openpyxl  # receiver only; no writer is needed
    verify_pins()
    with TemporaryDirectory(prefix="xlsx-batch-demo-") as d:
        root=Path(d);plan=root/"plan.json"
        compiled=invoke("examples.xlsx_batch_plan_from_csv",[
            ASSETS/"approved-cells.csv","--require-csv-sha256",PINS["approved-cells.csv"],
            "--template-sha256",PINS["approved.xlsx"],"--sheet","Report",
            "--check","edit-policy","--check","print-scope","--policy-cell","A2",
            "--policy-cell","B2","--output",plan],0,stdlib=True)
        pin=compiled["plan_sha256"]
        require(sha(plan)==pin,"compiled plan digest differs")
        outcomes=[]
        for label,second,expected in (("complete","good-b.xlsx",0),("changed","changed-b.xlsx",1),("missing",None,1)):
            stage=root/label;stage.mkdir()
            shutil.copyfile(ASSETS/"approved.xlsx",stage/"report-a.xlsx")
            if second:shutil.copyfile(ASSETS/second,stage/"report-b.xlsx")
            before={p.name:sha(p) for p in stage.iterdir()}
            r=invoke("examples.xlsx_batch_review",["--template",ASSETS/"approved.xlsx","--stage",stage,
                     "--plan",plan,"--require-plan-sha256",pin],expected)
            rows={j["id"]:j for j in r["jobs"]}
            require(r["producer_executed"] is False and rows["a"]["status"]=="match","unexpected first report")
            b=rows["b"]
            wanted={"complete":{"cells":"match","edit-policy":"match","print-scope":"match"},
                    "changed":{"cells":"different","edit-policy":"different","print-scope":"match"},
                    "missing":{"cells":"not_run","edit-policy":"not_run","print-scope":"not_run"}}[label]
            require(b["checks"]==wanted and b["inventory"]==("missing" if label=="missing" else "present"),
                    "unexpected second report")
            require(before=={p.name:sha(p) for p in stage.iterdir()} and sha(plan)==pin,"review changed source")
            outcomes.append({"case":label,"exit":expected,"b_inventory":b["inventory"],"b_checks":b["checks"]})
        verify_pins()
        return {"demo_ok":True,"producer_executed":False,"fixtures_unchanged":True,"cases":outcomes}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--json",action="store_true");a=p.parse_args()
    try:result=trial()
    except (ImportError,OSError,ValueError,TypeError,KeyError):
        p.exit(2,"demo unavailable: install openpyxl 3.1.5 and use the complete trusted development source\n")
    if a.json:print(json.dumps(result,sort_keys=True,indent=2))
    else:
        for row in result["cases"]:
            print(f"{row['case']}: exit={row['exit']}; report-b inventory={row['b_inventory']}; "+
                  ", ".join(f"{k}={v}" for k,v in row["b_checks"].items()))
        print("demo_ok: true; producer not started; original fixtures unchanged.")
    return 0

if __name__=="__main__":raise SystemExit(main())
