"""Actual Pandoc ODT repair CLI and independent schema acceptance."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile
from lxml import etree as ET
from odt_list_start_native import CASES, RNG_PIN
from odt_list_start_receipt import review

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pandoc",nargs=2)
    p.add_argument("schema",type=Path)
    a=p.parse_args()
    raw=a.schema.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=RNG_PIN:
        raise ValueError("ODF schema pin")
    schema=ET.RelaxNG(ET.fromstring(raw))
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for exe in a.pandoc:
            label=subprocess.check_output([exe,"--version"],text=True).splitlines()[0]
            for index,starts in enumerate(CASES):
                md=root/"source.md"
                md.write_text("\n\nSeparator\n\n".join(f"{s}. Alpha {i}\n{s+1}. Beta {i}" for i,s in enumerate(starts))+"\n",encoding="utf-8")
                plan=[{"start":s,"items":2} for s in starts]
                approved=root/"approved.json";approved.write_text(json.dumps(plan),encoding="utf-8")
                source=root/f"{label}-{index}-source.odt";out=root/f"{label}-{index}-repaired.odt"
                subprocess.run([exe,str(md),"-o",str(source)],check=True,timeout=20)
                hash_file=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
                before=hash_file(source)
                result=subprocess.run([sys.executable,"-S","-B",str(Path(__file__).with_name("odt_list_start_repair.py")),str(approved),str(source),str(out),"--approved-sha256",hash_file(approved),"--source-sha256",before],check=True,capture_output=True,text=True,timeout=20)
                info=json.loads(result.stdout)
                with ZipFile(source) as old,ZipFile(out) as new:
                    valid=schema.validate(ET.fromstring(new.read("content.xml")))
                    other=old.namelist()==new.namelist() and all(old.read(n)==new.read(n) for n in old.namelist() if n!="content.xml")
                    original=old.read("content.xml");changed=new.read("content.xml")
                    # The fixture contains literal text:start-value only on offending
                    # list start tags or valid first-item tags; stripping such attrs
                    # independently confirms every other content byte is identical.
                    import re
                    remove=lambda s:re.sub(rb' text:start-value="[0-9]+"',b'',s)
                    lexical=remove(original)==remove(changed)
                checked=review(plan,out)["match"]
                if not (valid and other and lexical and checked and hash_file(source)==before
                        and hash_file(out)==info["sha256"]):
                    raise RuntimeError("output acceptance failed")
                if info["changed_lists"]==0 and hash_file(out)!=before:
                    raise RuntimeError("unnecessary file rewrite")
                rows.append({"pandoc":label,"case":index,"changed_lists":info["changed_lists"],
                             "schema_content_valid":valid,"other_members_equal":other,
                             "unrelated_content_bytes_equal":lexical,"list_receipt_match":checked,
                             "source_unchanged":True})
    print(json.dumps(rows,indent=2))

if __name__=="__main__":
    main()
