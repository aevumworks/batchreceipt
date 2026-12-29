"""One-command two-delivery workbook QA with original pinned fixtures."""
import argparse
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from examples.try_xlsx_batch import ASSETS,PINS,sha,require,verify_pins,invoke


def metadata_only(source,target):
    path="docProps/core.xml";old=b"Fictional workbook QA";new=b"Fictional workbook QA - revised title"
    with ZipFile(source) as a,ZipFile(target,"w") as b:
        for item in a.infolist():
            raw=a.read(item)
            if item.filename==path:
                require(raw.count(old)==1,"unexpected source title")
                raw=raw.replace(old,new)
            b.writestr(item,raw)
    with ZipFile(source) as a,ZipFile(target) as b:
        require(a.namelist()==b.namelist(),"member roster changed")
        require([name for name in a.namelist() if a.read(name)!=b.read(name)]==[path],"extra member changes")
    require(sha(source)!=sha(target),"expected changed artifact")


def trial():
    import openpyxl
    verify_pins()
    with TemporaryDirectory(prefix="xlsx-resubmission-demo-") as tmp:
        root=Path(tmp);plan=root/"plan.json"
        compiled=invoke("examples.xlsx_batch_plan_from_csv",[
            ASSETS/"approved-cells.csv","--require-csv-sha256",PINS["approved-cells.csv"],
            "--template-sha256",PINS["approved.xlsx"],"--sheet","Report",
            "--check","edit-policy","--check","print-scope","--policy-cell","A2",
            "--policy-cell","B2","--output",plan],0,stdlib=True)
        pin=compiled["plan_sha256"]
        require(sha(plan)==pin,"compiled plan differs")
        def inventory(stage):
            return {f.name:sha(f) for f in stage.iterdir()}
        def observe(stage,expected):
            before=inventory(stage)
            report=invoke("examples.xlsx_batch_review",["--template",ASSETS/"approved.xlsx",
                "--stage",stage,"--plan",plan,"--require-plan-sha256",pin],expected)
            require(inventory(stage)==before,"receiver changed source")
            return report
        prior=root/"prior";prior.mkdir()
        shutil.copyfile(ASSETS/"approved.xlsx",prior/"report-a.xlsx")
        shutil.copyfile(ASSETS/"changed-b.xlsx",prior/"report-b.xlsx")
        prior_report=observe(prior,1)
        require([j["status"] for j in prior_report["jobs"]]==["match","different"],"unexpected initial delivery")
        prior_file=root/"prior.json";prior_file.write_text(json.dumps(prior_report,sort_keys=True),encoding="utf8")
        prior_pin=sha(prior_file);prior_snapshot=inventory(prior)
        outcomes=[]
        for label,a_kind,b_kind,current_exit,review_exit,wanted in (
            ("fixed_only","original","fixed",0,0,["unchanged_accepted","recovered"]),
            ("fixed_plus_metadata_change","metadata","fixed",0,1,["changed_still_matching","recovered"]),
            ("missing_b","original","missing",1,1,["unchanged_accepted","unresolved"]),
            ("unreadable_a","bad","fixed",2,2,["unavailable","recovered"])):
            stage=root/label;stage.mkdir()
            a=stage/"report-a.xlsx"
            if a_kind=="metadata":
                metadata_only(ASSETS/"approved.xlsx",a)
                book=openpyxl.load_workbook(a,read_only=True)
                try:require(book.properties.title=="Fictional workbook QA - revised title","native reader disagrees")
                finally:book.close()
            elif a_kind=="bad":a.write_bytes(b"fictional unreadable workbook")
            else:shutil.copyfile(ASSETS/"approved.xlsx",a)
            if b_kind=="fixed":shutil.copyfile(ASSETS/"good-b.xlsx",stage/"report-b.xlsx")
            current=observe(stage,current_exit);current_file=root/"current.json"
            current_file.write_text(json.dumps(current,sort_keys=True),encoding="utf8")
            before=inventory(stage);current_pin=sha(current_file)
            reviewed=invoke("examples.xlsx_batch_reconcile",["--plan",plan,"--require-plan-sha256",pin,
                       "--prior",prior_file,"--require-prior-sha256",prior_pin,"--current",current_file],
                       review_exit,stdlib=True)
            states=[r["classification"] for r in reviewed["jobs"]]
            require(states==wanted and reviewed["retry_authorized"] is False and
                    reviewed["producer_executed"] is False and reviewed["current_receipt_sha256"]==current_pin
                    and inventory(stage)==before,"unexpected reconciliation")
            outcomes.append({"case":label,"current_exit":current_exit,"reconciliation_exit":review_exit,
                             "a":states[0],"b":states[1]})
        require(inventory(prior)==prior_snapshot and sha(prior_file)==prior_pin and sha(plan)==pin,"initial evidence changed")
        verify_pins()
    return {"demo_ok":True,"producer_executed":False,"fixtures_unchanged":True,"cases":outcomes}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--json",action="store_true");a=p.parse_args()
    try:r=trial()
    except (ImportError,OSError,ValueError,TypeError,KeyError):
        p.exit(2,"demo unavailable: install openpyxl 3.1.5 and use complete trusted development source\n")
    if a.json:print(json.dumps(r,sort_keys=True,indent=2))
    else:
        for row in r["cases"]:
            print(f'{row["case"]}: current={row["current_exit"]}; reconciliation={row["reconciliation_exit"]}; a={row["a"]}; b={row["b"]}')
        print("demo_ok: true; no producer or retry; original fixtures unchanged.")
    return 0


if __name__=="__main__":raise SystemExit(main())
