"""Verify literal stored ordinary XLSX formula declarations, not cached values."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from examples.xlsx_merge_receipt import S,tag,selected_worksheet,MAX_FILE

SCHEMA="batchreceipt.xlsx-formula-declaration.v1"


def sha(raw):return hashlib.sha256(raw).hexdigest()


def coordinate(value):
    if type(value) is not str:raise ValueError("cell type")
    m=re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]{0,6})",value)
    if not m:raise ValueError("canonical cell")
    n=0
    for c in m[1]:n=n*26+ord(c)-64
    if n>16384 or int(m[2])>1048576:raise ValueError("cell outside workbook scope")
    return value


def plan(raw,pin):
    if len(raw)>1024*1024 or sha(raw)!=pin:raise ValueError("approved plan pin/extent")
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate key")
            out[k]=v
        return out
    data=json.loads(raw.decode("utf8"),object_pairs_hook=unique)
    if (type(data) is not dict or set(data)!={"schema","sheet","cells"} or data["schema"]!=SCHEMA
            or type(data["sheet"]) is not str or not 1<=len(data["sheet"])<=31
            or type(data["cells"]) is not list or not 1<=len(data["cells"])<=512):
        raise ValueError("plan schema")
    expected={}
    for c in data["cells"]:
        if type(c) is not dict or set(c)!={"cell","formula"}:raise ValueError("ordinary formula plan")
        addr=coordinate(c["cell"]);f=c["formula"]
        if addr in expected or type(f) is not str or not 1<=len(f)<=8192 or f.startswith("="):
            raise ValueError("canonical stored formula required")
        expected[addr]=f
    return data["sheet"],expected


def read(path,limit):
    with path.open("rb") as f:return f.read(limit+1)


def review(path,raw,pin):
    sheet,expected=plan(raw,pin)
    before=read(path,MAX_FILE)
    if len(before)>MAX_FILE:raise ValueError("workbook byte budget")
    page=selected_worksheet(path,sheet)
    actual={}
    for c in page.findall(f"{tag(S,'sheetData')}/{tag(S,'row')}/{tag(S,'c')}"):
        addr=c.get("r")
        if addr not in expected:continue
        if addr in actual:raise ValueError("duplicate selected cell")
        fs=c.findall(tag(S,"f"))
        if len(fs)>1 or (fs and (fs[0].attrib or len(fs[0]) or fs[0].text is None or len(fs[0].text)>8192)):
            raise ValueError("unsupported shared/array or malformed formula")
        actual[addr]=None if not fs else fs[0].text
    if read(path,MAX_FILE)!=before:raise ValueError("workbook changed during review")
    result=[]
    for i,(addr,f) in enumerate(expected.items()):
        status="missing" if addr not in actual else "not_ordinary_formula" if actual[addr] is None else "matched" if actual[addr]==f else "different"
        result.append({"approved_ordinal":i,"status":status})
    return {"matched":all(r["status"]=="matched" for r in result),"plan_sha256":pin,"workbook_sha256":sha(before),"cells":result}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("workbook",type=Path);p.add_argument("approved",type=Path);p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:r=review(a.workbook,read(a.approved,1024*1024),a.require_plan_sha256)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,RecursionError,BadZipFile,ET.ParseError):p.exit(2,"formula declaration evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
