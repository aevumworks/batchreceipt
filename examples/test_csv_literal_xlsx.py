import csv,hashlib,json,subprocess,sys,unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from examples.csv_literal_xlsx import operate,Difference

ROOT=Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

class CsvLiteralXlsxTests(unittest.TestCase):
    def test_native_literal_roundtrip_and_unchanged_sources(self):
        try:import xlsxwriter,openpyxl
        except ImportError:self.skipTest("requires native XLSX reader and writer")
        with TemporaryDirectory() as tmp:
            root=Path(tmp);src=root/"数据 sample.csv";out=root/"报告 sample.xlsx"
            with src.open("w",encoding="utf-8-sig",newline="") as f:
                w=csv.writer(f);w.writerow(["id","empty","formula","unicode","newline","url"])
                for i in range(4096):w.writerow([f"{i:08d}","","=1+2",f"项目 {i}","line\nnext","https://example.invalid/?v=a=b"])
            pin=digest(src)
            r=operate("write",src,out,pin)
            self.assertEqual((r["rows"],r["columns"],r["literal_cells"]),(4097,6,24582))
            self.assertEqual(r["xlsx_sha256"],digest(out));self.assertEqual(digest(src),pin)
            before=digest(out)
            for optimized in (False,True):
                p=subprocess.run([sys.executable,"-B"]+(["-O"] if optimized else [])+
                  ["-m","examples.csv_literal_xlsx","verify",str(src),str(out),"--require-csv-sha256",pin],
                  cwd=ROOT,capture_output=True,timeout=30)
                self.assertEqual(p.returncode,0,p.stderr)
                self.assertEqual(json.loads(p.stdout),dict(r,mode="verify"))
                self.assertEqual(digest(out),before)
            with self.assertRaises(FileExistsError):operate("write",src,out,pin)
            self.assertEqual(digest(out),before)
    def test_native_bad_inputs_and_false_shape(self):
        try:import xlsxwriter,openpyxl
        except ImportError:self.skipTest("requires native XLSX reader and writer")
        with TemporaryDirectory() as tmp:
            root=Path(tmp);src=root/"in.csv";out=root/"result.xlsx"
            for payload in (b"",b"a,b\nc\n",b'"unclosed',b"a"*32768,b"a\x00b"):
                src.write_bytes(payload)
                with self.assertRaises((ValueError,csv.Error)):operate("write",src,out,digest(src))
                self.assertFalse(out.exists())
            src.write_text("id,value\n0001,=1+2\n",encoding="utf8")
            pin=digest(src)
            with self.assertRaises(ValueError):operate("write",src,out,"0"*64)
            self.assertFalse(out.exists())
            with xlsxwriter.Workbook(out) as w:
                s=w.add_worksheet("Data")
                s.write_row(0,0,["id","value"]);s.write_string(1,0,"0001");s.write_formula(1,1,"=1+2",None,3)
            with self.assertRaises(Difference):operate("verify",src,out,pin)
            out2=root/"extra.xlsx"
            with xlsxwriter.Workbook(root/"base.xlsx") as w:
                s=w.add_worksheet("Data");s.write_row(0,0,["id","value"])
                s.write_string(1,0,"0001");s.write_string(1,1,"=1+2");s.write_string(2,0,"extra")
            # Stale declared dimensions hide row 3 from an ordinary bounded reader.
            with ZipFile(root/"base.xlsx") as a,ZipFile(out2,"w") as b:
                for info in a.infolist():
                    data=a.read(info)
                    if info.filename=="xl/worksheets/sheet1.xml":
                        self.assertIn(b'A1:B3',data);data=data.replace(b'A1:B3',b'A1:B2')
                    b.writestr(info,data)
            with self.assertRaises(Difference):operate("verify",src,out2,pin)
            before=digest(out2)
            with self.assertRaises(FileExistsError):operate("write",src,out2,pin)
            self.assertEqual(digest(out2),before)
    def test_native_spreadsheet_escape_boundary(self):
        try:import xlsxwriter,openpyxl
        except ImportError:self.skipTest("requires native XLSX reader and writer")
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            for i,value in enumerate(("a\rb","a\r\nb","_x000D_","_x000A_","_x005F_","_x0041_","_X000D_","_x005F_x000D_")):
                with self.subTest(value=repr(value)):
                    src=root/f"input{i}.csv";out=root/f"output{i}.xlsx"
                    with src.open("w",encoding="utf8",newline="") as f:
                        csv.writer(f).writerows([["field"],[value]])
                    pin=digest(src)
                    with self.assertRaisesRegex(ValueError,"spreadsheet escape boundary"):
                        operate("write",src,out,pin)
                    self.assertFalse(out.exists())
                    # openpyxl reports exact source text for its own unescaped
                    # inline strings; that alone cannot prove Excel Xstring semantics.
                    w=openpyxl.Workbook(write_only=True);t=w.create_sheet("Data")
                    t.append(["field"]);t.append([value]);w.save(out)
                    b=openpyxl.load_workbook(out,read_only=True)
                    try:self.assertEqual(b.active["A2"].value,value)
                    finally:b.close()
                    before=digest(out)
                    with self.assertRaisesRegex(ValueError,"spreadsheet escape boundary"):
                        operate("verify",src,out,pin)
                    self.assertEqual(digest(out),before);self.assertEqual(digest(src),pin)
            p=subprocess.run([sys.executable,"-B","-m","examples.csv_literal_xlsx","verify",str(src),str(out),"--require-csv-sha256",pin],cwd=ROOT,capture_output=True,timeout=30)
            self.assertEqual(p.returncode,2);self.assertIn(b"no normalization performed",p.stderr)
            self.assertNotIn(value.encode(),p.stderr)
            src=root/"normal-crlf.csv";out=root/"normal-crlf.xlsx"
            with src.open("w",encoding="utf8",newline="") as f:
                csv.writer(f).writerows([["field"],["a\nb"],["a\tb"],["😀"],["_x000_"]])
            self.assertEqual(operate("write",src,out,digest(src))["literal_cells"],5)
            self.assertEqual(operate("verify",src,out,digest(src))["literal_cells"],5)

    def test_snapshot_rejects_wrong_pin_without_optional_dependencies(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);src=root/"input.csv";out=root/"out.xlsx";src.write_text("a\n")
            with self.assertRaises(ValueError):operate("write",src,out,"0"*64)
            self.assertFalse(out.exists())

    def test_native_no_overwrite_on_publication_race(self):
        try:import xlsxwriter,openpyxl
        except ImportError:self.skipTest("requires native XLSX reader and writer")
        with TemporaryDirectory() as tmp:
            root=Path(tmp);src=root/"in.csv";out=root/"out.xlsx";src.write_text("x,y\n")
            pin=digest(src)
            def collision(staged,destination):
                Path(destination).write_bytes(b"other writer")
                raise FileExistsError("fixture")
            with patch("examples.csv_literal_xlsx.os.link",side_effect=collision):
                with self.assertRaises(FileExistsError):operate("write",src,out,pin)
            self.assertEqual(out.read_bytes(),b"other writer")
            self.assertEqual(digest(src),pin)
