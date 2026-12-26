"""Read-only literal text acceptance using one explicitly selected PDF reader."""
import argparse
from contextlib import closing
import hashlib
import importlib.metadata as metadata
import io
import json
from pathlib import Path
import re
import subprocess
import sys

from batchreceipt import unique_object

MAX_PDF=64*1024*1024
MAX_CONTRACT=256*1024
MAX_TEXT=2*1024*1024
BACKENDS=("pdfium","pymupdf","pypdf","poppler")


def bounded_bytes(path,limit):
    with path.open("rb") as stream:
        raw=stream.read(limit+1)
    if not raw or len(raw)>limit:raise ValueError("input exceeds review budget")
    return raw


def validate(contract):
    if (not isinstance(contract,dict) or not {"version","backend","pages"}<=set(contract)
            or set(contract)-{"version","backend","pages","reader_version"}
            or type(contract["version"]) is not int or contract["version"]!=1
            or contract["backend"] not in BACKENDS or not isinstance(contract["pages"],list)
            or not 1<=len(contract["pages"])<=32):
        raise ValueError("invalid text contract")
    if "reader_version" in contract and (not isinstance(contract["reader_version"],str)
            or not contract["reader_version"] or len(contract["reader_version"])>128):
        raise ValueError("invalid reader version")
    seen=set()
    for row in contract["pages"]:
        if (not isinstance(row,dict) or set(row)!={"page","required","forbidden"}
                or type(row["page"]) is not int or not 1<=row["page"]<=2000 or row["page"] in seen):
            raise ValueError("invalid or repeated physical page")
        seen.add(row["page"])
        for name in ("required","forbidden"):
            phrases=row[name]
            if (not isinstance(phrases,list) or len(phrases)>32 or (name=="required" and not phrases)
                    or any(not isinstance(x,str) or not x.strip() or len(x)>256 or
                           any(0xD800<=ord(c)<=0xDFFF for c in x) for x in phrases)
                    or len(set(phrases))!=len(phrases)):
                raise ValueError("invalid literal phrase list")
        if set(row["required"]) & set(row["forbidden"]):
            raise ValueError("contradictory literal phrases")
    return contract


def poppler(cmd,raw=None):
    args=subprocess.run(cmd,input=raw,capture_output=True,timeout=20,check=True)
    if raw is None:
        data=args.stderr or args.stdout
        return data.decode("utf-8",errors="strict").splitlines()[0]
    if args.stderr.strip() or len(args.stdout)>MAX_TEXT*4:
        raise ValueError("Poppler text unavailable")
    return args.stdout.decode("utf-8",errors="strict")


def version_check(contract,version):
    if "reader_version" in contract and contract["reader_version"]!=version:
        raise ValueError("reader version differs from explicit contract")


def read_text(raw,contract):
    backend=contract["backend"];pages=[r["page"] for r in contract["pages"]]
    result={};used=0
    def collect(number,text):
        nonlocal used
        if not isinstance(text,str) or len(text)>MAX_TEXT or used+len(text)>MAX_TEXT:
            raise ValueError("reader text budget exceeded")
        used+=len(text);result[number]=text
    if backend=="pdfium":
        import pypdfium2 as pdfium
        version=f"pypdfium2 {pdfium.PYPDFIUM_INFO}; PDFium {pdfium.PDFIUM_INFO}"
        version_check(contract,version)
        with pdfium.PdfDocument(raw) as doc:
            if max(pages)>len(doc):raise ValueError("physical page outside document")
            for n in pages:
                with closing(doc[n-1]) as page,closing(page.get_textpage()) as textpage:
                    if textpage.count_chars()>MAX_TEXT:raise ValueError("text budget exceeded")
                    result[n]=textpage.get_text_range()
    elif backend=="pymupdf":
        import pymupdf
        version=f"PyMuPDF {pymupdf.VersionBind}"
        version_check(contract,version)
        with pymupdf.open(stream=raw,filetype="pdf") as doc:
            if doc.needs_pass or max(pages)>len(doc):raise ValueError("physical page unavailable")
            for n in pages:collect(n,doc[n-1].get_text())
    elif backend=="pypdf":
        import pypdf
        version=f"pypdf {metadata.version('pypdf')}"
        version_check(contract,version)
        doc=pypdf.PdfReader(io.BytesIO(raw))
        if doc.is_encrypted or max(pages)>len(doc.pages):raise ValueError("physical page unavailable")
        for n in pages:collect(n,doc.pages[n-1].extract_text())
    else:
        version=poppler(["pdftotext","-v"])
        version_check(contract,version)
        info=poppler(["pdfinfo","-enc","UTF-8","-"],raw)
        count=re.search(r"(?m)^Pages:\s+(\d+)\s*$",info)
        if not count or max(pages)>int(count[1]):raise ValueError("physical page unavailable")
        for n in pages:
            collect(n,poppler(["pdftotext","-f",str(n),"-l",str(n),"-enc","UTF-8","-","-"],raw))
    return version,result


def check(contract,text):
    rows=[]
    for wanted in contract["pages"]:
        page=text[wanted["page"]]
        missing=[i for i,v in enumerate(wanted["required"],1) if v not in page]
        forbidden=[i for i,v in enumerate(wanted["forbidden"],1) if v in page]
        rows.append({"page":wanted["page"],"missing_required_indices":missing,
                     "present_forbidden_indices":forbidden,"matched":not(missing or forbidden)})
    return {"matched":all(r["matched"] for r in rows),"pages":rows}


def assess(pdf,plan):
    raw=bounded_bytes(pdf,MAX_PDF)
    plan_raw=bounded_bytes(plan,MAX_CONTRACT)
    contract=validate(json.loads(plan_raw.decode("utf-8"),object_pairs_hook=unique_object))
    version,text=read_text(raw,contract)
    return {"backend":contract["backend"],"reader_version":version,
            "pdf_sha256":hashlib.sha256(raw).hexdigest(),
            "contract_sha256":hashlib.sha256(plan_raw).hexdigest(),**check(contract,text)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path);p.add_argument("contract",type=Path)
    args=p.parse_args()
    try:result=assess(args.pdf,args.contract)
    except Exception as exc:  # Reader-specific parse/availability errors are never a pass.
        print(f"Text review unavailable: {type(exc).__name__}",file=sys.stderr)
        return 2
    print(json.dumps(result,indent=2))
    return int(not result["matched"])


if __name__=="__main__":raise SystemExit(main())
