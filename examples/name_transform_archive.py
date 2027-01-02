"""Preserve explicitly named file and parent identities in a new normalized ZIP."""
import argparse
from collections import defaultdict
import io,json,os,stat,tempfile
from pathlib import Path
from zipfile import ZipFile,ZipInfo,BadZipFile
from examples.name_transform_preflight import preflight,sha,bounded,ancestors

MAX_BYTES=16*1024*1024
ZIP_LIMIT=32*1024*1024


def allocation(raw,pin):
    p=preflight(raw,pin) # exact transform and source roster validation
    files={m['source']:m for m in p['mapping']}
    dirs={d for name in files for d in ancestors(name)}
    children=defaultdict(list)
    for name in sorted(files.keys()|dirs):
        if any(ord(c)<32 or c==':' for c in name):raise ValueError('unsupported portable segment')
        parent,_,base=name.rpartition('/')
        children[parent].append(name)
    # The preflight's full paths provide the independently transformed
    # basename of each original file and implied directory.
    transform={}
    for m in files.values():
        sources=ancestors(m['source'])+[m['source']]
        targets=ancestors(m['target'])+[m['target']]
        for a,b in zip(sources,targets):
            basename=b.rsplit('/',1)[-1]
            if a in transform and transform[a]!=basename:raise ValueError('inconsistent implied directory')
            transform[a]=basename
    mapped={'':''}
    for parent in sorted(children,key=lambda p:(p.count('/')+bool(p),p)):
        groups=defaultdict(list)
        for child in children[parent]:groups[transform[child]].append(child)
        reserved=set(groups)
        for base,orig in sorted(groups.items()):
            for s in sorted(orig):
                target=base
                if len(orig)>1:
                    digest=sha(s.encode('utf8'))
                    if s in files and '.' in base[1:]:
                        stem,ext=base.rsplit('.',1);ext='.'+ext
                    else:stem,ext=base,''
                    for n in range(12,65,4):
                        candidate=stem+'~'+digest[:n]+ext
                        if candidate not in reserved:
                            target=candidate;reserved.add(candidate);break
                    else:raise ValueError('collision suffix namespace exhausted')
                if len(target.encode('utf8'))>255:raise ValueError('target component exceeds byte budget')
                mapped[s]='/'.join(filter(None,[mapped[parent],target]))
    if len(set(mapped.values()))!=len(mapped):raise ValueError('non-bijective allocation')
    return dict(source_plan_sha256=pin,files=[dict(source=s,target=mapped[s],sha256=m['sha256']) for s,m in sorted(files.items())],
                directories=[dict(source=s,target=mapped[s]) for s in sorted(dirs)])


def exact_manifest(mapping):
    return json.dumps(mapping,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf8')


def verify(data,raw,pin):
    m=allocation(raw,pin)
    if len(data)>ZIP_LIMIT:raise ValueError('ZIP byte budget')
    with ZipFile(io.BytesIO(data)) as z:
        infos=z.infolist()
        if len(infos)>10001 or len(set(z.namelist()))!=len(infos) or sum(i.file_size for i in infos)>ZIP_LIMIT:
            raise ValueError('ZIP inventory budget')
        expected=['mapping.json',*['files/'+r['target'] for r in m['files']]]
        if z.namelist()!=expected:return dict(matched=False,reason='member roster')
        if z.read('mapping.json')!=exact_manifest(m):return dict(matched=False,reason='mapping bytes')
        changed=[r['source'] for r in m['files'] if sha(z.read('files/'+r['target']))!=r['sha256']]
    return dict(matched=not changed,files=len(m['files']),changed=changed)


def read_source(rootfd,name,budget):
    # Explicit POSIX path traversal only, no enumeration or following links.
    if os.open not in os.supports_dir_fd or not hasattr(os,'O_NOFOLLOW'):raise ValueError('POSIX no-follow source adapter required')
    fd=os.dup(rootfd)
    try:
        pieces=name.split('/')
        for p in pieces[:-1]:
            new=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd);fd=new
        leaf=os.open(pieces[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
        with os.fdopen(leaf,'rb') as stream:
            st=os.fstat(stream.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_size>budget:raise ValueError('regular source file and byte budget required')
            data=stream.read(budget+1)
            if len(data)>budget:raise ValueError('source byte budget')
        return data
    finally:os.close(fd)


def encode(root,raw,pin):
    m=allocation(raw,pin);out=io.BytesIO();remaining=MAX_BYTES
    if not hasattr(os,'O_NOFOLLOW') or not hasattr(os,'O_DIRECTORY'):raise ValueError('POSIX source adapter required')
    rootfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        with ZipFile(out,'w') as z:
            z.writestr(ZipInfo('mapping.json'),exact_manifest(m))
            for r in m['files']:
                data=read_source(rootfd,r['source'],remaining);remaining-=len(data)
                if sha(data)!=r['sha256']:raise ValueError('approved source bytes differ')
                z.writestr(ZipInfo('files/'+r['target']),data)
    finally:os.close(rootfd)
    data=out.getvalue()
    if not verify(data,raw,pin)['matched']:raise ValueError('archive receipt failed')
    return data


def publish(path,raw):
    path=Path(path);fd,name=tempfile.mkstemp(dir=path.parent,prefix='.name-archive-')
    temp=Path(name)
    try:
        with os.fdopen(fd,'wb') as f:f.write(raw)
        if temp.read_bytes()!=raw:raise ValueError('staged bytes differ')
        os.link(temp,path)
    finally:temp.unlink(missing_ok=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('plan');p.add_argument('--require-plan-sha256',required=True)
    s=p.add_subparsers(dest='mode',required=True);s.add_parser('preview')
    e=s.add_parser('export');e.add_argument('root');e.add_argument('--out',required=True)
    v=s.add_parser('review');v.add_argument('zip')
    a=p.parse_args()
    try:
        raw=bounded(a.plan);pin=a.require_plan_sha256
        if a.mode=='preview':print(json.dumps(allocation(raw,pin),ensure_ascii=False,sort_keys=True));return 0
        if a.mode=='export':
            data=encode(Path(a.root),raw,pin);publish(a.out,data);r=verify(data,raw,pin);r['output_sha256']=sha(data)
        else:
            with Path(a.zip).open('rb') as f:data=f.read(ZIP_LIMIT+1)
            r=verify(data,raw,pin)
    except (OSError,ValueError,TypeError,KeyError,RecursionError,BadZipFile,RuntimeError):
        p.exit(2,'archive unavailable; no existing output replaced\n')
    print(json.dumps(r,ensure_ascii=False,sort_keys=True));return int(not r['matched'])
if __name__=='__main__':raise SystemExit(main())
