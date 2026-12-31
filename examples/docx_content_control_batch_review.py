"""Check a pinned roster of approved and delivered Word inline text content controls."""
import argparse
import json
from pathlib import Path
from examples.docx_batch_review_core import UNAVAILABLE, ordinary, settled_read, MAX_PLAN, MAX_TOTAL
from examples import docx_batch_review_core as core
from examples.docx_content_control_receipt import compare

SCHEMA="batchreceipt.docx-content-control-batch.v1"
SCOPE="selected_docx_content_control_batch"

def validate(plan):
    return core.validate(plan,SCHEMA)

def observe(approved,stage,plan_file,pin):
    return core.observe(approved,stage,plan_file,pin,schema=SCHEMA,scope=SCOPE,compare=compare)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("approved","stage","plan"):p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:r,code=observe(a.approved,a.stage,a.plan,a.require_plan_sha256)
    except UNAVAILABLE:p.exit(2,"DOCX batch review unavailable or invalid pinned plan\n")
    print(json.dumps(r,sort_keys=True));return code
if __name__=="__main__":raise SystemExit(main())
