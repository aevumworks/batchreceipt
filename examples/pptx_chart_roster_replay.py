"""Inspect every actual directly attached chart in small native PPTX presentations."""
import hashlib,io,json,tempfile,itertools
from pathlib import Path
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches
import pptx
from batchreceipt import pptx_chart_roster_review,pptx_chart_axis_review


def run():
    counts=dict(presentations=0,bindings=0,valid_charts=0,invalid_charts=0,axisless_charts=0,passed_presentations=0,first_chart_pass_but_roster_fail=0,object_binding_matches=0)
    for types in itertools.product(("LINE","COLUMN_CLUSTERED","PIE"),repeat=3):
        p=Presentation()
        slides=[p.slides.add_slide(p.slide_layouts[6]) for _ in range(2)]
        expected=[]
        for i,name in enumerate(types):
            slide=slides[0 if i<2 else 1]
            d=CategoryChartData();d.categories=["A","B"];d.add_series("S",[1,2])
            shape=slide.shapes.add_chart(getattr(XL_CHART_TYPE,name),Inches(1),Inches(1+i),Inches(4),Inches(2),d)
            expected.append((str(slide.slide_id),str(shape.chart.part.partname).lstrip("/")))
        buf=io.BytesIO();p.save(buf);raw=buf.getvalue();pin=hashlib.sha256(raw).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"native.pptx";path.write_bytes(raw)
            r=pptx_chart_roster_review(path,pin)
            actual=[(x["slide_id"],x["chart_part"]) for x in r["bindings"]]
            assert actual==expected
            counts["object_binding_matches"]+=1
            counts["presentations"]+=1;counts["bindings"]+=len(actual)
            for cp,review in r["chart_reviews"].items():
                assert review==pptx_chart_axis_review(path,cp,pin)
                key="axisless_charts" if not review["applicable"] else "valid_charts" if review["matches"] else "invalid_charts"
                counts[key]+=1
            counts["passed_presentations"]+=r["matches"]
            first=r["chart_reviews"][actual[0][1]]
            counts["first_chart_pass_but_roster_fail"]+=first["matches"] and not r["matches"]
            assert r["matches"]==("COLUMN_CLUSTERED" not in types)
            assert path.read_bytes()==raw
    return dict(pptx=pptx.__version__,counts=counts)
if __name__=="__main__":print(json.dumps(run(),sort_keys=True))
