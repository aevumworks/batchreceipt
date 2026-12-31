"""Generate and check explicit photo/sidecar pairs; all media is synthetic."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import os
from examples.png_xmp_replay import packet

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def fixture(root):
    from PIL import Image
    root.mkdir(parents=True,exist_ok=True)
    rows=[]
    for folder,color,tags,caps in (("A",(12,40,160),["港口","night"],{"x-default":"Harbor","zh-CN":"夜港"}),("B",(170,45,10),["mountain"],{"x-default":"Hill","ja":"丘"})):
        (root/folder).mkdir()
        photo=root/folder/"IMG.jpg";side=root/folder/"IMG.jpg.xmp"
        Image.new("RGB",(16,16),color).save(photo,quality=95)
        side.write_text(packet(tags,list(caps.items())),encoding="utf8")
        rows.append({"id":folder,"photo":folder+"/IMG.jpg","sidecar":folder+"/IMG.jpg.xmp","source_sha256":sha(photo),"tags":tags,"captions":caps})
    return rows

def replay():
    with tempfile.TemporaryDirectory() as d:
        d=Path(d);source=d/"approved";plan=fixture(source)
        p=d/"plan.json";p.write_text(json.dumps(plan,sort_keys=True,ensure_ascii=True),encoding="utf8")
        pin=sha(p);cases=[]
        for name,expected in (("intact",0),("swapped_sidecars",1),("missing_sidecar",1),("changed_photo",1),("reordered_tags",0),("invalid_xml",2),("shared_sidecar",1),("wrong_pin",2)):
            target=d/name;shutil.copytree(source,target)
            a=target/"A/IMG.jpg.xmp";b=target/"B/IMG.jpg.xmp"
            if name=="swapped_sidecars":
                x,y=a.read_bytes(),b.read_bytes();a.write_bytes(y);b.write_bytes(x)
            if name=="missing_sidecar":a.unlink()
            if name=="changed_photo":(target/"A/IMG.jpg").write_bytes((target/"B/IMG.jpg").read_bytes())
            if name=="reordered_tags":a.write_text(packet(list(reversed(plan[0]["tags"])),list(reversed(list(plan[0]["captions"].items())))),encoding="utf8")
            if name=="invalid_xml":a.write_text("<broken>",encoding="utf8")
            if name=="shared_sidecar":
                b.unlink();os.link(a,b)
            before={str(f.relative_to(target)):sha(f) for f in target.rglob("*") if f.is_file()}
            r=subprocess.run([sys.executable,"-S","-B","-m","examples.photo_xmp_pair_receipt",str(target),str(p),
                "--require-plan-sha256","0"*64 if name=="wrong_pin" else pin],capture_output=True,timeout=10)
            report=json.loads(r.stdout);assert r.returncode==expected,(name,report,r.stderr)
            after={str(f.relative_to(target)):sha(f) for f in target.rglob("*") if f.is_file()}
            assert before==after and sha(p)==pin
            if name!="wrong_pin":assert len(report["rows"])==2
            cases.append({"case":name,"exit":r.returncode,"report":report})
        return {"cases":cases,"inputs_unchanged":True}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,ensure_ascii=True,indent=2))
