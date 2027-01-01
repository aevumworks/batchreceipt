"""Compare explicit compatibility declarations against a pinned approved DOCX roster."""
import argparse
import hashlib
import json
from pathlib import Path
from examples.docx_batch_review_core import observe, UNAVAILABLE
from examples.docx_compat_mode_receipt import review

SCHEMA = "batchreceipt.docx-compat-mode-batch.v1"


def compare(source, delivery, pin):
    if hashlib.sha256(source).hexdigest() != pin:
        raise ValueError("approved file SHA differs")
    # Determine the single approved declaration, not a mode chosen by the producer.
    approved = review(source, "14")
    if not approved["matched"]:
        approved = review(source, "15")
    if not approved["matched"]:
        raise ValueError("approved source needs a single explicit supported mode")
    return review(delivery, approved["required"])


def audit(approved, stage, plan, pin):
    return observe(approved, stage, plan, pin, schema=SCHEMA,
                   scope="selected_docx_compat_mode_batch", compare=compare)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("approved", "stage", "plan"):
        p.add_argument("--" + key, type=Path, required=True)
    p.add_argument("--require-plan-sha256", required=True)
    a = p.parse_args()
    try:
        result, code = audit(a.approved, a.stage, a.plan, a.require_plan_sha256)
    except UNAVAILABLE:
        p.exit(2, "DOCX mode batch unavailable or invalid pinned plan\n")
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
