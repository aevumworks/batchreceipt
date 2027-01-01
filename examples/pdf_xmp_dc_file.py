"""Review the raw XMP declaration roster of a selected local PDF."""
import argparse,hashlib,io,json
from pathlib import Path
from examples.pdf_xmp_dc_receipt import inspect_packet

def bounded(path,limit):
    with Path(path).open("rb") as f:data=f.read(limit+1)
    if len(data)>limit:raise ValueError("input outside file budget")
    return data
def compare(pdf,approved,pdf_pin,approved_pin):
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError
    raw=bounded(pdf,32*1024*1024);expected=bounded(approved,1024*1024)
    if hashlib.sha256(raw).hexdigest()!=pdf_pin or hashlib.sha256(expected).hexdigest()!=approved_pin:
        raise ValueError("approved input digest differs")
    want=json.loads(expected.decode("utf-8"))
    if not isinstance(want,dict) or set(want)!={"declarations","multiple_representation_keys"} or any(not isinstance(want[k],list) for k in want):
        raise ValueError("approved roster object required")
    try:
        reader=PdfReader(io.BytesIO(raw))
        if reader.is_encrypted:raise ValueError("encrypted PDF outside scope")
        root=reader.trailer["/Root"]
    except PyPdfError as e:raise ValueError("PDF evidence unavailable") from e
    if "/Metadata" not in root:
        return {"matches":False,"status":"metadata_absent","approved_count":len(want["declarations"]),"observed_count":0,"multiple_representation_count":0}
    try:observed=inspect_packet(root["/Metadata"].get_data())
    except PyPdfError as e:raise ValueError("PDF metadata unavailable") from e
    match=observed==want
    return {"matches":match,"status":"match" if match else "declarations_differ",
            "approved_count":len(want["declarations"]),"observed_count":len(observed["declarations"]),
            "multiple_representation_count":len(observed["multiple_representation_keys"])}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path);p.add_argument("approved",type=Path)
    p.add_argument("--require-pdf-sha256",required=True);p.add_argument("--require-approved-sha256",required=True)
    a=p.parse_args()
    try:
        r=compare(a.pdf,a.approved,a.require_pdf_sha256,a.require_approved_sha256)
    except (OSError,ValueError,TypeError,KeyError,ImportError,RecursionError):
        print(json.dumps({"status":"evidence_unavailable"}));return 2
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])
if __name__=="__main__":raise SystemExit(main())
