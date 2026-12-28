"""Review selected WordprocessingML tracked revision declarations, not sanitization."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile,BadZipFile

from examples.pptx_slide_sequence_receipt import read,part,MAX_BYTES,MAX_EXPANDED

W="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
PART=re.compile(r"word/(?:document|header[0-9]+|footer[0-9]+|footnotes|endnotes)\.xml")
KINDS={"ins","del","moveFrom","moveTo","rPrChange","pPrChange","tblPrChange","tblGridChange",
       "trPrChange","tcPrChange","sectPrChange","numberingChange","cellIns","cellDel","cellMerge",
       "moveFromRangeStart","moveFromRangeEnd","moveToRangeStart","moveToRangeEnd",
       "customXmlInsRangeStart","customXmlInsRangeEnd","customXmlDelRangeStart","customXmlDelRangeEnd",
       "customXmlMoveFromRangeStart","customXmlMoveFromRangeEnd","customXmlMoveToRangeStart","customXmlMoveToRangeEnd"}


def inventory(raw):
    if not 0<len(raw)<=MAX_BYTES:raise ValueError("package size")
    result={};count=0
    with ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(names)>10000 or len({n.casefold() for n in names})!=len(names) or sum(i.file_size for i in infos)>MAX_EXPANDED:
            raise ValueError("package inventory")
        if "word/document.xml" not in names:raise ValueError("missing standard main document")
        for name in sorted(n for n in names if PART.fullmatch(n)):
            tree,_=part(z,name)
            expected=("document" if name.endswith("/document.xml") else "hdr" if "/header" in name else
                      "ftr" if "/footer" in name else "footnotes" if name.endswith("/footnotes.xml") else "endnotes")
            if tree.tag!=f"{{{W}}}{expected}":raise ValueError("unsupported story root")
            rows=[]
            for node in tree.iter():
                if not node.tag.startswith("{"+W+"}"):continue
                kind=node.tag.split("}",1)[1]
                if kind not in KINDS:continue
                count+=1
                if count>10000:raise ValueError("revision marker budget")
                # Exact parsed XML, including author and payload, for comparison
                # only. The actual report never emits either.
                rows.append((kind,hashlib.sha256(ET.tostring(node,encoding="utf-8")).hexdigest()))
            if rows:result[name]=rows
    return result

def compare(approved,delivered,pin):
    if not isinstance(pin,str) or not re.fullmatch("[0-9a-f]{64}",pin) or hashlib.sha256(approved).hexdigest()!=pin:
        raise ValueError("approved digest mismatch")
    a,b=inventory(approved),inventory(delivered)
    return {"matched":a==b,"approved_revision_markers":sum(map(len,a.values())),
            "delivered_revision_markers":sum(map(len,b.values())),
            "changed_story_parts":sum(a.get(n)!=b.get(n) for n in a.keys()|b.keys()),
            "approved_selected_marker_counts":{k:sum(row[0]==k for rows in a.values() for row in rows) for k in sorted(KINDS) if any(row[0]==k for rows in a.values() for row in rows)},
            "delivered_selected_marker_counts":{k:sum(row[0]==k for rows in b.values() for row in rows) for k in sorted(KINDS) if any(row[0]==k for rows in b.values() for row in rows)},
            "sanitization_verified":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=compare(read(a.approved),read(a.delivered),a.require_approved_sha256)
    except (OSError,ValueError,KeyError,TypeError,ET.ParseError,BadZipFile,RuntimeError,RecursionError):
        p.exit(2,"selected DOCX revision evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])

if __name__=="__main__":raise SystemExit(main())
