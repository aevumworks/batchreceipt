"""Generate a synthetic four-page delivery and exercise actual PDF readers."""
import io,json,tempfile
from pathlib import Path
from pypdf import PdfWriter,__version__
from pypdf.generic import NameObject,DictionaryObject,DecodedStreamObject
from examples.pdf_heading_stage import prepare,publish,sha

def fixture():
    w=PdfWriter(); rows=[]
    for n,(size,gap) in enumerate(((12,8),(18,12),(24,24),(30,16)),1):
        head=f"HEADING {n}"; body=f"body text {n}"
        p=w.add_blank_page(width=300,height=300)
        p[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})})})
        s=f"BT /F1 {size} Tf 1 0 0 1 40 200 Tm ({head}) Tj /F1 10 Tf 1 0 0 1 40 {200-gap} Tm ({body}) Tj ET"
        c=DecodedStreamObject();c.set_data(s.encode());p[NameObject('/Contents')]=w._add_object(c)
        rows.append({"page":n,"lines":[head,body]})
    b=io.BytesIO();w.write(b);raw=b.getvalue()
    plan=(json.dumps({"version":1,"source_sha256":sha(raw),"pages":rows},sort_keys=True,indent=2)+"\n").encode()
    return raw,plan

def exercise(pdf,plan):
    approved=plan.read_bytes();digest=sha(approved)
    data=prepare(pdf,plan,digest)
    rows=[]
    with tempfile.TemporaryDirectory() as d:
        d=Path(d); dest=d/"result.json";publish(dest,data)
        assert dest.read_bytes()==data
        rows.append({"case":"compact","accepted":True,"sha256":sha(data)})
        for mode in ("plain","layout"):
            try:prepare(pdf,plan,digest,mode)
            except ValueError as e: rows.append({"case":mode,"accepted":False,"error":str(e)})
            else: raise AssertionError("bad candidate accepted")
        for case in ("wrong-roster","wrong-lines","wrong-source"):
            spec=json.loads(approved)
            if case=="wrong-roster":spec["pages"].reverse()
            elif case=="wrong-lines":spec["pages"][0]["lines"]=["body text 1","HEADING 1"]
            else:spec["source_sha256"]="0"*64
            q=d/"plan.json";q.write_text(json.dumps(spec),encoding="utf-8")
            try:prepare(pdf,q,sha(q.read_bytes()))
            except ValueError as e:rows.append({"case":case,"accepted":False,"error":str(e)})
            else:raise AssertionError("bad plan accepted")
        try: publish(dest,b"changed")
        except FileExistsError:rows.append({"case":"existing-output","accepted":False,"preserved":dest.read_bytes()==data})
        else:raise AssertionError("overwrite")
        assert sha(pdf.read_bytes())==json.loads(approved)["source_sha256"]
    return {"version":__version__,"observations":rows}

if __name__=="__main__":
    import sys
    pdf,plan=map(Path,sys.argv[1:3])
    print(json.dumps(exercise(pdf,plan),sort_keys=True,indent=2))
