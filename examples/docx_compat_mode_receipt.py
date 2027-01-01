"""Review the explicit Word compatibilityMode declaration, not rendered behavior."""
import argparse,hashlib,io,json
from pathlib import Path
from zipfile import ZipFile,BadZipFile
import xml.etree.ElementTree as ET
from examples.pptx_slide_sequence_receipt import read,part,MAX_BYTES,MAX_EXPANDED
from examples.docx_hyperlink_receipt import W,R,P
URI="http://schemas.microsoft.com/office/word"
q=lambda n:f"{{{W}}}{n}"

def relationships(z,path,kind):
    root,_=part(z,path)
    if root.tag!=f"{{{P}}}Relationships":raise ValueError("relationships root")
    ids=[x.get("Id") for x in root]
    if any(x.tag!=f"{{{P}}}Relationship" or not x.get("Id") for x in root) or len(set(ids))!=len(ids):
        raise ValueError("ambiguous relationships")
    return [x for x in root if x.get("Type")==R+"/"+kind]

def review(raw,mode):
    if mode not in ("14","15") or not 0<len(raw)<=MAX_BYTES:raise ValueError("explicit supported mode and bounded package")
    with ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[x.filename for x in infos]
        if len(names)>10000 or len({x.casefold() for x in names})!=len(names) or sum(x.file_size for x in infos)>MAX_EXPANDED:
            raise ValueError("package inventory")
        root=relationships(z,"_rels/.rels","officeDocument")
        if len(root)!=1 or root[0].get("Target") not in ("word/document.xml","/word/document.xml") or root[0].get("TargetMode","Internal")!="Internal":
            raise ValueError("ordinary main document required")
        doc,_=part(z,"word/document.xml")
        if doc.tag!=q("document"):raise ValueError("ordinary document")
        rels=relationships(z,"word/_rels/document.xml.rels","settings") if "word/_rels/document.xml.rels" in names else []
        if not rels:
            return {"matched":False,"required":mode,"status":"no_settings_relationship","declared":[]}
        if len(rels)!=1 or rels[0].get("Target") not in ("settings.xml","/word/settings.xml") or rels[0].get("TargetMode","Internal")!="Internal":
            raise ValueError("ordinary internal settings part required")
        settings,_=part(z,"word/settings.xml")
        if settings.tag!=q("settings"):raise ValueError("settings root")
        compat=settings.findall(q("compat"))
        values=[x.get(q("val")) for parent in compat for x in parent.findall(q("compatSetting")) if x.get(q("name"))=="compatibilityMode" and x.get(q("uri"))==URI]
        state="match" if len(compat)==1 and values==[mode] else "differs"
        return {"matched":state=="match","required":mode,"status":state,"declared":values,"compat_containers":len(compat)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("docx",type=Path);p.add_argument("--required-mode",choices=["14","15"],required=True);a=p.parse_args()
    try:
        raw=read(a.docx);r=review(raw,a.required_mode)
    except (OSError,ValueError,KeyError,TypeError,ET.ParseError,BadZipFile):return 2
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
