import hashlib,json,tempfile
from pathlib import Path
import pandas as pd,xlsxwriter,openpyxl
def row(i,width):
    return [f"{i:08d}"]+[f"项目-{i}-{j}" if j%3==0 else i*100+j for j in range(1,width)]
def write_pandas(path,rows,width,constant):
    df=pd.DataFrame([row(i,width) for i in range(rows)],columns=[f"C{j}" for j in range(width)])
    with pd.ExcelWriter(path,engine="xlsxwriter",engine_kwargs={"options":{"constant_memory":constant,"strings_to_formulas":False,"strings_to_urls":False,"strings_to_numbers":False}}) as w:
        df.to_excel(w,index=False,sheet_name="Report")
def write_rows(path,rows,width):
    with xlsxwriter.Workbook(path,{"constant_memory":True,"strings_to_formulas":False,"strings_to_urls":False,"strings_to_numbers":False}) as book:
        sheet=book.add_worksheet("Report")
        for j in range(width):
            if sheet.write_string(0,j,f"C{j}")!=0:raise RuntimeError("header")
        for i in range(rows):
            for j,v in enumerate(row(i,width)):
                rc=sheet.write_string(i+1,j,v) if isinstance(v,str) else sheet.write_number(i+1,j,v)
                if rc!=0:raise RuntimeError("write")
def observe(path,rows,width):
    mismatch=empty=present=0
    book=openpyxl.load_workbook(path,read_only=True,data_only=False)
    try:
        s=book["Report"]
        it=s.iter_rows(min_row=1,max_row=rows+1,min_col=1,max_col=width,values_only=True)
        count=0
        for i,values in enumerate(it):
            want=[f"C{j}" for j in range(width)] if i==0 else row(i-1,width)
            if i==0 and list(values)!=want:raise RuntimeError("header mismatch")
            if i==0:continue
            count+=1
            for a,b in zip(values,want):
                present+=a is not None;empty+=a is None
                mismatch+=type(a)!=type(b) or a!=b
        if count!=rows:raise RuntimeError("row count mismatch")
        return {"dimension_rows":s.max_row,"dimension_cols":s.max_column,"present":present,"empty":empty,"mismatch":mismatch}
    finally:book.close()
def main():
    cases=[]
    with tempfile.TemporaryDirectory() as tmp:
        for rows,width in [(5,3),(128,6),(1500,8)]:
            for mode in ["pandas_default","pandas_constant","row_major_constant"]:
                p=Path(tmp)/f"{rows}-{mode}.xlsx"
                if mode=="row_major_constant":write_rows(p,rows,width)
                else:write_pandas(p,rows,width,mode=="pandas_constant")
                r=observe(p,rows,width)
                wanted=(rows-1)*(width-1) if mode=="pandas_constant" else 0
                if r["mismatch"]!=wanted:raise RuntimeError(r)
                cases.append(dict(rows=rows,width=width,mode=mode,expected_cells=rows*width,**r))
    return {"pandas":pd.__version__,"xlsxwriter":xlsxwriter.__version__,"openpyxl":openpyxl.__version__,"cases":cases}
if __name__=="__main__":print(json.dumps(main(),indent=2))
