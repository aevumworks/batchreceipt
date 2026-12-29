"""Compare selected TIFF metadata per page; classic TIFF, no pixel decoding."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

MAX_BYTES=32*1024*1024
MAX_PAGES=256
FIELDS={"make":(None,271),"datetime_original":(34665,36867),"gps_date":(34853,29)}


def sha(data):
    return hashlib.sha256(data).hexdigest()


class TIFF:
    def __init__(self, data):
        self.data=data
        if len(data)>MAX_BYTES or data[:2] not in (b"II",b"MM"):
            raise ValueError("classic TIFF byte order/size")
        self.endian="<" if data[:2]==b"II" else ">"
        if self.unpack("H",2)[0]!=42:
            raise ValueError("classic TIFF only")
        self.root=self.unpack("I",4)[0]
        if self.root<8:
            raise ValueError("missing root IFD")

    def unpack(self, fmt, pos):
        size=struct.calcsize(self.endian+fmt)
        if pos<0 or pos+size>len(self.data):
            raise ValueError("IFD extent")
        return struct.unpack_from(self.endian+fmt,self.data,pos)

    def ifd(self,pos):
        if pos<8 or pos%2:
            raise ValueError("IFD offset")
        count=self.unpack("H",pos)[0]
        if count>4096:
            raise ValueError("IFD entry budget")
        end=pos+2+count*12
        next_ifd=self.unpack("I",end)[0]
        tags={}
        for offset in range(pos+2,end,12):
            number,typ,n,value=self.unpack("HHII",offset)
            if number in tags:
                raise ValueError("duplicate TIFF tag")
            tags[number]=(typ,n,value,offset+8)
        return tags,next_ifd

    def text(self,tags,tag):
        if tag not in tags:
            return ("absent",None)
        typ,n,v,field=tags[tag]
        if typ!=2 or not 1<=n<=4096:
            raise ValueError("unsupported selected ASCII tag")
        pos=field if n<=4 else v
        if pos<8 or pos+n>len(self.data):
            raise ValueError("ASCII extent")
        raw=self.data[pos:pos+n]
        if raw[-1:]!=b"\0" or b"\0" in raw[:-1]:
            raise ValueError("ASCII terminator")
        raw[:-1].decode("ascii")
        return ("present",sha(raw[:-1]))

    def selected(self,tags,parent,tag):
        try:
            if parent is not None:
                if parent not in tags:
                    return ("absent",None)
                typ,n,v,_=tags[parent]
                if typ!=4 or n!=1:
                    raise ValueError("IFD pointer type")
                tags,following=self.ifd(v)
                if following:
                    raise ValueError("unsupported child IFD chain")
            return self.text(tags,tag)
        except (ValueError,UnicodeError):
            return ("invalid",None)

    def pages(self):
        out=[]
        seen=set()
        pos=self.root
        while pos:
            if pos in seen or len(out)>=MAX_PAGES:
                raise ValueError("page traversal bounds")
            seen.add(pos)
            tags,following=self.ifd(pos)
            out.append({key:self.selected(tags,parent,tag) for key,(parent,tag) in FIELDS.items()})
            pos=following
        return out


    def shared_nested_storage(self):
        """Report exact-address reuse across different main-page ordinals.

        Sharing is not intrinsically malformed TIFF. This is an optional
        independent-storage contract for selected *present* nested tags.
        """
        slots={}
        pos=self.root
        for page,fields in enumerate(self.pages(),1):
            tags,following=self.ifd(pos)
            for field,(parent,tag) in FIELDS.items():
                if parent is None or fields[field][0]!="present":
                    continue
                _,_,child,_=tags[parent]
                nested,_=self.ifd(child)
                _,n,value,inline=nested[tag]
                for kind,offset in (("child_ifd",child),("ascii_value",inline if n<=4 else value)):
                    slots.setdefault((kind,offset),[]).append({"page":page,"field":field})
            pos=following
        return [{"kind":kind,"owners":owners}
                for (kind,_),owners in sorted(slots.items())
                if len({owner["page"] for owner in owners})>1]


def review(approved, delivered, pin, *, require_independent_nested_storage=False):
    if sha(approved)!=pin:
        raise ValueError("approved source digest")
    source,target=TIFF(approved),TIFF(delivered)
    a,b=source.pages(),target.pages()
    if any(value[0]=="invalid" for page in a for value in page.values()):
        raise ValueError("invalid approved metadata")
    if not any(value[0]=="present" for page in a for value in page.values()):
        raise ValueError("no selected metadata in approved source")
    differences=[]
    for i,(before,after) in enumerate(zip(a,b)):
        for field in FIELDS:
            if before[field]!=after[field] or after[field][0]=="invalid":
                differences.append({"page":i+1,"field":field,"observed_status":after[field][0]})
    conflicts=[]
    if require_independent_nested_storage:
        if sum(any(page[k][0]=="present" for k,(parent,_) in FIELDS.items() if parent is not None)
               for page in a)<2:
            raise ValueError("independence requires selected nested fields on at least two approved pages")
        if source.shared_nested_storage():
            raise ValueError("approved source shares selected nested storage")
        conflicts=target.shared_nested_storage()
    result={"matched":len(a)==len(b) and not differences and not conflicts,
            "approved_sha256":pin,"delivered_sha256":sha(delivered),
            "approved_pages":len(a),"delivered_pages":len(b),"different_fields":differences}
    if require_independent_nested_storage:
        result["shared_nested_storage"]=conflicts
    return result


def read(path):
    with path.open("rb") as f:
        return f.read(MAX_BYTES+1)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--require-approved-sha256",required=True)
    p.add_argument("--require-independent-nested-storage",action="store_true")
    args=p.parse_args()
    try:
        r=review(read(args.approved),read(args.delivered),args.require_approved_sha256,
                 require_independent_nested_storage=args.require_independent_nested_storage)
    except (ValueError,OSError,UnicodeError,struct.error):
        p.exit(2,"TIFF metadata evidence unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return int(not r["matched"])


if __name__=="__main__":
    raise SystemExit(main())
