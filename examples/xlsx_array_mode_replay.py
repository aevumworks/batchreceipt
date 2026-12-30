"""Actual XlsxWriter array sources and openpyxl saved copies."""
import hashlib,json,tempfile
from pathlib import Path
from examples.xlsx_array_mode_receipt import compare,inspect

def run():
    import xlsxwriter,openpyxl
    cases=[]
    with tempfile.TemporaryDirectory(prefix="array-mode-native-") as td:
        p=Path(td)
        for count in (1,2,3):
            for dynamic in (False,True):
                a=p/"input.xlsx";b=p/"output.xlsx"
                w=xlsxwriter.Workbook(a);s=w.add_worksheet("Report")
                for col in "ABC"[:count]:
                    fn=s.write_dynamic_array_formula if dynamic else s.write_array_formula
                    fn(f"{col}1:{col}3",f"=ROW({col}1:{col}3)")
                w.close();wb=openpyxl.load_workbook(a);wb.save(b);wb.close()
                r=compare(a,b,"Report",hashlib.sha256(a.read_bytes()).hexdigest())
                cases.append({"count":count,"dynamic":dynamic,"matches":r["matches"],"changed":len(r["changed"]),
                              "same_formulas":all({k:v for k,v in r["approved"][c].items() if k!="dynamic"}=={k:v for k,v in r["observed"][c].items() if k!="dynamic"} for c in r["approved"])})
    return {"xlsxwriter":xlsxwriter.__version__,"openpyxl":openpyxl.__version__,"cases":cases}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
