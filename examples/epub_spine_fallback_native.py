"""Native Pandoc extraction against wholly invented EPUB spine fallback plans."""
import argparse
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile
from zipfile import ZipFile,ZIP_STORED,ZIP_DEFLATED
from examples.epub_spine_fallback import inspect

CONTAINER='<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OPS/book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'

def xhtml(marker):
    return f'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>{marker}</title></head><body><p>{marker}</p></body></html>'

def make(path,kind,order):
    # All text and the one-pixel bitmap are invented. No external dependencies.
    bmp=struct.pack("<2sIHHI",b"BM",58,0,0,54)+struct.pack("<IiiHHIIiiII",40,1,1,1,24,0,4,0,0,0,0)+b"\x00\x00\x00\x00"
    if kind=="direct":target="extra"
    elif kind=="bitmap":target="foreign"
    elif kind=="chain":target="chain"
    elif kind=="text":target="text"
    elif kind=="unavailable":target="unavailable"
    else:raise ValueError(kind)
    ids=["first",target,"last"] if order=="middle" else [target,"first","last"]
    spine="".join(f'<itemref idref="{i}"/>' for i in ids)
    package=f'''<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">
    <metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:invented:epub</dc:identifier><dc:title>Invented fallback</dc:title><dc:language>en</dc:language><meta property="dcterms:modified">2020-01-01T00:00:00Z</meta></metadata>
    <manifest>
    <item id="first" href="first.xhtml" media-type="application/xhtml+xml"/>
    <item id="last" href="last.xhtml" media-type="application/xhtml+xml"/>
    <item id="extra" href="extra.xhtml" media-type="application/xhtml+xml"/>
    <item id="foreign" href="image.bmp" media-type="image/bmp" fallback="extra"/>
    <item id="chain" href="chain.bin" media-type="application/octet-stream" fallback="foreign"/>
    <item id="text" href="note.txt" media-type="text/plain" fallback="extra"/>
    <item id="unavailable" href="missing.bin" media-type="application/octet-stream"/>
    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
    </manifest><spine>{spine}</spine></package>'''
    nav='<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>Navigation</title></head><body><nav epub:type="toc"><ol><li><a href="first.xhtml">First</a></li><li><a href="last.xhtml">Last</a></li></ol></nav></body></html>'
    with ZipFile(path,"w") as z:
        z.writestr("mimetype","application/epub+zip",compress_type=ZIP_STORED)
        for name,value in {"META-INF/container.xml":CONTAINER,"OPS/book.opf":package,
           "OPS/first.xhtml":xhtml("FIRST71"),"OPS/extra.xhtml":xhtml("EXTRA72"),"OPS/last.xhtml":xhtml("LAST73"),
           "OPS/nav.xhtml":nav,"OPS/image.bmp":bmp,"OPS/chain.bin":b"invented","OPS/note.txt":"FOREIGN74","OPS/missing.bin":b"unavailable"}.items():
            z.writestr(name,value,compress_type=ZIP_DEFLATED)

def replay(pandoc):
    out=[]
    with tempfile.TemporaryDirectory() as d:
        for kind in ("direct","bitmap","chain","text","unavailable"):
            for order in ("middle","first"):
                p=Path(d)/"invented.epub";make(p,kind,order)
                plan=inspect(p)
                expected=[{"OPS/first.xhtml":"FIRST71","OPS/extra.xhtml":"EXTRA72","OPS/last.xhtml":"LAST73"}[r["selected"]] for r in plan["spine"] if r["selected"]]
                r=subprocess.run([pandoc,"-f","epub","-t","plain",str(p)],capture_output=True,text=True,timeout=20)
                markers=re.findall(r"(?:FIRST71|EXTRA72|LAST73|FOREIGN74)",r.stdout)
                out.append({"kind":kind,"order":order,"plan":plan,"expected_xhtml_markers":expected,
                            "actual_markers":markers,"exit":r.returncode,"matches_profile":plan["matched"] and r.returncode==0 and expected==markers})
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--pandoc",default="pandoc");a=p.parse_args()
    print(json.dumps(replay(a.pandoc),sort_keys=True,indent=2))
