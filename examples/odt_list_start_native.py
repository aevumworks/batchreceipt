"""Generate invented ODTs with two real Pandoc versions and validate XML."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile
from lxml import etree as ET
from odt_list_start_receipt import review, T

RNG_PIN="40bad03efdbb02825230d357da0aa6ac679934c5bf56c6281752c0c24d58e4e6"
CASES=((1,), (2,), (7,), (42,), (1,7,42), (7,7))


def control(source, target):
    # Only invented fixtures: relocate the invalid declaration to the
    # first item, preserving all other ZIP members. No user-file edits.
    with ZipFile(source) as old, ZipFile(target,"x") as new:
        for info in old.infolist():
            data=old.read(info)
            if info.filename=="content.xml":
                root=ET.fromstring(data)
                for node in root.iter(T+"list"):
                    value=node.attrib.pop(T+"start-value",None)
                    if value is not None:
                        node.find(T+"list-item").set(T+"start-value",value)
                data=ET.tostring(root,encoding="UTF-8",xml_declaration=True)
            new.writestr(info,data)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pandoc", nargs=2)
    p.add_argument("schema",type=Path)
    a=p.parse_args()
    raw=a.schema.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=RNG_PIN:
        raise ValueError("ODF schema pin")
    schema=ET.RelaxNG(ET.fromstring(raw))
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for version,exe in enumerate(a.pandoc):
            label=subprocess.check_output([exe,"--version"],text=True).splitlines()[0]
            for index,starts in enumerate(CASES):
                md=root/"input.md"
                md.write_text("\n\nSeparator\n\n".join(
                    f"{s}. Alpha {i}\n{s+1}. Beta {i}" for i,s in enumerate(starts))+"\n",
                    encoding="utf-8")
                plan=[{"start":s,"items":2} for s in starts]
                result=root/f"{version}-{index}.odt"
                subprocess.run([exe,str(md),"-o",str(result)],check=True,timeout=20)
                approved=root/"approved.json"
                approved.write_text(json.dumps(plan),encoding="utf-8")
                pin=hashlib.sha256(approved.read_bytes()).hexdigest()
                outputs=[("native",result)]
                if version==1:
                    fixed=root/f"control-{index}.odt"
                    control(result,fixed);outputs.append(("placement-control",fixed))
                for mode,path in outputs:
                    before=hashlib.sha256(path.read_bytes()).hexdigest()
                    verdict=review(plan,path)
                    got=subprocess.run([sys.executable,"-S","-B",str(Path(__file__).with_name("odt_list_start_receipt.py")),str(approved),str(path),"--approved-sha256",pin],capture_output=True,text=True,timeout=15)
                    if (got.returncode!=int(not verdict["match"]) or json.loads(got.stdout)!=verdict or hashlib.sha256(path.read_bytes()).hexdigest()!=before):
                        raise RuntimeError("CLI mismatch or file modification")
                    with ZipFile(path) as z:
                        valid=schema.validate(ET.fromstring(z.read("content.xml")))
                    rows.append({"pandoc":label,"case":index,"mode":mode,
                                 "schema_content_valid":valid,**verdict})
                    if mode=="placement-control" and not (valid and verdict["match"]):
                        raise RuntimeError("placement control did not pass")
    print(json.dumps(rows,indent=2))


if __name__=="__main__":
    main()
