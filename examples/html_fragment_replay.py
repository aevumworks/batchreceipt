"""Real Pandoc HTML fragment outputs, checked without network or browser."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

def link(label,target,text):return {"label":label,"target":target,"target_text":text}
def replay():
    cases=[]
    common='# Section {#target}\n\n[markdown](#target)\n\n<a href="#target">raw HTML</a>\n\n<div id="raw-target">raw target</div>\n\n[raw target markdown](#raw-target)\n'
    def plan(prefix):return [link("markdown",prefix+"target","Section"),link("raw HTML",prefix+"target","Section"),link("raw target markdown",prefix+"raw-target","raw target")]
    unicode='# 建筑 {#建筑}\n\n[中文](#%E5%BB%BA%E7%AD%91)\n\n<div id="A B">Space target</div>\n\n[space](#A%20B)\n'
    matrix=[
        ("unprefixed",common,"",plan(""),0),
        ("prefix_mixed",common,"copy-",plan("copy-"),1),
        ("prefix_repaired",common.replace('href="#target"','href="#copy-target"'),"copy-",plan("copy-"),0),
        ("unicode_encoded",unicode,"",[link("中文","建筑","建筑"),link("space","A B","Space target")],0),
        ("unicode_prefixed",unicode,"p-",[link("中文","p-建筑","建筑"),link("space","p-A B","Space target")],0),
        ("duplicate_id","# First {#dup}\n\n# Second {#dup}\n\n[Jump](#dup)\n","",[link("Jump","dup","First")],1),
        ("wrong_existing","# First {#a}\n\n# Second {#b}\n\n[Jump](#b)\n","",[link("Jump","a","First")],1),
        ("wrong_target_text","# Wrong {#a}\n\n[Jump](#a)\n","",[link("Jump","a","First")],1),
        ("case_diff","# Case {#A-B}\n\n[Case](#a-b)\n","",[link("Case","A-B","Case")],1),
        ("missing_link","# First {#a}\n","",[link("Jump","a","First")],1),
        ("bad_escape",'# First {#a}\n\n<a href="#a%GZ">Jump</a>\n',"",[link("Jump","a","First")],2),
        ("wrong_pin",common,"",plan(""),2),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        for name,md,prefix,approved,code in matrix:
            args=["pandoc","-f","markdown","-t","html5"]
            if prefix:args+=["--id-prefix",prefix]
            r=subprocess.run(args,input=md.encode(),capture_output=True,check=True,timeout=10)
            html=d/(name+".html");html.write_bytes(r.stdout)
            p=d/"plan.json";p.write_text(json.dumps(approved,ensure_ascii=True,sort_keys=True),encoding="utf8")
            pin=hashlib.sha256(p.read_bytes()).hexdigest();before=hashlib.sha256(html.read_bytes()).hexdigest()
            check=subprocess.run([sys.executable,"-S","-B","-m","examples.html_fragment_receipt",str(p),str(html),
                 "--require-approved-sha256","0"*64 if name=="wrong_pin" else pin],capture_output=True,timeout=10)
            report=json.loads(check.stdout)
            assert check.returncode==code,(name,report,r.stdout)
            assert hashlib.sha256(html.read_bytes()).hexdigest()==before and hashlib.sha256(p.read_bytes()).hexdigest()==pin
            cases.append({"case":name,"exit":code,"report":report,"html":r.stdout.decode("utf8"),"approved":approved,"wrong_pin":name=="wrong_pin"})
    return {"pandoc":subprocess.check_output(["pandoc","--version"],text=True).splitlines()[0],"cases":cases,"files_unchanged":True}
def captured(path,pin):
    with path.open("rb") as f:raw=f.read(512*1024+1)
    if len(raw)>512*1024 or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("capture pin")
    fixture=json.loads(raw)
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        for i,row in enumerate(fixture["cases"]):
            html=d/f"{i}.html";html.write_bytes(row["html"].encode("utf8"))
            p=d/f"{i}.json";p.write_text(json.dumps(row["approved"],ensure_ascii=True,sort_keys=True),encoding="utf8")
            approved_pin=hashlib.sha256(p.read_bytes()).hexdigest()
            before=hashlib.sha256(html.read_bytes()).hexdigest()
            r=subprocess.run([sys.executable,"-S","-B","-m","examples.html_fragment_receipt",str(p),str(html),
                "--require-approved-sha256","0"*64 if row["wrong_pin"] else approved_pin],capture_output=True,timeout=10)
            assert r.returncode==row["exit"] and json.loads(r.stdout)==row["report"],row["case"]
            assert hashlib.sha256(html.read_bytes()).hexdigest()==before and hashlib.sha256(p.read_bytes()).hexdigest()==approved_pin
    return fixture

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--captured",type=Path);p.add_argument("--require-capture-sha256")
    a=p.parse_args();result=captured(a.captured,a.require_capture_sha256) if a.captured else replay()
    print(json.dumps(result,sort_keys=True,ensure_ascii=True,indent=2))
