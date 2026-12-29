"""Inspect TIFF container, main IFD roster and explicit compression without decoding pixels."""
import argparse
import json
import os
from pathlib import Path
import stat
import struct

MAX_PAGES=1024
MAX_ENTRIES=4096

def inspect(stream, size):
    def read_at(offset, length):
        if offset < 0 or length < 0 or offset+length > size:
            raise ValueError("TIFF extent outside file")
        stream.seek(offset)
        raw=stream.read(length)
        if len(raw)!=length:raise ValueError("short TIFF read")
        return raw
    header=read_at(0,8)
    if header[:2] not in (b"II",b"MM"):raise ValueError("byte order")
    endian="<" if header[:2]==b"II" else ">"
    def unpack(fmt,offset):
        return struct.unpack(endian+fmt, read_at(offset,struct.calcsize(endian+fmt)))
    version=struct.unpack_from(endian+"H",header,2)[0]
    if version==42:
        kind,countfmt,offsetfmt,size_count,size_entry,size_offset,min_offset="classic","H","I",2,12,4,8
        pos=unpack("I",4)[0]
    elif version==43:
        if unpack("HH",4)!=(8,0):raise ValueError("BigTIFF offset header")
        kind,countfmt,offsetfmt,size_count,size_entry,size_offset,min_offset="bigtiff","Q","Q",8,20,8,16
        pos=unpack("Q",8)[0]
    else:raise ValueError("TIFF version")
    pages=[];seen=set()
    if not pos:raise ValueError("empty TIFF IFD chain")
    while pos:
        if pos < min_offset or pos%2 or pos in seen or len(seen)>=MAX_PAGES:
            raise ValueError("IFD chain bounds")
        seen.add(pos)
        count=unpack(countfmt,pos)[0]
        if not 1<=count<=MAX_ENTRIES:raise ValueError("IFD entry count")
        end=pos+size_count+count*size_entry
        following=unpack(offsetfmt,end)[0]
        compression=None
        for i in range(count):
            start=pos+size_count+i*size_entry
            tag,typ=unpack("HH",start)
            if tag!=259:continue
            if compression is not None or typ!=3 or unpack(offsetfmt,start+4)[0]!=1:
                raise ValueError("ambiguous compression tag")
            compression=unpack("H",start+4+size_offset)[0]
            if compression<1:raise ValueError("invalid compression code")
        if compression is None:raise ValueError("explicit compression required")
        pages.append(compression)
        pos=following
    return {"container":kind,"page_compression":pages}

def review(stream,size,container,compressions):
    if container not in ("classic","bigtiff") or not 1<=len(compressions)<=MAX_PAGES or any(
        type(x) is not int or not 1<=x<=65535 for x in compressions):
        raise ValueError("explicit container and ordered compression codes required")
    observed=inspect(stream,size)
    return {"matched":observed=={"container":container,"page_compression":compressions},
            "expected_container":container,"expected_page_compression":compressions,
            "observed":observed,"pixel_integrity_checked":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("path",type=Path)
    p.add_argument("--container",choices=("classic","bigtiff"),required=True)
    p.add_argument("--compression",type=int,action="append",required=True,
                   help="repeat exact TIFF compression tag code for each ordered main page")
    a=p.parse_args()
    try:
        with a.path.open("rb") as f:
            before=os.fstat(f.fileno())
            if not stat.S_ISREG(before.st_mode):raise ValueError("regular file required")
            report=review(f,before.st_size,a.container,a.compression)
            after=os.fstat(f.fileno())
            if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
                raise ValueError("source changed during check")
    except (ValueError,OSError,struct.error,OverflowError):
        p.exit(2,"TIFF container evidence unavailable\n")
    print(json.dumps(report,sort_keys=True));return int(not report["matched"])

if __name__=="__main__":raise SystemExit(main())
