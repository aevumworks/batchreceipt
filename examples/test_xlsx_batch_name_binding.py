import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from examples.xlsx_batch_review import observe,validate
from examples.xlsx_batch_plan_from_csv import compile_plan
from examples.xlsx_batch_reconcile import reconcile

ROOT=Path(__file__).resolve().parents[1]
def sha(raw):return hashlib.sha256(raw).hexdigest()
def raw(x):return json.dumps(x,sort_keys=True).encode()


class BatchNameBindingTests(unittest.TestCase):
    def test_legacy_and_explicit_names(self):
        csv=b'id,file,cell,kind,value,formula\na,a.xlsx,B1,formula,6,=Rate*2\n'
        args=(csv,sha(csv),"a"*64,"Report",["effective-name-binding"],[])
        for names in (None,[],["Rate","rate"],["bad!name"],["_xlnm.Print_Area"]):
            with self.assertRaises(ValueError):compile_plan(*args,names)
        plan=json.loads(compile_plan(*args,["Rate"]))
        self.assertEqual(plan["names"],["Rate"])
        plan["checks"]=["print-scope"]
        with self.assertRaises(ValueError):validate(plan)
        legacy=json.loads(compile_plan(csv,sha(csv),"a"*64,"Report",["print-scope"],[]))
        self.assertNotIn("names",legacy)
    def test_native_selected_effective_binding_in_two_deliveries(self):
        try:import xlsxwriter,openpyxl
        except ImportError:self.skipTest("requires workbook reader and writer")
        with TemporaryDirectory() as td:
            root=Path(td);prior=root/"prior";prior.mkdir();current=root/"current";current.mkdir()
            ref=root/"approved.xlsx"
            def create(file,global_target="A1",local_target="A1",notes_target=None,reorder=False,cached=6,formula="=Rate*2",dynamic=False):
                with xlsxwriter.Workbook(file) as book:
                    names=["Notes","Rates","Report"] if reorder else ["Report","Rates","Notes"]
                    sheets={n:book.add_worksheet(n) for n in names}
                    sheets["Report"].write_formula("B1",formula,None,cached)
                    sheets["Rates"].write_number("A1",3);sheets["Rates"].write_number("A2",5)
                    def target(cell):return "=Rates!$A$"+cell[-1]
                    book.define_name("Rate",target(global_target))
                    if local_target:book.define_name("Report!Rate","=OFFSET(Rates!$A$1,0,0)" if dynamic else target(local_target))
                    if notes_target:book.define_name("Notes!Rate",target(notes_target))
            create(ref);good=ref.read_bytes()
            cases={"unchanged":{},"wrong_local":{"local_target":"A2"},"shadowed_global":{"global_target":"A2"},
                   "other_sheet":{"notes_target":"A2"},"reordered":{"reorder":True},
                   "scope_change":{"local_target":None},"both_different":{"local_target":"A2","cached":10},
                   "formula_changed":{"formula":"=Rate+3"},"unsupported":{"dynamic":True}}
            csv=("id,file,cell,kind,value,formula\n"+''.join(f"{i},{i}.xlsx,B1,formula,6,=Rate*2\n" for i in cases)).encode()
            p=root/"plan.json"
            csv_file=root/"approved.csv";csv_file.write_bytes(csv)
            compiled=subprocess.run([sys.executable,"-S","-B","-m","examples.xlsx_batch_plan_from_csv",str(csv_file),
                "--require-csv-sha256",sha(csv),"--template-sha256",sha(good),"--sheet","Report",
                "--check","effective-name-binding","--name","Rate","--output",str(p)],cwd=ROOT,capture_output=True,timeout=20)
            self.assertEqual(compiled.returncode,0,compiled.stderr)
            pin=sha(p.read_bytes());plan=json.loads(p.read_bytes())
            self.assertEqual(json.loads(compiled.stdout)["plan_sha256"],pin)
            self.assertEqual(p.read_bytes(),compile_plan(csv,sha(csv),sha(good),"Report",["effective-name-binding"],[],["Rate"]))
            for i,kw in cases.items():
                (prior/(i+".xlsx")).write_bytes(good)
                if not kw:(current/(i+".xlsx")).write_bytes(good)
                else:create(current/(i+".xlsx"),**kw)
            def inventory():
                return {f.relative_to(root).as_posix():sha(f.read_bytes()) for d in (prior,current) for f in d.iterdir()}
            before=inventory()
            a,ac=observe(ref,prior,p,pin);b,bc=observe(ref,current,p,pin)
            self.assertEqual((ac,bc),(0,2))
            observed={j["id"]:j["checks"] for j in b["jobs"]}
            self.assertEqual(observed["wrong_local"],{"cells":"match","effective-name-binding":"different"})
            for i in ("unchanged","shadowed_global","other_sheet","reordered"):
                self.assertEqual(observed[i],{"cells":"match","effective-name-binding":"match"})
            self.assertEqual(observed["scope_change"]["effective-name-binding"],"different")
            self.assertEqual(observed["both_different"],{"cells":"different","effective-name-binding":"different"})
            self.assertEqual(observed["formula_changed"],{"cells":"different","effective-name-binding":"match"})
            self.assertEqual(observed["unsupported"],{"cells":"match","effective-name-binding":"unavailable"})
            # Independent legacy policy: the exact same delivered files can pass selected
            # cells and calculation policy while the chosen name's binding differs.
            legacy=root/"legacy.json"
            legacy.write_bytes(compile_plan(csv,sha(csv),sha(good),"Report",["calculation-policy"],[]))
            prev,prevcode=observe(ref,current,legacy,sha(legacy.read_bytes()))
            prevrows={j["id"]:j for j in prev["jobs"]}
            self.assertEqual(prevrows["wrong_local"]["status"],"match")
            self.assertEqual(prevrows["wrong_local"]["checks"],{"cells":"match","calculation-policy":"match"})
            for i,expected in (("wrong_local","$A$2"),("shadowed_global","$A$1"),("other_sheet","$A$1"),("reordered","$A$1")):
                w=openpyxl.load_workbook(current/(i+".xlsx"),read_only=False)
                v=openpyxl.load_workbook(current/(i+".xlsx"),data_only=True,read_only=True)
                try:
                    self.assertEqual(w["Report"]["B1"].value,"=Rate*2")
                    self.assertEqual(v["Report"]["B1"].value,6)
                    self.assertEqual(list(w["Report"].defined_names["Rate"].destinations),[("Rates",expected)])
                finally:w.close();v.close()
            old,new=raw(a),raw(b)
            r,code=reconcile(plan,pin,old,new,sha(old))
            self.assertEqual(code,2)
            result={j["id"]:j["classification"] for j in r["jobs"]}
            self.assertEqual(result["wrong_local"],"regressed")
            self.assertEqual(result["reordered"],"changed_still_matching")
            self.assertEqual(result["unchanged"],"unchanged_accepted")
            self.assertFalse(r["retry_authorized"])
            old_file=root/"prior.json";new_file=root/"current.json"
            old_file.write_bytes(old);new_file.write_bytes(new)
            cli=subprocess.run([sys.executable,"-S","-B","-m","examples.xlsx_batch_reconcile","--plan",str(p),
                "--require-plan-sha256",pin,"--prior",str(old_file),"--require-prior-sha256",sha(old),
                "--current",str(new_file)],cwd=ROOT,capture_output=True,timeout=20)
            self.assertEqual(cli.returncode,2,cli.stderr)
            self.assertEqual(json.loads(cli.stdout),r)
            self.assertEqual(inventory(),before)
            # Existing acceptance with just a print scope check observes neither selected binding.
            for optimized in (False,True):
                result_cli=subprocess.run([sys.executable,"-B"]+(["-O"] if optimized else [])+["-m","examples.xlsx_batch_review",
                    "--template",str(ref),"--stage",str(current),"--plan",str(p),"--require-plan-sha256",pin],
                    cwd=ROOT,capture_output=True,timeout=45)
                self.assertEqual(result_cli.returncode,2,result_cli.stderr)
                self.assertEqual(json.loads(result_cli.stdout),b)
