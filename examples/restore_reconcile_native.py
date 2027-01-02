"""Restore into a fresh stage, then reconcile into a new verified tree."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from examples.restore_file_native import RESTORE,LOCAL,OLD,NEW
from examples.restore_file_receipt import review

def digest(data):
    return hashlib.sha256(data).hexdigest()

def observe(binary):
    binary=str(Path(binary).resolve())
    version=subprocess.check_output([binary,"version"],text=True).split()[1]
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        env={"HOME":tmp,"PATH":os.defpath,"RESTIC_REPOSITORY":str(root/"repo"),"RESTIC_PASSWORD":"synthetic-test-only","RESTIC_CACHE_DIR":str(root/"cache")}
        def run(*args):
            r=subprocess.run([binary,*args],cwd=root,env=env,capture_output=True,text=True,timeout=40)
            assert r.returncode==0,(args,r.stderr,r.stdout)
        run("init")
        source=root/"src";source.mkdir()
        a=source/"a.txt";a.write_bytes(RESTORE)
        for name in ("b.txt","c.txt"):
            os.link(a,source/name)
        os.utime(a,ns=(OLD,OLD))
        run("backup","src")
        stage=root/"stage";stage.mkdir()
        run("restore","latest:/src","--target",str(stage),"--verify")
        snapshot_plan=[{"path":name,"sha256":digest(RESTORE),"mtime_ns":OLD,"link_group":"snapshot"} for name in ("a.txt","b.txt","c.txt")]
        assert review(stage,snapshot_plan)["matched"]
        for scenario,data in (("different",LOCAL),("same",RESTORE)):
            local=root/scenario;local.mkdir()
            existing=local/"a.txt";existing.write_bytes(data);os.utime(existing,ns=(NEW,NEW))
            plan=[{"path":"a.txt","sha256":digest(data),"mtime_ns":NEW,"link_group":"local","source":"local"}]+[{**row,"source":"snapshot"} for row in snapshot_plan[1:]]
            raw=json.dumps(plan,separators=(",",":")).encode()
            approved=root/"approved.json";approved.write_bytes(raw)
            dst=root/f"result-{scenario}"
            command=[sys.executable,"-S","-B","-m","examples.restore_reconcile",str(local),str(stage),str(approved),str(dst),"--plan-sha256",digest(raw)]
            r=subprocess.run(command,capture_output=True,text=True,timeout=15)
            assert r.returncode==0,r.stdout
            receipt=json.loads(r.stdout)
            assert receipt["matched"] and review(dst,[{k:v for k,v in row.items() if k!="source"} for row in plan])["matched"]
            # Destination link group never links back to either input.
            assert not os.path.samefile(existing,dst/"a.txt")
            assert not os.path.samefile(stage/"b.txt",dst/"b.txt")
            assert os.path.samefile(dst/"b.txt",dst/"c.txt")
            assert not os.path.samefile(dst/"a.txt",dst/"b.txt")
            assert subprocess.run(command,capture_output=True,timeout=15).returncode==2
            assert existing.read_bytes()==data and existing.stat().st_mtime_ns==NEW
            assert approved.read_bytes()==raw and review(stage,snapshot_plan)["matched"]
            rows.append({"scenario":scenario,"receipt":receipt,"source_unchanged":True,"independent_groups":True,"existing_destination_refused":True})
        assert review(source,snapshot_plan)["matched"]
    return {"restic":version,"results":rows}

if __name__=="__main__":
    print(json.dumps(observe(sys.argv[1]),sort_keys=True,indent=2))
