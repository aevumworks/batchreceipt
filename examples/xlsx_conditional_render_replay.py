"""Optional actual Calc PDF export observation, not an Excel rendering oracle."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

def fixtures(root):
    import pandas as pd
    import xlsxwriter
    approved=root/"approved.xlsx"
    with xlsxwriter.Workbook(approved) as book:
        sheet=book.add_worksheet("Report")
        amber=book.add_format({"bg_color":"#FFB000"})
        red=book.add_format({"font_color":"#C00000"})
        sheet.set_column("A:C",20)
        sheet.write_row("A1",["label","value","static control"])
        for row,value in enumerate((-1,6,10),1):sheet.write_row(row,0,[f"row{row}",value])
        sheet.write("C2","amber",amber);sheet.write("C3","red",red)
        for n,fmt in ((5,amber),(7,red)):
            sheet.conditional_format("B2:B4",{"type":"cell","criteria":">","value":n,"format":fmt})
    with ZipFile(approved) as z:parts={name:z.read(name) for name in z.namelist()}
    path="xl/worksheets/sheet1.xml";raw=parts[path]
    block=re.search(rb"<conditionalFormatting .*?</conditionalFormatting>",raw).group()
    first,second=re.findall(rb"<cfRule .*?</cfRule>",block)
    stop=first.replace(b'priority="1"',b'priority="1" stopIfTrue="1"')
    arms={"baseline":block,"stop":block.replace(first,stop),
          "physical-order":block.replace(first+second,second+first),
          "swap-priority":block.replace(first+second,stop.replace(b'priority="1"',b'priority="2"')+second.replace(b'priority="2"',b'priority="1"'))}
    frame=pd.read_excel(approved)
    for name,replacement in arms.items():
        with ZipFile(root/(name+".xlsx"),"w",ZIP_DEFLATED) as z:
            for key,data in parts.items():z.writestr(key,raw.replace(block,replacement) if key==path else data)
        pd.testing.assert_frame_equal(frame,pd.read_excel(root/(name+".xlsx")))
    return list(arms)

def observe(pdf):
    import fitz
    with fitz.open(pdf) as doc:
        if len(doc)!=1:raise ValueError("expected one-page fixture")
        page=doc[0]
        spans=[s for b in page.get_text("dict")["blocks"] for l in b.get("lines",[]) for s in l["spans"]]
        def span(value):
            found=[s for s in spans if s["text"].strip()==value]
            if len(found)!=1:raise ValueError("ambiguous fixture span")
            return found[0]
        target=span("10");red=span("red")
        static_words=[w for w in page.get_text("words") if w[4]=="amber"]
        if len(static_words)!=1:raise ValueError("ambiguous static amber label")
        target_point=fitz.Rect(target["bbox"]).tl+fitz.Point(1,2)
        fills=[d for d in page.get_drawings() if d.get("fill")]
        def amber(d):return tuple(round(255*v) for v in d["fill"])==(255,176,0)
        static_point=fitz.Rect(static_words[0][:4]).tl+fitz.Point(1,2)
        if red["color"]!=0xC00000 or not any(amber(d) and d["rect"].contains(static_point) for d in fills):
            raise ValueError("static color controls absent")
        return {"value_10_font_rgb":f"{target['color']:06X}",
                "value_10_amber_background":any(amber(d) and d["rect"].contains(target_point) for d in fills),
                "static_red_font_verified":True,"static_amber_fill_verified":True}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--soffice",default="soffice");p.add_argument("--timeout",type=int,default=300)
    a=p.parse_args()
    exe=shutil.which(a.soffice)
    if not exe or a.timeout<=0:p.exit(2,"renderer unavailable\n")
    import fitz
    with tempfile.TemporaryDirectory(prefix="conditional-render-") as temp:
        root=Path(temp);names=fixtures(root);output=root/"pdf";output.mkdir()
        cache=root/"cache";cache.mkdir();env=dict(os.environ,XDG_CACHE_HOME=str(cache))
        version=subprocess.run([exe,"--version"],check=True,capture_output=True,text=True,timeout=30,env=env).stdout.strip()
        subprocess.run([exe,"-env:UserInstallation="+(root/"profile").as_uri(),"--headless","--convert-to","pdf","--outdir",str(output),*[str(root/(name+".xlsx")) for name in names]],
                       check=True,capture_output=True,timeout=a.timeout,env=env)
        result={"renderer":version,"pymupdf":fitz.VersionBind,"same_input_data":True,
                "arms":{name:observe(output/(name+".pdf")) for name in names}}
        print(json.dumps(result,indent=2,sort_keys=True))
if __name__=="__main__":main()
