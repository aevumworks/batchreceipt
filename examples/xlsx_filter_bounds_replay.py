"""Native pandas export, openpyxl and XlsxWriter, independently approved bounds."""
import hashlib,json
from pathlib import Path
from tempfile import TemporaryDirectory
import pandas as pd
import openpyxl
import xlsxwriter
from examples.xlsx_filter_bounds import expected,review

CASES=((0,25),(0,26),(0,27),(0,52),(0,53),(0,702),(0,703),
       (25,1),(25,2),(26,3),(701,1),(701,2),(702,3),(16382,2))

def replay():
    rows=[]
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        for c,m in CASES:
            cols=[f"c{i}" for i in range(m)]
            data=[list(range(m)),[i+10 for i in range(m)]]
            frame=pd.DataFrame(data,columns=cols)
            for r in (0,4):
                plan={"sheet":"Report","start_row":r,"start_col":c,"data_rows":2,"columns":m}
                raw=json.dumps(plan,sort_keys=True).encode();pin=hashlib.sha256(raw).hexdigest()
                wanted=expected(plan)
                for engine in ("openpyxl","xlsxwriter"):
                    for mode in ("native","explicit"):
                        x=root/"synthetic.xlsx"
                        try:
                            with pd.ExcelWriter(x,engine=engine) as writer:
                                frame.to_excel(writer,index=False,header=True,startrow=r,startcol=c,
                                               sheet_name="Report",autofilter=(mode=="native"))
                                if mode=="explicit":
                                    sheet=writer.sheets["Report"]
                                    if engine=="openpyxl":sheet.auto_filter.ref=wanted
                                    else:sheet.autofilter(r,c,r+2,c+m-1)
                            before=x.read_bytes()
                            rec=review(x,raw,pin)
                            try:
                                w=openpyxl.load_workbook(x);sheet=w["Report"]
                                values=list(sheet.iter_rows(min_row=r+1,max_row=r+3,min_col=c+1,max_col=c+m,values_only=True))
                                same=values==[tuple(cols),*map(tuple,data)];w.close()
                            except Exception:same=None
                            if x.read_bytes()!=before:raise ValueError("input changed")
                            rows.append({"startrow":r,"startcol":c,"columns":m,"engine":engine,"kind":mode,
                                "expected":wanted,"actual":rec["observed_range"],"status":rec["range_status"],"values_match":same})
                        except (ValueError,TypeError,IndexError) as exc:
                            rows.append({"startrow":r,"startcol":c,"columns":m,"engine":engine,"kind":mode,
                                         "expected":wanted,"status":"unavailable","error":type(exc).__name__})
    return {"pandas":pd.__version__,"openpyxl":openpyxl.__version__,"xlsxwriter":xlsxwriter.__version__,"rows":rows}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
