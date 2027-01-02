"""Check a pinned roster of Word deliveries across four selected semantic gates."""
import argparse
import json
from pathlib import Path
from examples.docx_batch_review_core import UNAVAILABLE
from examples import docx_batch_review_core as core
from examples.docx_selected_delivery import compare

SCHEMA="batchreceipt.docx-selected-delivery-batch.v1"
SCOPE="selected_docx_semantic_delivery_batch"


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
