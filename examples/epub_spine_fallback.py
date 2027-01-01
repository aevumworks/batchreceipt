"""Resolve local EPUB spine occurrences to XHTML under an explicit reader profile."""
import argparse
import json
from pathlib import Path,PurePosixPath
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile,BadZipFile

OPF="{http://www.idpf.org/2007/opf}"
CONTAINER="{urn:oasis:names:tc:opendocument:xmlns:container}"
XHTML="{http://www.w3.org/1999/xhtml}"
LIMIT=2*1024*1024

def xml(archive,name):
    info=archive.getinfo(name)
    if info.file_size>LIMIT:raise ValueError("XML member budget")
    with archive.open(info) as f:raw=f.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError("XML member budget")
    text=raw.decode("utf-8","strict")
    text=re.sub(r"<!DOCTYPE\s+html\s*>","",text,count=1)
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b",text,re.I):raise ValueError("unsupported XML declaration")
    return ET.fromstring(text)

def literal_path(value,base=""):
    # This small reader accepts literal relative ZIP-member paths only.
    # Other URI profiles are unavailable rather than guessed.
    if (not value or value.startswith("/") or any(c in value for c in "%?#:\\\0") or
        any(p in ("",".","..") for p in value.split("/"))):
        raise ValueError("literal relative member path required")
    return str(PurePosixPath(base)/value)

def inspect(path):
    with ZipFile(path) as archive:
        members=archive.infolist()
        if len(members)>5000 or len({m.filename for m in members})!=len(members):
            raise ValueError("unique bounded member roster required")
        names={m.filename for m in members}
        root=xml(archive,"META-INF/container.xml")
        roots=root.findall(CONTAINER+"rootfiles/"+CONTAINER+"rootfile")
        if root.tag!=CONTAINER+"container" or len(roots)!=1:raise ValueError("one rootfile required")
        opf=literal_path(roots[0].get("full-path",""))
        base=str(PurePosixPath(opf).parent);base="" if base=="." else base
        package=xml(archive,opf)
        if package.tag!=OPF+"package":raise ValueError("OPF package required")
        manifest=package.findall(OPF+"manifest");spine=package.findall(OPF+"spine")
        if len(manifest)!=1 or len(spine)!=1:raise ValueError("one manifest and spine required")
        items={}
        for item in manifest[0].findall(OPF+"item"):
            ident=item.get("id");media=item.get("media-type");href=literal_path(item.get("href",""),base)
            if not ident or not media or ident in items or href not in names:raise ValueError("manifest identity or member unavailable")
            items[ident]=(href,media,item.get("fallback"))
        roster=spine[0].findall(OPF+"itemref")
        if not roster or len(roster)>5000:raise ValueError("spine budget")
        reports=[];validated=set();checked_bytes=0;chain_steps=0
        for ref in roster:
            current=ref.get("idref");chain=[];seen=set();selected=None
            linear=ref.get("linear","yes")
            if linear not in ("yes","no"):raise ValueError("invalid linear declaration")
            while current:
                chain_steps+=1
                if chain_steps>50000 or current in seen or current not in items:raise ValueError("invalid or excessive fallback chain")
                chain.append(current);seen.add(current)
                href,media,fallback=items[current]
                if media=="application/xhtml+xml":
                    if href not in validated:
                        checked_bytes+=archive.getinfo(href).file_size
                        if checked_bytes>32*1024*1024:raise ValueError("XHTML total budget")
                        if xml(archive,href).tag!=XHTML+"html":raise ValueError("invalid XHTML root")
                        validated.add(href)
                    selected=href;break
                current=fallback
            if not chain:raise ValueError("missing spine idref")
            reports.append({"idref":ref.get("idref"),"linear":linear,"chain":chain,"selected":selected})
        return {"matched":all(r["selected"] is not None for r in reports),"profile":"XHTML-only","spine":reports}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("epub",type=Path);a=p.parse_args()
    try:r=inspect(a.epub)
    except (OSError,ValueError,KeyError,ET.ParseError,BadZipFile,RuntimeError):p.exit(2,"EPUB fallback evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
