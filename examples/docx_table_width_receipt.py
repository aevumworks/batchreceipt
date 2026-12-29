"""Check declared full-width table grid against explicit page/margin intent."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile,BadZipFile
from examples.pptx_slide_sequence_receipt import read,part,MAX_BYTES,MAX_EXPANDED
from examples.docx_table_layout_receipt import W

def one(parent,name):
    nodes=parent.findall(W+name)
    if len(nodes)!=1:raise ValueError("exactly one "+name+" required")
    return nodes[0]
def twips(node,name):
    text=node.get(W+name)
    if text is None or not re.fullmatch(r"[0-9]{1,7}",text):raise ValueError("explicit nonnegative twips")
    return int(text)

def inspect(raw):
    if not 0<len(raw)<=MAX_BYTES:raise ValueError("package budget")
    with ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(names)>10000 or len({n.casefold() for n in names})!=len(names) or sum(i.file_size for i in infos)>MAX_EXPANDED:raise ValueError("inventory")
        doc,_=part(z,"word/document.xml")
        if doc.tag!=W+"document":raise ValueError("ordinary document")
        body=one(doc,"body");sec=one(body,"sectPr")
        if len(list(doc.iter(W+"sectPr")))!=1:raise ValueError("one section required")
        if sec.find(W+"sectPrChange") is not None:raise ValueError("tracked section")
        pg=one(sec,"pgSz");mar=one(sec,"pgMar")
        if twips(mar,"gutter")!=0:raise ValueError("gutter outside scope")
        cols=sec.findall(W+"cols")
        if len(cols)>1 or (cols and (cols[0].get(W+"num","1")!="1" or len(cols[0]))):raise ValueError("single-column section required")
        width=twips(pg,"w");left=twips(mar,"left");right=twips(mar,"right")
        if width<=left+right:raise ValueError("nonpositive content width")
        table=one(body,"tbl")
        if len(list(doc.iter(W+"tbl")))!=1:raise ValueError("one direct table")
        props=one(table,"tblPr")
        if props.find(W+"tblInd") is not None or props.find(W+"tblpPr") is not None:raise ValueError("indented/floating table outside scope")
        grid=one(table,"tblGrid")
        if any(col.tag!=W+"gridCol" for col in grid):raise ValueError("ordinary grid")
        widths=[twips(c,"w") for c in grid]
        if not 1<=len(widths)<=128 or any(w==0 for w in widths):raise ValueError("positive column widths")
        rows=table.findall(W+"tr")
        if not 1<=len(rows)<=20000 or len(rows)!=len(list(table.iter(W+"tr"))):raise ValueError("ordinary table rows")
        mismatches=[]
        for i,row in enumerate(rows,1):
            cells=row.findall(W+"tc")
            if len(cells)!=len(widths) or len(cells)!=len(list(row.iter(W+"tc"))):raise ValueError("ordinary unmerged cells")
            for j,(cell,w) in enumerate(zip(cells,widths),1):
                pr=one(cell,"tcPr")
                if any(pr.find(W+x) is not None for x in ("gridSpan","vMerge","hMerge")):raise ValueError("merged cell")
                value=one(pr,"tcW")
                if value.get(W+"type")!="dxa":raise ValueError("explicit cell width")
                if twips(value,"w")!=w:mismatches.append({"row":i,"column":j})
        return {"page_width_twips":width,"left_twips":left,"right_twips":right,
                "columns":len(widths),"grid_twips":sum(widths),"cell_grid_differences":mismatches}

def review(raw,plan):
    if type(plan) is not dict or set(plan)!={"page_width_twips","left_twips","right_twips","columns"} or any(type(x) is not int or not 0<=x<=1000000 for x in plan.values()):
        raise ValueError("explicit full-width intent")
    wanted=plan["page_width_twips"]-plan["left_twips"]-plan["right_twips"];n=plan["columns"]
    if wanted<=0 or not 1<=n<=128:raise ValueError("plan geometry")
    observed=inspect(raw);section_matches=all(observed[k]==v for k,v in plan.items())
    # At most half a twip per column when equal EMU fractions round to twips.
    tolerance=n//2
    delta=observed["grid_twips"]-wanted
    return {"matched":section_matches and abs(delta)<=tolerance and not observed["cell_grid_differences"],
            "section_matched":section_matches,"expected_grid_twips":wanted,"grid_delta_twips":delta,
            "rounding_tolerance_twips":tolerance,"observed":observed,"rendered":False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("docx",type=Path);p.add_argument("plan",type=Path);p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:
        with a.plan.open("rb") as f:plan=f.read(65537)
        if len(plan)>65536 or hashlib.sha256(plan).hexdigest()!=a.require_plan_sha256:raise ValueError("plan pin")
        def unique(pairs):
            obj={}
            for k,v in pairs:
                if k in obj:raise ValueError("duplicate key")
                obj[k]=v
            return obj
        r=review(read(a.docx),json.loads(plan.decode("utf8"),object_pairs_hook=unique))
    except (ValueError,OSError,TypeError,UnicodeError,BadZipFile,RuntimeError,ET.ParseError):
        p.exit(2,"DOCX geometry evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
