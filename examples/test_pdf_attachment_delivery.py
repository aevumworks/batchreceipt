import hashlib,io,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from examples.pdf_attachment_delivery import review,info,inspect_pdf
try:
    import pymupdf,pypdf
except ImportError:
    pymupdf=None

class AttachmentDeliveryTest(unittest.TestCase):
    def test_roster_independent_of_count(self):
        p={"data":info(b"new"),"keep":info(b"keep")}
        self.assertTrue(review(p,p)["match"])
        self.assertEqual(review(p,{"data":info(b"old"),"extra":info(b"keep")})["changed"],["data"])
        self.assertEqual(review(p,{"data":info(b"old"),"extra":info(b"keep")})["missing"],["keep"])
    @unittest.skipIf(pymupdf is None,"native PDF libraries unavailable")
    def test_actual_update_and_independent_save_receipt(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);p=d/"plan.json";cases=[]
            changes=[("bytes",b"new"),("bytearray",bytearray(b"new")),("bytesio",io.BytesIO(b"new")),("empty_bytes",b""),("empty_bytearray",bytearray()),("empty_bytesio",io.BytesIO(b""))]
            for name,obj in changes+[("native_fresh_new",b"new"),("native_fresh_empty",b""),("metadata_only",b"new")]:
                want=b"" if name.startswith("empty") or name=="native_fresh_empty" else b"new"
                p.write_text(json.dumps({"data":info(want),"keep":info(b"keep")}),encoding="utf8")
                pin=hashlib.sha256(p.read_bytes()).hexdigest();out=d/(name+".pdf")
                with pymupdf.open() as doc:
                    doc.new_page();doc.embfile_add("data",want if name.startswith("native_fresh") else b"old",filename="data.txt",desc="old")
                    doc.embfile_add("keep",b"keep",filename="keep.txt")
                    outcome="ok"
                    try:
                        if name=="metadata_only":doc.embfile_upd("data",desc="new metadata")
                        elif not name.startswith("native_fresh"):doc.embfile_upd("data",obj)
                    except AttributeError:outcome="AttributeError"
                    doc.save(out)
                before=out.read_bytes()
                found=inspect_pdf(out);r=review(json.loads(p.read_text()),found)
                proc=subprocess.run([sys.executable,"-B","-m","examples.pdf_attachment_delivery",str(out),str(p),"--require-plan-sha256",pin],capture_output=True,timeout=8)
                self.assertEqual(proc.returncode,0 if name.startswith("native_fresh") else 1,proc.stderr)
                self.assertEqual(json.loads(proc.stdout),r)
                self.assertEqual(out.read_bytes(),before)
                self.assertEqual(found["keep"],info(b"keep"))
                cases.append((name,outcome,r["match"]))
            self.assertEqual(cases,[("bytes","AttributeError",False),("bytearray","AttributeError",False),("bytesio","AttributeError",False),
                                    ("empty_bytes","ok",False),("empty_bytearray","ok",False),("empty_bytesio","AttributeError",False),
                                    ("native_fresh_new","ok",True),("native_fresh_empty","ok",True),("metadata_only","ok",False)])
