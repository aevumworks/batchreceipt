"""Actual XlsxWriter future-function prefix behavior with quoted literals."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import xlsxwriter
from examples.xlsx_formula_declaration_receipt import SCHEMA,review,sha

CASES=[
    ("plain_delimiter",'TEXTAFTER(A2,".")','_xlfn.TEXTAFTER(A2,".")'),
    ("prefix_inside_literal",'TEXTAFTER(A2,"_xlfn.")','_xlfn.TEXTAFTER(A2,"_xlfn.")'),
    ("explicit_prefix",'_xlfn.TEXTAFTER(A2,"_xlfn.")','_xlfn.TEXTAFTER(A2,"_xlfn.")'),
    ("nested",'IF(A2="_xlfn.",TEXTAFTER(A2,"."),"x")','IF(A2="_xlfn.",_xlfn.TEXTAFTER(A2,"."),"x")'),
    ("escaped_quote",'IF(A2="""_xlfn.""",TEXTAFTER(A2,"."),"x")','IF(A2="""_xlfn.""",_xlfn.TEXTAFTER(A2,"."),"x")'),
    ("literal_only",'IF(A2="_xlfn.","yes","no")','IF(A2="_xlfn.","yes","no")'),
    ("already_qualified_other",'IF(A2="",_xlfn.TEXTAFTER(A2,"."),TEXTAFTER(A2,"."))','IF(A2="",_xlfn.TEXTAFTER(A2,"."),_xlfn.TEXTAFTER(A2,"."))'),
]


def source(path,formulas):
    with xlsxwriter.Workbook(path,{"use_future_functions":True}) as w:
        sheet=w.add_worksheet("Data");sheet.write_string("A2","_xlfn.TEXTAFTER")
        for n,formula in enumerate(formulas,2):sheet.write_formula(f"B{n}","="+formula,None,0)


def approved():
    return json.dumps({"schema":SCHEMA,"sheet":"Data","cells":[{"cell":f"B{i}","formula":e} for i,(_,_,e) in enumerate(CASES,2)]},sort_keys=True).encode()


def replay():
    from examples.xlsx_merge_receipt import selected_worksheet,S,tag
    p=approved();pin=sha(p)
    with TemporaryDirectory() as d:
        a=Path(d)/"native.xlsx";b=Path(d)/"explicit.xlsx"
        source(a,[f for _,f,_ in CASES]);source(b,[e for _,_,e in CASES])
        def observed(path):
            page=selected_worksheet(path,"Data")
            return [f.text for f in page.findall(f".//{tag(S,'f')}")]
        av,bv=observed(a),observed(b)
        r=review(a,p,pin);fixed=review(b,p,pin)
        assert fixed["matched"] and bv==[e for _,_,e in CASES]
        return {"xlsxwriter":xlsxwriter.__version__,"cases":[{"case":n,"stored":av[i],"approved":e,"status":r["cells"][i]["status"]} for i,(n,_,e) in enumerate(CASES)],"explicit_all_match":fixed["matched"]}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
