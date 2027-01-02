"""Check a pinned roster of Word deliveries across four selected semantic gates."""
import argparse
import json
from pathlib import Path
from examples.docx_batch_review_core import UNAVAILABLE
from examples import docx_batch_review_core as core
from examples.docx_selected_delivery import compare

SCHEMA="batchreceipt.docx-selected-delivery-batch.v1"
SCOPE="selected_docx_semantic_delivery_batch"


def observe(approved,stage,plan_file,pin,*,compare_fn=compare):
    def admission_checked(source,candidate,source_pin):
        result=compare_fn(source,candidate,source_pin)
        # Core invokes an identical-source self-comparison during admission.
        # Fail there before candidate reads, without changing the fixed core
        # embedded in previously published Office experience packages.
        if source==candidate and (result.get("unavailable") or not result["matched"]):
            raise ValueError("approved source semantics unavailable")
        return result
    report,code=core.observe(approved,stage,plan_file,pin,schema=SCHEMA,scope=SCOPE,compare=admission_checked)
    # The inherited core treats returned false as "different". Preserve
    # gate evidence but promote unavailable to the more specific state.
    for row in report["jobs"]:
        if row.get("receipt",{}).get("unavailable"):
            row["status"]="unavailable"
    if any(row["status"]=="unavailable" for row in report["jobs"]):
        report["matches"]=None;code=2
    return report,code


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("approved","stage","plan"):p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:r,code=observe(a.approved,a.stage,a.plan,a.require_plan_sha256)
    except UNAVAILABLE:p.exit(2,"DOCX batch review unavailable or invalid pinned plan\n")
    print(json.dumps(r,sort_keys=True));return code

if __name__=="__main__":raise SystemExit(main())
