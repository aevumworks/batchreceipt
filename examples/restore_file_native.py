"""Real local Restic restore trials on invented files, without deletion."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

RESTORE=b"snapshot invented contents\n"
LOCAL=b"newer invented local file\n"
OLD=1577934245000000000
NEW=1749283750000000000

def digest(data):
    return hashlib.sha256(data).hexdigest()

def observe(binary):
    binary=str(Path(binary).resolve())
    version=subprocess.check_output([binary,"version"],text=True).split()[1]
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        # Isolated synthetic repo; no credentials, no real backup storage.
        env={"HOME":str(root),"PATH":os.defpath,"RESTIC_REPOSITORY":str(root/"repo"),"RESTIC_PASSWORD":"synthetic-test-only","RESTIC_CACHE_DIR":str(root/"cache")}
        def run(*args,output=False):
            r=subprocess.run([binary,*args],cwd=root,env=env,capture_output=True,text=True,timeout=40)
            if r.returncode:
                raise AssertionError((args,r.returncode,r.stderr,r.stdout))
            return r.stdout+r.stderr if output else r.stdout
        run("init")
        source=root/"src";source.mkdir()
        a=source/"a.txt";a.write_bytes(RESTORE)
        os.link(a,source/"b.txt")
        os.utime(a,ns=(OLD,OLD))
        run("backup","src")
        # Snapshot path relative to its root is explicitly selected.
        for mode in ("never","if-newer"):
            for scenario in ("empty","different","same"):
                target=root/f"{mode}-{scenario}";target.mkdir()
                if scenario!="empty":
                    before=LOCAL if scenario=="different" else RESTORE
                    local=target/"a.txt";local.write_bytes(before)
                    os.utime(local,ns=(NEW,NEW))
                else:
                    before=RESTORE
                # Policy: a preserved local edit must remain byte/time-identical,
                # missing file must contain snapshot bytes. Different content
                # necessarily implies separate inodes; same-content existing
                # row is independently preserved, so no forced hard-linking.
                plan=[{"path":"a.txt","sha256":digest(before),"mtime_ns":OLD if scenario=="empty" else NEW,"link_group":"snapshot" if scenario=="empty" else "local"},
                      {"path":"b.txt","sha256":digest(RESTORE),"mtime_ns":OLD,"link_group":"snapshot"}]
                approved=root/"plan.json"
                raw=json.dumps(plan,separators=(",",":")).encode()
                approved.write_bytes(raw)
                log=run("restore","latest:/src","--target",str(target),"--overwrite",mode,"--verify",output=True)
                r=subprocess.run([sys.executable,"-S","-B","-m","examples.restore_file_receipt",str(target),str(approved),"--plan-sha256",digest(raw)],capture_output=True,text=True,timeout=15)
                if r.returncode not in (0,1):
                    raise AssertionError((r.returncode,r.stdout,r.stderr,log))
                results.append({"mode":mode,"scenario":scenario,"receipt":json.loads(r.stdout),"zero_verified":"verifying 0 files" in log,"a_local_bytes":(target/"a.txt").read_bytes()==before,"b_snapshot_bytes":(target/"b.txt").is_file() and (target/"b.txt").read_bytes()==RESTORE})
                assert approved.read_bytes()==raw
        assert a.read_bytes()==RESTORE and (source/"b.txt").read_bytes()==RESTORE
        assert all(r["receipt"]["matched"] for r in results if r["scenario"]=="empty")
    return {"restic":version,"results":results}

if __name__=="__main__":
    print(json.dumps(observe(sys.argv[1]),sort_keys=True,indent=2))
