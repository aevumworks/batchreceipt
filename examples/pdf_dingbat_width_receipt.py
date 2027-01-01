"""Compare selected independently approved standard-font advances with pypdf's metrics."""
import argparse,hashlib,json,io,math
from pathlib import Path
from batchreceipt import unique_object

def review(approved,observed):
    if type(approved) is not dict or not 1<=len(approved)<=256 or set(approved)!=set(observed):raise ValueError("exact approved code roster required")
    rows=[]
    for code,expected in sorted(approved.items(),key=lambda item:int(item[0])):
        if not isinstance(code,str) or not code.isascii() or not code.isdecimal() or str(int(code))!=code or not 0<=int(code)<=255 or type(expected) is not int or not 0<expected<=10000:raise ValueError("approved positive standard-font advance")
        actual=observed[code]
        if type(actual) not in (int,float) or not math.isfinite(actual):raise ValueError("numeric observed width required")
        rows.append({"code":int(code),"expected":expected,"actual":actual,"matched":expected==actual})
    return {"matched":all(r["matched"] for r in rows),"rows":rows}

def native_widths(raw,page,resource,codes):
    from pypdf import PdfReader
    from pypdf.generic._font import Font
    reader=PdfReader(io.BytesIO(raw))
    if reader.is_encrypted or type(page) is not int or not 1<=page<=len(reader.pages) or not isinstance(resource,str) or not resource.startswith("/") or len(resource)>64:raise ValueError("explicit page/font resource required")
    font_resource=reader.pages[page-1]["/Resources"]["/Font"][resource].get_object()
    if str(font_resource.get("/BaseFont"))!="/ZapfDingbats" or str(font_resource.get("/Subtype"))!="/Type1":raise ValueError("selected ZapfDingbats Type1 only")
    native=Font.from_font_resource(font_resource);widths=native.character_widths
    return {c:widths.get(chr(int(c)),widths.get("default")) for c in codes}

def read(path,limit):
    with Path(path).open("rb") as f:raw=f.read(limit+1)
    if len(raw)>limit:raise ValueError("file budget")
    return raw

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan");p.add_argument("pdf");p.add_argument("--require-plan-sha256",required=True);p.add_argument("--require-pdf-sha256",required=True);a=p.parse_args()
    try:
        plan=read(a.plan,65536);raw=read(a.pdf,64*1024*1024)
        if hashlib.sha256(plan).hexdigest()!=a.require_plan_sha256 or hashlib.sha256(raw).hexdigest()!=a.require_pdf_sha256:raise ValueError("source pin")
        q=json.loads(plan,object_pairs_hook=unique_object)
        if type(q) is not dict or set(q)!={"page","font","widths"}:raise ValueError("explicit plan required")
        review(q["widths"],q["widths"]) # validate before native lookup
        r=review(q["widths"],native_widths(raw,q["page"],q["font"],q["widths"]))
    except Exception:p.exit(2,"Font width evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
