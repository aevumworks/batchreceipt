"""Linux peak RSS for 16M-pixel opaque PNG signal analysis in fresh processes."""
import argparse
import io
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

from PIL import Image,ImageChops
from examples.preview_signal_receipt import signal

def baseline(raw):
    # Original whole-image implementation, for the admitted fixture modes.
    with Image.open(io.BytesIO(raw)) as im:
        if im.mode=="RGBA" and im.getchannel("A").getextrema()!=(255,255):
            raise ValueError("opaque images only")
        rgb=im.convert("RGB");r,g,b=rgb.split()
        hist=ImageChops.lighter(ImageChops.lighter(r,g),b).histogram()
        return {"dimensions":[im.width,im.height],"pixels":sum(hist),
                "above_32":sum(hist[33:]),"max_channel":max(i for i,v in enumerate(hist) if v)}

def worker(path,method):
    import resource
    raw=Path(path).read_bytes()
    start=time.perf_counter()
    result=(baseline if method=="baseline" else signal)(raw)
    return {"result":result,"ms":round((time.perf_counter()-start)*1000,3),
            "peak_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}

def benchmark(repeats):
    if sys.platform!="linux":raise ValueError("Linux ru_maxrss units required")
    out={}
    with tempfile.TemporaryDirectory() as d:
        for mode in ("L","RGB","RGBA"):
            path=Path(d,mode+".png")
            im=Image.new(mode,(4000,4000),{"L":0,"RGB":(0,0,0),"RGBA":(0,0,0,255)}[mode])
            im.paste({"L":170,"RGB":(40,160,20),"RGBA":(40,160,20,255)}[mode],(2000,0,4000,4000));im.save(path);del im
            observations={k:[] for k in ("baseline","bounded")}
            expected=None
            for i in range(repeats):
                for method in (("baseline","bounded") if i%2==0 else ("bounded","baseline")):
                    r=json.loads(subprocess.run([sys.executable,"-B","-m","examples.preview_signal_benchmark","--worker",method,str(path)],check=True,capture_output=True,text=True).stdout)
                    value=r.pop("result")
                    if expected is None:expected=value
                    if value!=expected:raise AssertionError((mode,method))
                    observations[method].append(r)
            out[mode]={"result":expected,**{k:{"median_ms":statistics.median(x["ms"] for x in v),"median_peak_KiB":statistics.median(x["peak_KiB"] for x in v),"runs":v} for k,v in observations.items()}}
    return {"scope":"invented opaque 4000x4000 PNG; fresh Linux child processes", "repeats":repeats,"modes":out}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--worker",nargs=2);p.add_argument("--repeats",type=int,default=5);a=p.parse_args()
    if not 1<=a.repeats<=20:p.error("1 to 20 repeats")
    print(json.dumps(worker(a.worker[1],a.worker[0]) if a.worker else benchmark(a.repeats),indent=2,sort_keys=True))
