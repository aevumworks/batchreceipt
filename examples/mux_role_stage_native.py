"""Verify real stage and publish commands in a disposable local fixture directory."""
import copy,hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from examples.mux_track_roles_native import create_source
from examples.mux_track_roles_receipt import capture,review
from examples.mux_role_stage import file_digest

def run():
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);s=create_source(d);pin=file_digest(s);plan=capture(s)
        p=d/"plan.json";p.write_bytes(json.dumps(plan).encode());pp=file_digest(p)
        def call(name,*,src=s,sourcepin=pin,planpath=p,planpin=pp,order=None,existing=False,wanted=0):
            dest=d/(name+".mkv")
            if existing:dest.write_bytes(b"existing")
            cmd=[sys.executable,"-S","-B","-m","examples.mux_role_stage",str(src),str(planpath),str(dest),"--source-sha256",sourcepin,"--plan-sha256",planpin]
            if order is not None:cmd+=["--order",*map(str,order)]
            r=subprocess.run(cmd,capture_output=True,text=True);assert r.returncode==wanted,(name,r.stdout,r.stderr)
            if wanted==0:
                actual=capture(dest);assert review(plan,actual)["accepted"] and actual==[plan[i] for i in (order if order is not None else range(len(plan)))]
            else:
                assert dest.read_bytes()==b"existing" if existing else not dest.exists()
            assert file_digest(s)==pin
            rows.append(dict(case=name,exit=r.returncode,created=wanted==0,existing_preserved=existing))
        call("normal")
        call("reverse",order=[0,2,1,4,3])
        call("mixed",order=[4,2,0,3,1])
        call("bad-source-pin",sourcepin="0"*64,wanted=2)
        call("bad-plan-pin",planpin="0"*64,wanted=2)
        call("bad-order",order=[0,1,2,3,3],wanted=2)
        call("existing",existing=True,wanted=2)
        wrong=copy.deepcopy(plan);wrong[-1]["forced"]=0
        bad=d/"wrong.json";bad.write_bytes(json.dumps(wrong).encode())
        call("bad-roles",planpath=bad,planpin=file_digest(bad),wanted=2)
    return dict(cases=rows)
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,separators=(",",":")))
