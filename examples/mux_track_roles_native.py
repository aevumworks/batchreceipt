"""Real FFmpeg mux track readback using fictional diagnostic video, tone and captions."""
import json,subprocess,tempfile
from pathlib import Path
from examples.mux_track_roles_receipt import capture,review

def ff(*args):subprocess.run(["ffmpeg","-v","error","-y",*map(str,args)],check=True)
def create_source(d):
    src=d/"source.mkv"
    for name,t,text in [("en","00:00:00,000 --> 00:00:00,600","First label"),("ja","00:00:00,100 --> 00:00:00,700","Second label")]:
        (d/(name+".srt")).write_bytes(f"1\n{t}\n{text}\n\n".encode())
    ff("-f","lavfi","-i","color=c=blue:s=32x32:r=5:d=1","-f","lavfi","-i","sine=frequency=440:sample_rate=8000:duration=1","-f","lavfi","-i","sine=frequency=880:sample_rate=8000:duration=1","-i",d/"en.srt","-i",d/"ja.srt",
       "-map","0:v","-map","1:a","-map","2:a","-map","3:s","-map","4:s","-c:v","ffv1","-c:a","pcm_s16le","-c:s","srt",
       "-metadata:s:a:0","language=eng","-metadata:s:a:1","language=jpn","-metadata:s:a:0","title=Main","-metadata:s:a:1","title=Alternate",
       "-metadata:s:s:0","language=eng","-metadata:s:s:1","language=jpn","-metadata:s:s:0","title=English","-metadata:s:s:1","title=Japanese",
       "-disposition:a:0","default","-disposition:a:1","0","-disposition:s:0","0","-disposition:s:1","forced",src)
    return src

def run():
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);src=create_source(d)
        plan=capture(src);normal=["-map","0"];reverse=["-map","0:v","-map","0:a:1","-map","0:a:0","-map","0:s:1","-map","0:s:0"]
        clear=["-disposition:s:0","0","-disposition:s:1","forced"]
        rows=[]
        for name,mapping,extra,wanted in [
            ("bare",normal,[],None),("reverse-bare",reverse,[],None),
            ("explicit",normal,clear,True),("reverse-explicit",reverse,["-disposition:s:0","forced","-disposition:s:1","0"],True),
            ("wrong-language",normal,clear+["-metadata:s:a:0","language=jpn"],False),
            ("wrong-default",normal,clear+["-disposition:a:0","0","-disposition:a:1","default"],False),
            ("wrong-forced",normal,["-disposition:s:0","forced","-disposition:s:1","0"],False),
            ("wrong-title",normal,clear+["-metadata:s:s:0","title=Japanese"],False),
            ("missing",["-map","0:v","-map","0:a","-map","0:s:0"],["-disposition:s:0","0"],False)]:
            dest=d/(name+".mkv");ff("-i",src,*mapping,"-c","copy",*extra,dest)
            obs=capture(dest);r=review(plan,obs)
            if wanted is not None:assert r["accepted"]==wanted,(name,r)
            rows.append(dict(case=name, report=r,roles=[{k:v for k,v in x.items() if k in ("kind","language","title","default","forced")} for x in obs]))
        return dict(ffmpeg=subprocess.check_output(["ffmpeg","-version"],text=True).splitlines()[0],plan=plan,observations=rows)
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,separators=(",",":")))
