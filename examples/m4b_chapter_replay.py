"""Native chapter metadata round trip, using six seconds of synthetic silence."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from examples.m4b_chapter_receipt import review,actual
ROOT=Path(__file__).resolve().parents[1]
PLAN=[{"title":"Opening","start_us":0,"end_us":1250000},
      {"title":"第二章","start_us":1250000,"end_us":3750000},
      {"title":"Ending","start_us":3750000,"end_us":6000000}]
def run(args):return subprocess.run(args,capture_output=True,check=True,timeout=25).stdout
def ff(*args):return run(["ffmpeg","-hide_banner","-loglevel","error",*map(str,args)])
def replay():
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);raw=root/"raw.m4a"
        ff("-f","lavfi","-i","anullsrc=r=48000:cl=mono","-t","6","-c:a","aac",raw)
        def pcm(p):return hashlib.sha256(ff("-i",p,"-map","0:a:0","-c:a","pcm_s16le","-f","s16le","-")).hexdigest()
        basepcm=pcm(raw);approved=root/"approved.json";approved.write_text(json.dumps(PLAN,ensure_ascii=True),encoding="utf-8");pin=hashlib.sha256(approved.read_bytes()).hexdigest()
        changed=[dict(x) for x in PLAN];changed[0]["end_us"]=1500000;changed[1]["start_us"]=1500000
        renamed=[dict(x) for x in PLAN];renamed[1]["title"]="Wrong"
        swapped=[dict(x) for x in PLAN];swapped[0]["title"],swapped[2]["title"]=swapped[2]["title"],swapped[0]["title"]
        subms=[dict(x) for x in PLAN];subms[0]["end_us"]=1250123;subms[1]["start_us"]=1250123
        cases=[]
        for label,chapters,want in (("exact",PLAN,0),("dropped",[],1),("shifted",changed,1),("renamed",renamed,1),("swapped-titles",swapped,1),("submillisecond",subms,1)):
            p=root/(label+".m4b")
            approved.write_text(json.dumps(subms if label=="submillisecond" else PLAN,ensure_ascii=True),encoding="utf-8")
            pin=hashlib.sha256(approved.read_bytes()).hexdigest()
            if chapters:
                f=root/(label+".ffmeta")
                f.write_text(";FFMETADATA1\n"+"".join(f"[CHAPTER]\nTIMEBASE=1/1000000\nSTART={c['start_us']}\nEND={c['end_us']}\ntitle={c['title']}\n" for c in chapters),encoding="utf-8")
                ff("-i",raw,"-i",f,"-map","0:a","-map_chapters","1","-c:a","copy",p)
            else:ff("-i",raw,"-map","0:a","-map_chapters","-1","-c:a","copy",p)
            native=json.loads(run(["ffprobe","-v","error","-show_chapters","-of","json",str(p)]))
            result=review(subms if label=="submillisecond" else PLAN,native)
            before=hashlib.sha256(p.read_bytes()).hexdigest()
            r=subprocess.run([sys.executable,"-S","-B","-m","examples.m4b_chapter_receipt",str(approved),str(p),"--require-approved-sha256",pin],cwd=ROOT,capture_output=True,check=False,timeout=25)
            assert r.returncode==want and json.loads(r.stdout)==result
            assert before==hashlib.sha256(p.read_bytes()).hexdigest() and pcm(p)==basepcm
            cases.append({"case":label,"exit":want,"audio_pcm_equal":True,**result,
                          "observed_ranges_seconds":[[str(start),str(end)] for _,start,end in actual(native)]})
            assert pin==hashlib.sha256(approved.read_bytes()).hexdigest()
        bad=subprocess.run([sys.executable,"-S","-B","-m","examples.m4b_chapter_receipt",str(approved),str(p),"--require-approved-sha256","0"*64],cwd=ROOT,capture_output=True,check=False,timeout=25)
        assert bad.returncode==2 and json.loads(bad.stdout)["status"]=="unavailable"
    return {"cases":cases,"wrong_pin_exit":2,"inputs_unchanged":True,"ffmpeg":run(["ffmpeg","-version"]).decode().splitlines()[0]}
if __name__=="__main__":print(json.dumps(replay(),ensure_ascii=True,sort_keys=True,indent=2))
