"""Exhaustive three-axis native audiobook delivery experiment with synthetic test signals."""
import hashlib
import itertools
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from examples.m4b_cover_replay import png,ff
from examples.m4b_delivery_receipt import digest

def cli(*args):
    p=subprocess.run([sys.executable,"-B","-m","examples.m4b_delivery_receipt",*map(str,args)],capture_output=True,timeout=60)
    return p.returncode,json.loads(p.stdout)

def replay():
    with tempfile.TemporaryDirectory() as t:
        d=Path(t);rows=[]
        for k in (0,1):
            source="anullsrc=r=16000:cl=mono" if k==0 else "sine=frequency=440:sample_rate=16000"
            ff("-f","lavfi","-i",source,"-t","2","-c:a","aac",d/f"audio{k}.m4a")
            png(d/f"cover{k}.png",32,32,((255,80,0,255) if k==0 else (0,60,255,255)))
            (d/f"chapter{k}.txt").write_text(";FFMETADATA1\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=1000\ntitle="+("Intro" if k==0 else "Wrong")+"\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=1000\nEND=2000\ntitle=End\n",encoding="utf-8")
        for a,b,c in itertools.product((0,1),repeat=3):
            f=d/f"case{a}{b}{c}.m4b"
            ff("-i",d/f"audio{a}.m4a","-i",d/f"cover{b}.png","-i",d/f"chapter{c}.txt",
                "-map","0:a","-map","1:v","-map_metadata","2","-map_chapters","2","-c","copy","-disposition:v:0","attached_pic",f)
        approved=d/"case000.m4b";pin=digest(approved)
        rc,contract=cli("capture",approved,"--require-source-sha256",pin)
        assert rc==0,contract
        assert contract["chapters"]==[{"title":"Intro","start_us":0,"end_us":1000000},{"title":"End","start_us":1000000,"end_us":2000000}]
        assert contract["cover"]["rgba_sha256"]==hashlib.sha256(bytes((255,80,0,255))*1024).hexdigest()
        path=d/"contract.json";path.write_text(json.dumps(contract,sort_keys=True),encoding="utf-8");cpin=digest(path)
        for a,b,c in itertools.product((0,1),repeat=3):
            f=d/f"case{a}{b}{c}.m4b";before=digest(f)
            rc,r=cli("verify",path,f,"--require-contract-sha256",cpin)
            expected={"audio":a==0,"cover":b==0,"chapters":c==0}
            assert r["axes"]==expected,(expected,r)
            assert rc==(0 if all(expected.values()) else 1)
            assert before==digest(f)
            rows.append({"case":f.stem,"axes":r["axes"],"exit":rc})
        assert cli("capture",approved,"--require-source-sha256","0"*64)[0]==2
        assert cli("verify",path,approved,"--require-contract-sha256","0"*64)[0]==2
        assert digest(approved)==pin and digest(path)==cpin
        return {"cases":rows,"wrong_source_pin":2,"wrong_contract_pin":2}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
