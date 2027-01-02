"""Compose four selected independent DOCX delivery receipts, without printing content."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import BadZipFile
from examples.pptx_slide_sequence_receipt import read
from examples.docx_hyperlink_receipt import compare as links
from examples.docx_bookmark_receipt import compare as bookmarks
from examples.docx_content_control_receipt import compare as controls
from examples.docx_revision_receipt import compare as revisions

GATES={"hyperlink":links,"bookmark":bookmarks,"control":controls,"revision":revisions}


def compare(approved,delivered,pin):
    statuses={}
    # Do not stop on a mismatch: an unavailable gate must also be surfaced.
    for name,gate in GATES.items():
        try: statuses[name]="match" if gate(approved,delivered,pin)["matched"] else "difference"
        except (OSError,ValueError,TypeError,KeyError,ET.ParseError,BadZipFile,RuntimeError,RecursionError):
            statuses[name]="unavailable"
    return {"matched":all(v=="match" for v in statuses.values()),
            "unavailable":any(v=="unavailable" for v in statuses.values()),"gates":statuses}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path);p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=compare(read(a.approved),read(a.delivered),a.require_approved_sha256)
    except (OSError,ValueError):p.exit(2,"Selected DOCX evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));raise SystemExit(2 if r["unavailable"] else int(not r["matched"]))
