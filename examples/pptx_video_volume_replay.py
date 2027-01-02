"""Exercise the volume-only adapter on actual native packages."""
import io,json
from zipfile import ZipFile
from examples.pptx_video_replay import create,approved
from examples.pptx_video_volume import rewrite
from examples.pptx_video_receipt import review,sha

def run():
    import pptx,PIL
    source=create()
    results=[]
    for values in ((0,80000,80000,80000),(80000,80000,1,100000),
                   (0,100000,25000,80000),(80000,)*4):
        plan=approved()
        for m,v in zip((m for s in plan for m in s['videos']),values):
            m['volume']=v
        b=json.dumps(plan,sort_keys=True).encode()
        out,summary=rewrite(source,sha(source),b,sha(b))
        if not review(out,b,sha(b))['matched']:
            raise ValueError('native final receipt')
        with ZipFile(io.BytesIO(source)) as a,ZipFile(io.BytesIO(out)) as z:
            if a.namelist()!=z.namelist():
                raise ValueError('inventory changed')
            changed=[n for n in a.namelist() if a.read(n)!=z.read(n)]
            expected=[f'ppt/slides/slide{i+1}.xml' for i in range(2) if any(v!=80000 for v in values[2*i:2*i+2])]
            if sorted(changed)!=expected or summary['changed_videos']!=sum(v!=80000 for v in values):
                raise ValueError('wrong declaration membership')
        again,noop=rewrite(out,sha(out),b,sha(b))
        if again!=out or noop['changed_videos']!=0:
            raise ValueError('non-idempotent')
        results.append(dict(changed_members=changed,**summary))
    return dict(pptx=pptx.__version__,pillow=PIL.__version__,cases=results)

if __name__=='__main__':print(json.dumps(run(),sort_keys=True))
