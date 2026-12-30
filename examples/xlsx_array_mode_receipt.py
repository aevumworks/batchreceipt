"""Review literal selected-sheet array formula mode; no formula evaluation."""
import argparse,json,re,tempfile
from pathlib import Path
from zipfile import ZipFile,BadZipFile
import xml.etree.ElementTree as ET
from examples.xlsx_merge_receipt import selected_worksheet,S,R,P,tag,xml
from examples.xlsx_chart_cache_receipt import snapshot

XDA="http://schemas.microsoft.com/office/spreadsheetml/2017/dynamicarray"

def dynamic_record(path):
    with ZipFile(path) as z:
        rel=xml(z,"xl/_rels/workbook.xml.rels")
        matches=[r for r in rel.findall(tag(P,"Relationship")) if r.get("Type")==R+"/sheetMetadata"]
        if len(matches)!=1 or matches[0].get("Target") not in ("metadata.xml","/xl/metadata.xml") or matches[0].get("TargetMode","Internal")!="Internal":
            raise ValueError("unsupported sheet metadata binding")
        root=xml(z,"xl/metadata.xml")
        types=root.findall(f"{tag(S,'metadataTypes')}/{tag(S,'metadataType')}")
        future=root.findall(tag(S,"futureMetadata"))
        records=root.findall(f"{tag(S,'cellMetadata')}/{tag(S,'bk')}")
        if root.tag!=tag(S,"metadata") or len(types)!=1 or types[0].get("name")!="XLDAPR" or types[0].get("cellMeta")!="1" or len(future)!=1 or future[0].get("name")!="XLDAPR" or len(records)!=1:
            raise ValueError("unsupported metadata roster")
        children=list(records[0])
        exts=future[0].findall(f"{tag(S,'bk')}/{tag(S,'extLst')}/{tag(S,'ext')}")
        if len(exts)!=1 or exts[0].get("uri","").upper()!="{BDBB8CDC-FA1E-496E-A857-3C3F30C029C3}":raise ValueError("unsupported dynamic metadata extension")
        props=exts[0].findall(tag(XDA,"dynamicArrayProperties"))
        if len(children)!=1 or children[0].tag!=tag(S,"rc") or children[0].attrib!={"t":"1","v":"0"} or len(future[0].findall(tag(S,"bk")))!=1 or len(props)!=1 or props[0].attrib!={"fDynamic":"1","fCollapsed":"0"}:
            raise ValueError("unsupported dynamic array record")

def inspect(path,sheet):
    page=selected_worksheet(Path(path),sheet)
    rows={};dynamic=False
    for cell in page.findall(f"{tag(S,'sheetData')}/{tag(S,'row')}/{tag(S,'c')}"):
        fs=cell.findall(tag(S,"f"))
        if len(fs)>1:raise ValueError("ambiguous formula")
        if not fs or fs[0].get("t")!="array":continue
        f=fs[0];address=cell.get("r","");span=f.get("ref","");cm=cell.get("cm")
        if not re.fullmatch(r"[A-Z]{1,3}[1-9][0-9]{0,6}",address) or not re.fullmatch(r"[A-Z]{1,3}[1-9][0-9]{0,6}(:[A-Z]{1,3}[1-9][0-9]{0,6})?",span) or address in rows or cm not in (None,"1") or not f.text:
            raise ValueError("unsupported array declaration")
        dynamic|=cm=="1";rows[address]={"formula":f.text,"ref":span,"dynamic":cm=="1"}
    if dynamic:dynamic_record(path)
    return rows

def compare(approved,received,sheet,pin):
    if not isinstance(pin,str) or not re.fullmatch(r"[0-9a-f]{64}",pin):raise ValueError("approval digest required")
    with tempfile.TemporaryDirectory(prefix="array-mode-") as td:
        a=Path(td)/"a.xlsx";b=Path(td)/"b.xlsx"
        if snapshot(approved,a)!=pin:raise ValueError("approval mismatch")
        actual=snapshot(received,b);x,y=inspect(a,sheet),inspect(b,sheet)
    if not x:raise ValueError("approved array declarations absent")
    changed=[k for k in sorted(x.keys()|y.keys()) if x.get(k)!=y.get(k)]
    return {"matches":not changed,"changed":changed,"approved":x,"observed":y,"approved_sha256":pin,"observed_sha256":actual}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("received",type=Path);p.add_argument("--sheet",required=True);p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=compare(a.approved,a.received,a.sheet,a.require_approved_sha256)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,BadZipFile,ET.ParseError):p.exit(2,"array mode evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])
if __name__=="__main__":raise SystemExit(main())
