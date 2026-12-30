"""Read-only, pinned workbook batch review with independent per-job cell intent."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile,BadZipFile

from batchreceipt import output_parts,portable_name_key,valid_sha256,unique_object,bad_constant,ContractError
from examples.xlsx_declaration_receipt import snapshot
from examples.xlsx_number_format_receipt import coords
from examples.xlsx_formula_cache_receipt import review as cell_review,validate_expected
from examples.xlsx_protection_receipt import compare_snapshots as edit_review
from examples.xlsx_print_scope_receipt import compare as print_review
from examples.xlsx_conditional_rule_receipt import compare as rule_review
from examples.xlsx_calculation_policy_receipt import compare as calc_review
from examples.xlsx_validation_receipt import compare as validation_review
from examples.xlsx_named_reference_receipt import NAME as NAMED_REFERENCE,read as name_read

CHECKS={"edit-policy","print-scope","conditional-rule","calculation-policy","effective-name-binding","validation"}
UNAVAILABLE=(OSError,ValueError,TypeError,KeyError,RuntimeError,ImportError,BadZipFile,ET.ParseError,SyntaxError)
PLAN_ERRORS=UNAVAILABLE+(ContractError,RecursionError)
MAX_PLAN=1024*1024
MAX_TOTAL_BYTES=128*1024*1024


def ordinary(path,directory=False):
    st=path.lstat()
    if (not (stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode))
        or getattr(st,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0)):
        raise ValueError("ordinary local file/directory required")
    return st


def read_plan(path,pin):
    ordinary(path)
    with path.open("rb") as stream:raw=stream.read(MAX_PLAN+1)
    if len(raw)>MAX_PLAN or not valid_sha256(pin) or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("pinned plan unavailable")
    return json.loads(raw.decode("utf8"),object_pairs_hook=unique_object,parse_constant=bad_constant)


def validate(plan):
    base={"schema","template_sha256","sheet","policy_cells","checks","jobs"}
    if not isinstance(plan,dict) or set(plan) not in (base,base|{"names"}) or plan["schema"]!="batchreceipt.xlsx-batch-review.v1":
        raise ValueError("invalid workbook review plan")
    sheet=plan["sheet"]
    if not isinstance(sheet,str) or not 1<=len(sheet)<=31 or not valid_sha256(plan["template_sha256"]):
        raise ValueError("invalid template/sheet")
    checks=plan["checks"]
    if not isinstance(checks,list) or not checks or len(checks)!=len(set(checks)) or set(checks)-CHECKS:
        raise ValueError("invalid declaration checks")
    if "effective-name-binding" in checks:
        names=plan.get("names")
        if (not isinstance(names,list) or not 1<=len(names)<=8
                or any(not isinstance(n,str) or not NAMED_REFERENCE.fullmatch(n) or n.lower().startswith("_xlnm.") for n in names)
                or len({n.casefold() for n in names})!=len(names)):
            raise ValueError("bounded explicit ordinary names required")
    elif "names" in plan:raise ValueError("unexpected selected names")
    policy=plan["policy_cells"]
    if "edit-policy" in checks:
        if not isinstance(policy,list):raise ValueError("explicit policy cells required")
        coords(policy)
    elif policy!=[]:raise ValueError("unexpected policy cells")
    jobs=plan["jobs"]
    if not isinstance(jobs,list) or not 1<=len(jobs)<=128:
        raise ValueError("bounded job roster required")
    ids=set();paths=set()
    for j in jobs:
        if not isinstance(j,dict) or set(j)!={"id","file","cells"}:
            raise ValueError("invalid job fields")
        ident=j["id"];name=j["file"]
        if not isinstance(ident,str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",ident) or ident in ids:
            raise ValueError("invalid or duplicate job ID")
        if not isinstance(name,str) or len(name)>200 or len(output_parts(name))!=1 or not name.lower().endswith(".xlsx"):
            raise ValueError("expected one portable workbook filename")
        key=portable_name_key(name)
        if key in paths:raise ValueError("duplicate or aliased workbook filename")
        ids.add(ident);paths.add(key)
        cells=j["cells"]
        if not isinstance(cells,list) or not 1<=len(cells)<=128:
            raise ValueError("explicit job cell contract required")
        for row in cells:
            if not isinstance(row,dict) or row.get("sheet")!=sheet:
                raise ValueError("cell outside selected sheet")
            kind=row.get("kind","formula")
            required={"sheet","cell","value"}|({"formula"} if kind=="formula" else set())|({"kind"} if "kind" in row else set())
            if set(row)!=required:raise ValueError("invalid cell fields")
        validate_expected(cells)
    return plan


def bounded_archive(path):
    with ZipFile(path) as z:
        infos=z.infolist()
        if len(infos)>1000 or len({i.filename for i in infos})!=len(infos) or sum(i.file_size for i in infos)>64*1024*1024:
            raise ValueError("unsupported workbook archive")


def observe(template,stage,plan_file,pin):
    plan=validate(read_plan(plan_file,pin))
    # Bind the independently approved template before reading candidates.
    ordinary(template)
    ordinary(stage,True)
    with tempfile.TemporaryDirectory(prefix="xlsx-batch-review-") as tmp:
        root=Path(tmp);reference=root/"reference.xlsx"
        if snapshot(template,reference)!=plan["template_sha256"]:
            raise ValueError("approved template SHA-256 mismatch")
        bounded_archive(reference)
        def effective(path,name):
            r=name_read(path,plan["sheet"],name)
            return r["effective_scope"],r["effective_target"]
        name_reference={n:effective(reference,n) for n in plan.get("names",[])}
        outputs=[];remaining=MAX_TOTAL_BYTES
        for j in plan["jobs"]:
            row={"id":j["id"],"file":j["file"],"inventory":"present","checks":{}}
            path=stage/j["file"]
            try:info=ordinary(path)
            except FileNotFoundError:row["inventory"]="missing"
            except (OSError,ValueError):row["inventory"]="unavailable"
            else:
                if info.st_size==0:row["inventory"]="empty"
                elif info.st_size>remaining:row["inventory"]="unavailable"
            keys=["cells",*plan["checks"]]
            if row["inventory"]=="present":
                delivered=root/"delivered.xlsx"
                try:
                    digest=snapshot(path,delivered)
                    remaining-=delivered.stat().st_size
                    if remaining<0:raise ValueError("batch byte budget exceeded")
                    row["sha256"]=digest
                    bounded_archive(delivered)
                except UNAVAILABLE:
                    row["checks"]={k:"unavailable" for k in keys}
                else:
                    for key in keys:
                        try:
                            if key=="cells":ok=cell_review(delivered,j["cells"])["matched"]
                            elif key=="edit-policy":ok=edit_review(reference,delivered,plan["sheet"],plan["policy_cells"])["matches"]
                            elif key=="conditional-rule":ok=rule_review(reference,delivered,plan["sheet"])["matches"]
                            elif key=="calculation-policy":ok=calc_review(reference,delivered)["matches"]
                            elif key=="validation":ok=validation_review(reference,delivered,plan["sheet"])["matches"]
                            elif key=="effective-name-binding":
                                observed={n:effective(delivered,n) for n in name_reference}
                                ok=observed==name_reference
                            else:ok=print_review(reference,delivered,plan["sheet"])["matches"]
                        except UNAVAILABLE:row["checks"][key]="unavailable"
                        else:row["checks"][key]="match" if ok else "different"
            else:row["checks"]={k:"not_run" for k in keys}
            states=set(row["checks"].values())|{row["inventory"]}
            row["status"]="unavailable" if "unavailable" in states else "different" if states&{"different","missing","empty"} else "match"
            outputs.append(row)
        statuses={r["status"] for r in outputs}
        code=2 if "unavailable" in statuses else int("different" in statuses)
        return {"scope":"selected_workbook_batch_acceptance","plan_sha256":pin,
                "template_sha256":plan["template_sha256"],"producer_executed":False,
                "matches":None if code==2 else code==0,"jobs":outputs},code


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--template",type=Path,required=True);p.add_argument("--stage",type=Path,required=True)
    p.add_argument("--plan",type=Path,required=True);p.add_argument("--require-plan-sha256",required=True)
    a=p.parse_args(argv)
    try:r,code=observe(a.template,a.stage,a.plan,a.require_plan_sha256)
    except PLAN_ERRORS:
        p.exit(2,"workbook batch review unavailable or invalid pinned plan\n")
    print(json.dumps(r,sort_keys=True));return code


if __name__=="__main__":raise SystemExit(main())
