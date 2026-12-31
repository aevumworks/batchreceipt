"""Verify actual native merge files through the same pinned batch entry point."""
import hashlib
import json
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from examples.docx_content_control_replay import build
from examples.docx_content_control_batch_review import observe, SCHEMA


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def replay():
    import docx
    root_report=Path(__file__).with_name(f"docx-content-control-{docx.__version__.replace('.','')}-observed.json")
    old=json.loads(root_report.read_bytes())
    with TemporaryDirectory(prefix="native-control-batch-") as tmp:
        root=Path(tmp)
        approved,stage=root/"approved",root/"stage"
        approved.mkdir()
        stage.mkdir()
        jobs=[]
        for i,args in enumerate(product(("horizontal","vertical"),(0,1),("only","direct","earlier"),("native","control"))):
            a,b=build(*args)
            name=f"case-{i:02}.docx"
            (approved/name).write_bytes(a)
            (stage/name).write_bytes(b)
            jobs.append({"id":f"case-{i:02}","approved":name,"file":name,"approved_sha256":sha(a)})
        plan=root/"plan.json"
        raw=json.dumps({"schema":SCHEMA,"jobs":jobs},sort_keys=True).encode()
        plan.write_bytes(raw)
        snapshot={p.relative_to(root).as_posix():sha(p.read_bytes()) for p in root.rglob("*") if p.is_file()}
        result,code=observe(approved,stage,plan,sha(raw))
        wanted=["match" if r["matched"] else "different" for r in old["rows"]]
        statuses=[j["status"] for j in result["jobs"]]
        if code!=1 or statuses!=wanted or snapshot!={p.relative_to(root).as_posix():sha(p.read_bytes()) for p in root.rglob("*") if p.is_file()}:
            raise ValueError("batch evidence changed")
        return {"python_docx":docx.__version__,"cases":len(statuses),"matches":statuses.count("match"),
                "differences":statuses.count("different"),"unavailable":statuses.count("unavailable"),"unchanged":True}


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True))
