"""Native producer replay: consistent local coordinates versus mixed origins."""
from io import BytesIO
import json
from examples.pptx_freeform_receipt import review

def run():
    import pptx
    from pptx import Presentation
    from pptx.util import Emu
    rows=[]
    for fixture,pts in enumerate((
        [(2,5),(7,5),(6,11),(3,11)],
        [(-3,1),(5,0),(1,8)],
        [(1,1),(2,1),(3,3),(0,3)],
        [(4,9),(2,7),(0,9),(4,12)],
    )):
        for closed in (False,True):
            for mode in ("absolute","local","mixed"):
                p=Presentation();s=p.slides.add_slide(p.slide_layouts[6])
                ox,oy=1234567,765432
                sx,sy=5001,10003
                expected=[[ox+x*sx,oy+y*sy] for x,y in pts]
                if mode=="absolute":
                    b=s.shapes.build_freeform(*expected[0]);b.add_line_segments(expected[1:],close=closed);sh=b.convert_to_shape()
                elif mode=="local":
                    b=s.shapes.build_freeform(*pts[0],scale=(sx,sy));b.add_line_segments(pts[1:],close=closed);sh=b.convert_to_shape(Emu(ox),Emu(oy))
                else:
                    b=s.shapes.build_freeform(*pts[0],scale=(sx,sy));b.add_line_segments([(x-pts[0][0],y-pts[0][1]) for x,y in pts[1:]],close=closed);sh=b.convert_to_shape(Emu(ox),Emu(oy))
                out=BytesIO();p.save(out)
                result=review(out.getvalue(),{"slide_part":"ppt/slides/slide1.xml","shape_id":sh.shape_id,"vertices":expected,"closed":closed})
                assert result["matched"]==(mode!="mixed"),(fixture,mode,result)
                rows.append(dict(fixture=fixture,closed=closed,mode=mode,**result))
    return {"pptx":pptx.__version__,"rows":rows}
if __name__=="__main__":print(json.dumps(run(),indent=2,sort_keys=True))
