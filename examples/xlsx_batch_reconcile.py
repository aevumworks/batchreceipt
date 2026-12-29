"""Compare two workbook-batch receipts against the same pinned intent."""
import argparse
import hashlib
import json
from pathlib import Path

from batchreceipt import unique_object,bad_constant,valid_sha256
from examples.xlsx_batch_review import read_plan,validate,ordinary,PLAN_ERRORS

MAX_REPORT=1024*1024


def sha(raw):return hashlib.sha256(raw).hexdigest()


def parse(raw,plan,pin):
    if len(raw)>MAX_REPORT:raise ValueError("report budget")
    report=json.loads(raw.decode("utf8"),object_pairs_hook=unique_object,parse_constant=bad_constant)
    if (not isinstance(report,dict) or set(report)!={"scope","plan_sha256","template_sha256","producer_executed","matches","jobs"}
            or report["scope"]!="selected_workbook_batch_acceptance" or report["plan_sha256"]!=pin
            or report["template_sha256"]!=plan["template_sha256"] or report["producer_executed"] is not False
            or not isinstance(report["jobs"],list) or len(report["jobs"])!=len(plan["jobs"])):
        raise ValueError("report does not bind approved plan")
    expected={j["id"]:j["file"] for j in plan["jobs"]}
    keys={"cells",*plan["checks"]};rows={}
    for j in report["jobs"]:
        if (not isinstance(j,dict) or set(j) not in ({"id","file","inventory","checks","status"},
                                                     {"id","file","inventory","checks","status","sha256"})
                or not isinstance(j["id"],str) or j["id"] in rows or j["id"] not in expected
                or j["file"]!=expected[j["id"]] or not isinstance(j["checks"],dict)
                or set(j["checks"])!=keys):
            raise ValueError("invalid or duplicate job identity")
        inventory=j["inventory"];states=list(j["checks"].values())
        digest=j.get("sha256")
        if inventory=="present":
            if any(s not in ("match","different","unavailable") for s in states):
                raise ValueError("invalid present check state")
            if "sha256" in j and not valid_sha256(digest):raise ValueError("invalid digest")
            if any(s!="unavailable" for s in states) and not valid_sha256(digest):
                raise ValueError("evaluated workbook lacks snapshot digest")
        elif inventory in ("missing","empty","unavailable"):
            if any(s!="not_run" for s in states) or "sha256" in j:
                raise ValueError("unobserved candidate cannot claim a snapshot")
        else:raise ValueError("invalid inventory")
        status=("unavailable" if inventory=="unavailable" or "unavailable" in states else
                "different" if inventory in ("missing","empty") or "different" in states else "match")
        if j["status"]!=status:raise ValueError("inconsistent job status")
        rows[j["id"]]=j
    overall=None if any(j["status"]=="unavailable" for j in rows.values()) else all(j["status"]=="match" for j in rows.values())
    if report["matches"] is not overall:raise ValueError("inconsistent aggregate")
    return rows


def reconcile(plan,pin,before_raw,after_raw,prior_pin):
    if not valid_sha256(prior_pin) or sha(before_raw)!=prior_pin:raise ValueError("prior receipt pin mismatch")
    prior=parse(before_raw,plan,pin);current=parse(after_raw,plan,pin)
    records=[]
    for spec in plan["jobs"]:
        a,b=prior[spec["id"]],current[spec["id"]]
        if b["status"]=="unavailable":change="unavailable"
        elif a["status"]=="match":
            if b["status"]!="match":change="regressed"
            elif a["sha256"]==b["sha256"]:change="unchanged_accepted"
            else:change="changed_still_matching"
        elif b["status"]=="match":change="recovered" if a["status"]=="different" else "now_matching_prior_unavailable"
        else:change="unresolved"
        records.append({"id":spec["id"],"file":spec["file"],"prior_status":a["status"],"current_status":b["status"],
                        "classification":change,"same_snapshot":a.get("sha256")==b.get("sha256") if "sha256" in a and "sha256" in b else None,
                        "prior_sha256":a.get("sha256"),"current_sha256":b.get("sha256")})
    counts={k:sum(r["classification"]==k for r in records) for k in sorted({r["classification"] for r in records})}
    code=2 if counts.get("unavailable") else 1 if any(r["classification"] in ("regressed","unresolved","changed_still_matching","now_matching_prior_unavailable") for r in records) else 0
    return {"scope":"reconcile two declared workbook receipts; not fresh workbook validation or proof of authenticity",
            "plan_sha256":pin,"prior_receipt_sha256":prior_pin,"current_receipt_sha256":sha(after_raw),
            "producer_executed":False,"retry_authorized":False,"matches_policy":code==0,"counts":counts,"jobs":records},code


def bounded(path):
    ordinary(path)
    with path.open("rb") as stream:return stream.read(MAX_REPORT+1)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan",type=Path,required=True);p.add_argument("--require-plan-sha256",required=True)
    p.add_argument("--prior",type=Path,required=True);p.add_argument("--require-prior-sha256",required=True)
    p.add_argument("--current",type=Path,required=True);a=p.parse_args(argv)
    try:
        plan=validate(read_plan(a.plan,a.require_plan_sha256))
        result,code=reconcile(plan,a.require_plan_sha256,bounded(a.prior),bounded(a.current),a.require_prior_sha256)
    except PLAN_ERRORS:
        p.exit(2,"receipt reconciliation unavailable or unpinned evidence\n")
    print(json.dumps(result,sort_keys=True));return code


if __name__=="__main__":raise SystemExit(main())
