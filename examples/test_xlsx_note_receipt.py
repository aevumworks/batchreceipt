import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

try:
    import openpyxl
    import pandas
except ImportError:
    openpyxl=pandas=None

HERE=Path(__file__).resolve().parent


@unittest.skipUnless(openpyxl and pandas,"requires openpyxl and pandas")
class NoteReceiptTests(unittest.TestCase):
    def test_native_same_values_different_notes(self):
        from openpyxl.comments import Comment
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); approved=p/"approved.xlsx"; delivered=p/"delivered.xlsx"
            book=openpyxl.Workbook(); ws=book.active;ws.title="Report"
            ws.append(["id","value"]);ws.append(["001","ready"]);ws.append(["002","hold"])
            ws["B2"].comment=Comment("Check evidence\n中文","Reviewer A")
            ws["B3"].comment=Comment("Await signoff","Reviewer B")
            book.save(approved);book.close()
            pin=hashlib.sha256(approved.read_bytes()).hexdigest()
            def run(path=delivered,digest=pin,sheet="Report",area="A1:C4"):
                q=subprocess.run([sys.executable,"-B",str(HERE/"xlsx_note_receipt.py"),str(approved),
                                  str(path),"--sheet",sheet,"--range",area,
                                  "--require-approved-sha256",digest],capture_output=True,timeout=20)
                return q.returncode,json.loads(q.stdout) if q.stdout else None
            def values(path):
                w=openpyxl.load_workbook(path,read_only=True,data_only=True)
                try:return list(w["Report"].iter_rows(min_row=1,max_row=4,min_col=1,max_col=3,values_only=True))
                finally:w.close()
            original=values(approved)
            w=openpyxl.load_workbook(approved);w.save(delivered);w.close()
            self.assertEqual(run()[0],0)
            for mode in ("author","text","move"):
                w=openpyxl.load_workbook(approved);s=w["Report"]
                if mode=="author":s["B2"].comment=Comment(s["B2"].comment.text,"Wrong reviewer")
                elif mode=="text":s["B2"].comment=Comment("Different evidence",s["B2"].comment.author)
                else:
                    comment=s["B2"].comment
                    s["B2"].comment=None
                    s["C2"].comment=comment
                w.save(delivered);w.close()
                self.assertEqual(values(delivered),original)
                code,r=run()
                self.assertEqual(code,1)
                if mode=="move":
                    self.assertEqual(r["missing_cells"],["B2"])
                    self.assertEqual(r["unexpected_cells"],["C2"])
                else:self.assertEqual(r["changed"],[{"cell":"B2","fields":[mode]}])
            # Actual normal table export, preserving every original cell value.
            df=pandas.read_excel(approved,sheet_name="Report",dtype=str,keep_default_na=False)
            df.to_excel(delivered,sheet_name="Report",index=False,engine="openpyxl")
            self.assertEqual(values(delivered),original)
            code,r=run()
            self.assertEqual(code,1)
            self.assertEqual(r["missing_cells"],["B2","B3"])
            self.assertEqual(r["delivered_notes"],0)
            self.assertEqual(run(digest="0"*64)[0],2)
            self.assertEqual(run(sheet="Missing")[0],2)
            self.assertEqual(run(area="A1:A3")[0],2)
            # Unsupported modern-note fixture must not be silently passed.
            with ZipFile(delivered,"a") as z:
                z.writestr("xl/threadedComments/threadedComment1.xml","<fixture/>")
            self.assertEqual(run()[0],2)
            self.assertEqual(hashlib.sha256(approved.read_bytes()).hexdigest(),pin)
