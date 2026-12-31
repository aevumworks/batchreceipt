"""Dependency-free selected Word control batch trial over synthetic packages."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

W="http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fixture(tag="FormA", mode="control"):
    # Same visible word in every control and plain-text delivery.
    node=(f'<w:sdt><w:sdtPr><w:id w:val="17"/><w:tag w:val="{tag}"/><w:alias w:val="label"/><w:text/></w:sdtPr>'
          '<w:sdtContent><w:r><w:t>VALUE</w:t></w:r></w:sdtContent></w:sdt>')
    if mode=="plain":
        node='<w:r><w:t>VALUE</w:t></w:r>'
    elif mode=="duplicate":
        node+=node
    elif mode!="control":
        raise ValueError("unknown fixture mode")
    xml=f'<w:document xmlns:w="{W}"><w:body><w:p>{node}</w:p><w:sectPr/></w:body></w:document>'
    types='<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>'
    rels='<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'
    stream=io.BytesIO()
    with ZipFile(stream,"w",ZIP_DEFLATED) as z:
        for name,value in (("[Content_Types].xml",types),("_rels/.rels",rels),("word/document.xml",xml)):
            z.writestr(name,value)
    return stream.getvalue()


def trial():
    with TemporaryDirectory(prefix="docx-control-batch-") as tmp:
        root=Path(tmp)
        approved,stage=root/"approved",root/"stage"
        approved.mkdir()
        stage.mkdir()
        a,b=fixture("FormA"),fixture("FormB")
        (approved/"A.docx").write_bytes(a)
        (approved/"B.docx").write_bytes(b)
        jobs=[]

        def add(ident, ref, data):
            name=ident+".docx"
            jobs.append({"id":ident,"approved":ref+".docx","file":name,
                         "approved_sha256":sha(a if ref=="A" else b)})
            if data is not None:
                (stage/name).write_bytes(data)
        add("exact-A","A",a)
        add("exact-B","B",b)
        add("lost-editability","A",fixture("FormA","plain"))
        add("wrong-template","B",a)
        add("missing","A",None)
        add("empty","A",b"")
        add("ambiguous","A",fixture("FormA","duplicate"))
        plan=root/"plan.json"

        def run(selected, wanted_status, wanted_exit):
            raw=json.dumps({"schema":"batchreceipt.docx-content-control-batch.v1","jobs":selected},sort_keys=True).encode()
            plan.write_bytes(raw)
            before={p.name:sha(p.read_bytes()) for p in stage.iterdir()}
            r=subprocess.run([sys.executable,"-S","-B","-m","examples.docx_content_control_batch_review",
                              "--approved",str(approved),"--stage",str(stage),"--plan",str(plan),
                              "--require-plan-sha256",sha(raw)],capture_output=True,text=True,timeout=15,
                             cwd=Path(__file__).resolve().parents[1])
            if r.returncode!=wanted_exit:
                raise ValueError("batch verdict mismatch")
            d=json.loads(r.stdout)
            if ([row["status"] for row in d["jobs"]]!=wanted_status or d["producer_executed"]
                or before!={p.name:sha(p.read_bytes()) for p in stage.iterdir()}
                or (approved/"A.docx").read_bytes()!=a or (approved/"B.docx").read_bytes()!=b
                or plan.read_bytes()!=raw):
                raise ValueError("batch roster or input changed")
            return {"exit":r.returncode,"jobs":[{"id":row["id"],"status":row["status"]} for row in d["jobs"]]}

        return {"demo_ok":True,"producer_executed":False,"fixtures_unchanged":True,
                "exact":run(jobs[:2],["match","match"],0),
                "differences":run(jobs[:6],["match","match","different","different","missing","empty"],1),
                "unavailable":run(jobs,["match","match","different","different","missing","empty","unavailable"],2)}


if __name__=="__main__":
    print(json.dumps(trial(),sort_keys=True,indent=2))
