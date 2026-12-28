"""Compare direct and base number-format declarations for selected numeric cells."""
import argparse
import json
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile, BadZipFile

from examples.xlsx_merge_receipt import S, tag, xml, selected_worksheet


def coords(cells):
    if not 1<=len(cells)<=100 or len(set(cells))!=len(cells):
        raise ValueError("distinct selected cells required")
    for cell in cells:
        m=re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]{0,6})",cell)
        if not m:raise ValueError("canonical cell address required")
        col=0
        for ch in m[1]:col=col*26+ord(ch)-64
        if col>16384 or int(m[2])>1048576:raise ValueError("cell out of bounds")
    return set(cells)


def integer(value):
    if not isinstance(value,str) or not re.fullmatch(r"0|[1-9][0-9]{0,6}",value):
        raise ValueError("invalid style integer")
    return int(value)


def observe(path,sheet,cells):
    selected=coords(cells)
    page=selected_worksheet(path,sheet)
    with ZipFile(path) as archive:
        styles=xml(archive,"xl/styles.xml")
    if styles.tag!=tag(S,"styleSheet"):raise ValueError("unsupported styles namespace")
    def collection(name,kind,required=True):
        found=styles.findall(tag(S,name))
        if not found and not required:return []
        if len(found)!=1:raise ValueError("missing or ambiguous style collection")
        children=list(found[0])
        if (len(children)>65536 or any(x.tag!=tag(S,kind) for x in children)
            or ("count" in found[0].attrib and integer(found[0].get("count"))!=len(children))):
            raise ValueError("invalid style collection")
        return children
    custom={}
    for el in collection("numFmts","numFmt",False):
        i=integer(el.get("numFmtId"));code=el.get("formatCode")
        if i<164 or i in custom or not isinstance(code,str) or not 1<=len(code)<=1024:
            raise ValueError("unsupported explicit number format")
        custom[i]=code
    xfs=collection("cellXfs","xf")
    bases=collection("cellStyleXfs","xf")
    def fmt(xf):
        i=integer(xf.get("numFmtId","0"))
        if i<164:return {"builtin_id":i}
        if i not in custom:raise ValueError("missing custom number format")
        return {"custom_code":custom[i]}
    result={}
    for cell in page.findall(f"{tag(S,'sheetData')}/{tag(S,'row')}/{tag(S,'c')}"):
        address=cell.get("r")
        if address not in selected:continue
        if address in result:raise ValueError("duplicate selected cell")
        # Restrict to explicit stored finite numeric cells, no formulas.
        value=cell.findall(tag(S,"v"))
        if cell.get("t","n")!="n" or cell.find(tag(S,"f")) is not None or len(value)!=1 or not value[0].text:
            raise ValueError("nonliteral numeric cell")
        if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?",value[0].text):
            raise ValueError("unsupported numeric spelling")
        ix=integer(cell.get("s","0"))
        if ix>=len(xfs):raise ValueError("cell XF unavailable")
        xf=xfs[ix];base=integer(xf.get("xfId","0"))
        if base>=len(bases):raise ValueError("base XF unavailable")
        flag=xf.get("applyNumberFormat")
        if flag not in (None,"0","1","true","false"):raise ValueError("invalid apply flag")
        result[address]={"direct":fmt(xf),"base":fmt(bases[base]),"apply_number_format":flag}
    if set(result)!=selected:raise ValueError("selected numeric cell not present")
    return result


def compare_snapshots(approved,delivered,sheet,cells):
    x,y=observe(approved,sheet,cells),observe(delivered,sheet,cells)
    changed=[{"cell":k,"fields":[f for f in x[k] if x[k][f]!=y[k][f]]}
             for k in sorted(x) if x[k]!=y[k]]
    return {"scope":"selected_literal_numeric_cell_direct_and_base_number_format_declarations",
            "matches":not changed,"selected_cells":len(x),"changed":changed}


def compare(approved,delivered,sheet,cells,pin):
    from examples.xlsx_declaration_receipt import snapshot
    if not isinstance(pin,str) or not re.fullmatch("[0-9a-f]{64}",pin):raise ValueError("approved digest required")
    with tempfile.TemporaryDirectory(prefix="xlsx-numformat-") as tmp:
        a,b=Path(tmp)/"approved.xlsx",Path(tmp)/"delivered.xlsx"
        da=snapshot(approved,a)
        if da!=pin:raise ValueError("approved workbook digest mismatch")
        db=snapshot(delivered,b)
        result=compare_snapshots(a,b,sheet,cells)
    return {**result,"approved_sha256":da,"delivered_sha256":db}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--sheet",required=True);p.add_argument("--cell",action="append",required=True)
    p.add_argument("--require-approved-sha256",required=True)
    a=p.parse_args()
    try:r=compare(a.approved,a.delivered,a.sheet,a.cell,a.require_approved_sha256)
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,BadZipFile,ET.ParseError):
        p.exit(2,"number format review unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
