"""Move a witnessed invalid ODT start declaration to the first list item."""
import argparse
import copy
import hashlib
import io
import json
from pathlib import Path
import re
from xml.parsers import expat
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile, ZIP_STORED, ZIP_DEFLATED

try:
    from .odt_list_start_receipt import review, positive, validate_plan, unique, read_xml, LIMIT, T
except ImportError:
    from odt_list_start_receipt import review, positive, validate_plan, unique, read_xml, LIMIT, T

MAX_ARCHIVE=32*1024*1024
MAX_MEMBERS=64*1024*1024
MIME=b"application/vnd.oasis.opendocument.text"
NS=T[1:-1]+"}"
ATTR=re.compile(rb'''[ \t\r\n]+([A-Za-z_][A-Za-z0-9_.:-]*)[ \t\r\n]*=[ \t\r\n]*("[^"]*"|'[^']*')''')


def pinned(path, digest, limit):
    with path.open("rb") as f:
        raw=f.read(limit+1)
    if len(raw)>limit or hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("size or approved digest")
    return raw


def lexical_tag(raw, pos, literal):
    # Only the exact literal UTF-8 tag spelling emitted by Pandoc is admitted.
    start=b"<"+literal
    if raw[pos:pos+len(start)]!=start:
        raise ValueError("unsupported tag prefix")
    cursor=pos+len(start)
    attributes={}
    while True:
        match=ATTR.match(raw,cursor)
        if match is None:
            if re.match(rb"[ \t\r\n]*>",raw[cursor:cursor+32]) is None:
                raise ValueError("unsupported tag spelling")
            return attributes,pos+len(start)
        name=match.group(1)
        if name in attributes:
            raise ValueError("duplicate lexical attribute")
        attributes[name]=(match.start(),match.end(),match.group(2)[1:-1])
        cursor=match.end()


def move_starts(raw, plan):
    # Expat independently identifies actual XML elements and attribute namespaces.
    # Lexical slices retain the rest of content.xml byte for byte.
    raw.decode("utf-8-sig")
    parser=expat.ParserCreate(namespace_separator="}")
    stack=[]
    lists=[]
    edits=[]
    def start(name,attrs):
        stack.append(name)
        if name==NS+"list":
            if len(lists)>=len(plan):
                raise ValueError("unexpected list")
            index=len(lists)
            value=attrs.get(NS+"start-value")
            lists.append({"depth":len(stack),"seen":False,"value":value})
            if value is not None:
                if positive(value)!=plan[index]["start"]:
                    raise ValueError("misplaced declaration disagrees with plan")
                lex,_=lexical_tag(raw,parser.CurrentByteIndex,b"text:list")
                span=lex.get(b"text:start-value")
                if span is None or span[2]!=value.encode("ascii"):
                    raise ValueError("unsupported lexical start declaration")
                edits.append((span[0],span[1],b""))
        elif name==NS+"list-item" and lists:
            row=lists[-1]
            if len(stack)==row["depth"]+1 and not row["seen"]:
                row["seen"]=True
                if row["value"] is not None:
                    if NS+"start-value" in attrs:
                        raise ValueError("first-item declaration already present")
                    lex,offset=lexical_tag(raw,parser.CurrentByteIndex,b"text:list-item")
                    if b"text:start-value" in lex:
                        raise ValueError("conflicting lexical attribute")
                    edits.append((offset,offset,b' text:start-value="'+row["value"].encode("ascii")+b'"'))
    def end(name):
        if not stack or stack.pop()!=name:
            raise ValueError("XML stack")
    def forbidden(*_):
        raise ValueError("DTD unsupported")
    parser.StartElementHandler=start
    parser.EndElementHandler=end
    parser.StartDoctypeDeclHandler=forbidden
    parser.EntityDeclHandler=forbidden
    parser.Parse(raw,True)
    if len(lists)!=len(plan) or any(not x["seen"] for x in lists):
        raise ValueError("list roster")
    for low,high,replacement in reversed(edits):
        raw=raw[:low]+replacement+raw[high:]
    return raw,len(edits)//2


def repair(source,plan):
    validate_plan(plan)
    # Existing independent receipt admits only the narrow decimal list profile.
    before=review(plan,io.BytesIO(source))
    actual=before["observed"]
    if len(actual)!=len(plan) or any(a["items"]!=e["items"] or
            (not a["misplaced_start"] and a["start"]!=e["start"])
            for a,e in zip(actual,plan)):
        raise ValueError("unrelated start/count mismatch")
    with ZipFile(io.BytesIO(source)) as original:
        infos=original.infolist()
        names=[x.filename for x in infos]
        if (not infos or names[0]!="mimetype" or infos[0].compress_type!=ZIP_STORED
                or infos[0].file_size!=len(MIME) or original.read(infos[0])!=MIME
                or len(infos)>1000 or len(set(names))!=len(names)
                or sum(x.file_size for x in infos)>MAX_MEMBERS):
            raise ValueError("bounded unique ODT package required")
        if any((x.flag_bits&1) or x.compress_type not in (ZIP_STORED,ZIP_DEFLATED)
                or (x.filename.lower().startswith("meta-inf/") and
                    "signature" in x.filename.lower()) for x in infos):
            raise ValueError("signed/encrypted or unsupported archive")
        manifest=read_xml(original,"META-INF/manifest.xml")
        if any(x.tag.endswith("}encryption-data") for x in manifest.iter()):
            raise ValueError("encrypted ODT unsupported")
        result=io.BytesIO()
        changes=0
        expected_digests={}
        with ZipFile(result,"w") as target:
            target.comment=original.comment
            for info in infos:
                raw=original.read(info)
                if info.filename=="content.xml":
                    raw,changes=move_starts(raw,plan)
                expected_digests[info.filename]=hashlib.sha256(raw).hexdigest()
                target.writestr(copy.copy(info),raw)
        output=result.getvalue()
        if changes!=sum(a["misplaced_start"] for a in actual):
            raise ValueError("repair count mismatch")
        if not changes:
            # An already-matching input needs no repackaging.
            output=source
        # Independent re-open of generated package, no skipped or added members.
        with ZipFile(io.BytesIO(output)) as generated:
            if generated.namelist()!=names or any(hashlib.sha256(generated.read(name)).hexdigest()!=digest
                    for name,digest in expected_digests.items()):
                raise ValueError("archive delivery mismatch")
    after=review(plan,io.BytesIO(output))
    if not after["match"]:
        raise ValueError("independent output receipt refused repair")
    return output,{"changed_lists":changes,"match":True,
                   "sha256":hashlib.sha256(output).hexdigest()}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path)
    p.add_argument("source",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--approved-sha256",required=True)
    p.add_argument("--source-sha256",required=True)
    a=p.parse_args()
    try:
        plan=json.loads(pinned(a.approved,a.approved_sha256,LIMIT),object_pairs_hook=unique)
        source=pinned(a.source,a.source_sha256,MAX_ARCHIVE)
        out,report=repair(source,plan)
        with a.output.open("xb") as f:
            f.write(out)
        if hashlib.sha256(a.output.read_bytes()).hexdigest()!=report["sha256"]:
            raise ValueError("output readback")
    except (ValueError,OSError,RuntimeError,BadZipFile,ET.ParseError,expat.ExpatError,RecursionError):
        p.exit(2,"ODT repair unavailable or failed; review any partial new output\n")
    print(json.dumps(report,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
