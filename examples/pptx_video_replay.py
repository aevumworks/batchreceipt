"""Native creation from four original, silent color fixtures."""
import io,json
from pathlib import Path
from zipfile import ZipFile
import xml.etree.ElementTree as ET
from examples.pptx_video_receipt import P,R,A,REL,tag,sha,review

FIX=Path(__file__).parent/'pptx-video-demo'

def approved():
    return [dict(slide_id=str(256+i),videos=[
        dict(name='Clip-'+str(j+1),media_sha256=sha((FIX/(color+'.mp4')).read_bytes()),
             poster_sha256=sha((FIX/(color+'.png')).read_bytes()),volume=80000)
        for j,color in enumerate(colors)])
        for i,colors in enumerate((('red','blue'),('blue','red')))]

def create():
    from pptx import Presentation
    from pptx.util import Inches
    prs=Presentation()
    for colors in (('red','blue'),('blue','red')):
        slide=prs.slides.add_slide(prs.slide_layouts[6])
        for j,color in enumerate(colors):
            shape=slide.shapes.add_movie(str(FIX/(color+'.mp4')),Inches(j+1),Inches(1),Inches(1),Inches(1),
                poster_frame_image=str(FIX/(color+'.png')),mime_type='video/mp4')
            shape.name='Clip-'+str(j+1)
    buf=io.BytesIO();prs.save(buf)
    return buf.getvalue()

def modify(raw,mode):
    buf=io.BytesIO()
    with ZipFile(io.BytesIO(raw)) as z, ZipFile(buf,'w') as out:
        for info in z.infolist():
            d=z.read(info)
            if info.filename=='ppt/slides/_rels/slide1.xml.rels' and mode in ('media_swap','poster_swap'):
                x=ET.fromstring(d)
                choices=(['../media/media1.mp4','../media/media2.mp4'] if mode=='media_swap' else
                         [r.get('Target') for r in x if r.get('Type')==R+'/image'])
                for n in x:
                    t=n.get('Target','')
                    if len(choices)==2 and t in choices:n.set('Target',choices[1-choices.index(t)])
                d=ET.tostring(x)
            if info.filename=='ppt/slides/slide1.xml' and mode in ('volume','missing_timing'):
                x=ET.fromstring(d);nodes=list(x.iter(tag(P,'cMediaNode')))
                if mode=='volume':nodes[0].set('vol','0')
                else:
                    for parent in x.iter():
                        for n in list(parent):
                            if n.tag==tag(P,'video'):
                                parent.remove(n);break
                        else:continue
                        break
                d=ET.tostring(x)
            out.writestr(info,d)
    return buf.getvalue()

def replay(raw):
    plan=json.dumps(approved(),sort_keys=True).encode()
    def inventory(data):
        with ZipFile(io.BytesIO(data)) as z:
            return {n:sha(z.read(n)) for n in z.namelist() if n.startswith('ppt/media/')}
    original=inventory(raw)
    rows={}
    for mode in ('correct','media_swap','poster_swap','volume','missing_timing'):
        candidate=raw if mode=='correct' else modify(raw,mode)
        if inventory(candidate)!=original:raise ValueError('media inventory changed in control')
        try:r=review(candidate,plan,sha(plan));rows[mode]=0 if r['matched'] else 1
        except (ValueError,KeyError):rows[mode]=2
    return rows

if __name__=='__main__':
    result=replay(create())
    if result!={'correct':0,'media_swap':1,'poster_swap':1,'volume':1,'missing_timing':2}:
        raise SystemExit(str(result))
    print(json.dumps(result,sort_keys=True))
