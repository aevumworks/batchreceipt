"""Deliver all original identities in the same seven invented source rosters."""
import io,json,tempfile
from pathlib import Path
from zipfile import ZipFile
from examples.name_transform_native import CASES
from examples.name_transform_archive import allocation,encode,verify,sha

def run():
    rows=[]
    with tempfile.TemporaryDirectory() as td:
        for i,(mode,label,files) in enumerate(CASES):
            root=Path(td)/str(i);root.mkdir()
            for path,text in files.items():
                p=root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(text.encode())
            raw=json.dumps(dict(transform=mode,files=[dict(path=p,sha256=sha(v.encode())) for p,v in files.items()]),ensure_ascii=False).encode()
            pin=sha(raw);mapping=allocation(raw,pin);data=encode(root,raw,pin)
            if not verify(data,raw,pin)['matched']:raise ValueError('archive receipt')
            with ZipFile(io.BytesIO(data)) as z:
                # Independent source text oracle, not candidate metadata.
                for m in mapping['files']:
                    if z.read('files/'+m['target'])!=files[m['source']].encode():
                        raise ValueError('original bytes not delivered')
                if len(z.namelist())!=len(files)+1:raise ValueError('unexpected archive roster')
            for p,v in files.items():
                if (root/p).read_bytes()!=v.encode():raise ValueError('source changed')
            rows.append(dict(mode=mode,case=label,files=len(files),delivered=len(mapping['files']),matched=True))
    return rows
if __name__=='__main__':print(json.dumps(run(),sort_keys=True))
