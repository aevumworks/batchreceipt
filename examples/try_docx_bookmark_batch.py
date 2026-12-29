"""No-dependency trial using synthetic minimal WordprocessingML packages."""
import argparse
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile,ZIP_DEFLATED
from examples.docx_bookmark_batch_review import observe

# Minimal synthetic packages exercise the XML reader; native python-docx
# merge fixtures are independently reproduced in the integration tests.
W="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
def sha(raw):return hashlib.sha256(raw).hexdigest()
def make(kind):
    link='<w:p><w:hyperlink w:anchor="Target"><w:r><w:t>Read target</w:t></w:r></w:hyperlink></w:p>'
    start='<w:bookmarkStart w:id="1" w:name="Target"/>'
    end='<w:bookmarkEnd w:id="1"/>'
    text='<w:p><w:r><w:t>Report text</w:t></w:r></w:p>'
    if kind not in ("missing","continued","good"):raise ValueError("unsupported fixture")
    top='<w:tc><w:tcPr>'+('<w:vMerge w:val="restart"/>' if kind=="continued" else '')+'</w:tcPr>'+text+'</w:tc>'
    bottom='<w:tc><w:tcPr>'+('<w:vMerge/>' if kind=="continued" else '')+'</w:tcPr>'
    bottom+=('<w:p/>' if kind=="missing" else start+'<w:p/>'+end)+'</w:tc>'
    body='<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="2000"/></w:tblGrid><w:tr>'+top+'</w:tr><w:tr>'+bottom+'</w:tr></w:tbl>'
    xml=f'<w:document xmlns:w="{W}"><w:body>{link}{body}<w:sectPr/></w:body></w:document>'
    types='<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>'
    rels='<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'
    b=io.BytesIO()
    with ZipFile(b,"w",ZIP_DEFLATED) as z:
        for name,value in (("[Content_Types].xml",types),("_rels/.rels",rels),("word/document.xml",xml)):
            z.writestr(name,value)
    return b.getvalue()

def trial():
    with TemporaryDirectory(prefix="docx-bookmark-batch-") as d:
        root=Path(d);approved=root/"approved";stage=root/"stage";approved.mkdir();stage.mkdir()
        src=make("good");(approved/"approved.docx").write_bytes(src)
        job_kinds=[("good","good"),("lost","missing"),("moved","continued"),("absent",None)]
        plan={"schema":"batchreceipt.docx-bookmark-batch.v1","jobs":[]}
        for ident,kind in job_kinds:
            name=ident+".docx";plan["jobs"].append(dict(id=ident,file=name,approved="approved.docx",approved_sha256=sha(src)))
            if kind:(stage/name).write_bytes(make(kind))
        planpath=root/"plan.json";raw=json.dumps(plan,sort_keys=True).encode();planpath.write_bytes(raw)
        pin=sha(raw);before={p.name:sha(p.read_bytes()) for p in stage.iterdir()}
        result,code=observe(approved,stage,planpath,pin)
        statuses=[r["status"] for r in result["jobs"]]
        if code!=1 or statuses!=["match","different","different","missing"]:raise ValueError("unexpected trial result")
        if before!={p.name:sha(p.read_bytes()) for p in stage.iterdir()} or sha((approved/"approved.docx").read_bytes())!=sha(src) or sha(planpath.read_bytes())!=pin:
            raise ValueError("trial modified inputs")
        return {"demo_ok":True,"producer_executed":False,"fixtures_unchanged":True,
                "review_exit":code,"jobs":[{"id":r["id"],"status":r["status"]} for r in result["jobs"]]}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.parse_args()
    print(json.dumps(trial(),indent=2,sort_keys=True));return 0
if __name__=="__main__":raise SystemExit(main())
