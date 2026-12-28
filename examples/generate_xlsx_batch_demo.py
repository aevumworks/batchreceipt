"""Create the small original fictional XLSX batch-demo assets in a new directory."""
import argparse
import csv
from datetime import datetime
from pathlib import Path


def generate(root):
    import xlsxwriter
    if xlsxwriter.__version__!="3.3.5":
        raise ValueError("use the documented native fixture writer")
    root=Path(root);root.mkdir()
    def make(name,value,cache,edit=True):
        with xlsxwriter.Workbook(root/name) as book:
            book.set_properties({"created":datetime(2026,12,29,0,0,0),"title":"Fictional workbook QA"})
            page=book.add_worksheet("Report")
            page.write_row(0,0,["Input","Total","Reference"])
            page.write_number(1,0,value,book.add_format({"locked":False}))
            page.write_formula(1,1,"=A2*2",book.add_format({"locked":True,"hidden":True}),cache)
            page.write_string(1,2,"001")
            if edit:page.protect("")
            page.print_area("A1:C2")
    make("approved.xlsx",20,40)
    make("good-b.xlsx",21,42)
    make("changed-b.xlsx",21,0,False)
    with (root/"approved-cells.csv").open("x",encoding="utf8",newline="") as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow(["id","file","cell","kind","value","formula"])
        for ident,value in (("a",20),("b",21)):
            writer.writerows([[ident,f"report-{ident}.xlsx","A2","literal",value,""],
                [ident,f"report-{ident}.xlsx","B2","formula",value*2,"=A2*2"],
                [ident,f"report-{ident}.xlsx","C2","literal-text","001",""]])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("new_directory",type=Path)
    generate(p.parse_args().new_directory)
