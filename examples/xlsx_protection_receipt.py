"""Compare selected password-free XLSX edit-policy declarations, not security."""
import argparse
import json
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile,BadZipFile

from examples.xlsx_merge_receipt import S,tag,xml,selected_worksheet
from examples.xlsx_number_format_receipt import coords,integer

SHEET_FLAGS={"sheet","objects","scenarios","formatCells","formatColumns","formatRows",
             "insertColumns","insertRows","insertHyperlinks","deleteColumns","deleteRows",
             "selectLockedCells","selectUnlockedCells","sort","autoFilter","pivotTables"}


def boolean(value):
    if value is None:return None
    if value in ("0","false"):return False
    if value in ("1","true"):return True
    raise ValueError("invalid declaration boolean")


def fields(element,allowed):
    # Reject unsupported/credential-bearing declarations without returning
    # their values. This is not password or encryption inspection.
    if list(element) or set(element.attrib)-allowed:
        raise ValueError("unsupported edit-policy declaration")
    return {k:boolean(v) for k,v in element.attrib.items()}


def observe(path,sheet,cells):
    selected=coords(cells)
    page=selected_worksheet(path,sheet)
    p=page.findall(tag(S,"sheetProtection"))
    if len(p)>1:raise ValueError("ambiguous sheet protection")
    sheet_flags=fields(p[0],SHEET_FLAGS) if p else None
    # Explicit ranges, conditional protection and workbook protection are
    # not interpreted; this scope only compares the selected declarations.
    with ZipFile(path) as archive:styles=xml(archive,"xl/styles.xml")
    if styles.tag!=tag(S,"styleSheet"):raise ValueError("unsupported styles")
    def collection(name):
        found=styles.findall(tag(S,name))
        if len(found)!=1:raise ValueError("missing or ambiguous styles")
        children=list(found[0])
        if len(children)>65536 or any(x.tag!=tag(S,"xf") for x in children) or ("count" in found[0].attrib and integer(found[0].get("count"))!=len(children)):
            raise ValueError("invalid style collection")
        return children
    xfs,bases=collection("cellXfs"),collection("cellStyleXfs")
    def policy(xf):
        nodes=xf.findall(tag(S,"protection"))
        if len(nodes)>1:raise ValueError("ambiguous cell policy")
        return {"direct":fields(nodes[0],{"locked","hidden"}) if nodes else None,
                "apply_protection":boolean(xf.get("applyProtection"))}
    values={}
    for cell in page.findall(f"{tag(S,'sheetData')}/{tag(S,'row')}/{tag(S,'c')}"):
        address=cell.get("r")
        if address not in selected:continue
        if address in values:raise ValueError("duplicate selected cell")
        ix=integer(cell.get("s","0"))
        if ix>=len(xfs):raise ValueError("cell style missing")
        xf=xfs[ix];base=integer(xf.get("xfId","0"))
        if base>=len(bases):raise ValueError("base style missing")
        values[address]={"cell_style":policy(xf),"base_style":policy(bases[base])}
    if set(values)!=selected:raise ValueError("selected explicit cell missing")
    return {"sheet_policy":sheet_flags,"selected_policies":values}


def compare_snapshots(approved,delivered,sheet,cells):
    x,y=observe(approved,sheet,cells),observe(delivered,sheet,cells)
    changed=[{"cell":k,"fields":[f for f in x["selected_policies"][k]
              if x["selected_policies"][k][f]!=y["selected_policies"][k][f]]}
             for k in sorted(x["selected_policies"]) if x["selected_policies"][k]!=y["selected_policies"][k]]
    same_sheet=x["sheet_policy"]==y["sheet_policy"]
    return {"scope":"selected_password_free_xlsx_edit_policy_declarations",
            "matches":same_sheet and not changed,"sheet_policy_matches":same_sheet,
            "selected_cells":len(cells),"changed_cells":changed,
            "security_or_enforcement_verified":False}


def compare(approved,delivered,sheet,cells,pin):
    from examples.xlsx_declaration_receipt import snapshot
    if not isinstance(pin,str) or not re.fullmatch("[0-9a-f]{64}",pin):raise ValueError("approved digest required")
    with tempfile.TemporaryDirectory(prefix="xlsx-edit-policy-") as tmp:
        a,b=Path(tmp)/"approved.xlsx",Path(tmp)/"delivered.xlsx"
        da=snapshot(approved,a)
        if da!=pin:raise ValueError("approved digest mismatch")
        db=snapshot(delivered,b)
        r=compare_snapshots(a,b,sheet,cells)
    return {**r,"approved_sha256":da,"delivered_sha256":db}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--sheet",required=True);p.add_argument("--cell",action="append",required=True)
    p.add_argument("--require-approved-sha256",required=True)
    a=p.parse_args()
    try:r=compare(a.approved,a.delivered,a.sheet,a.cell,a.require_approved_sha256)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,BadZipFile,ET.ParseError):
        p.exit(2,"edit-policy declaration review unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
