"""Real decoded stream CLI against a separately approved source identity."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from examples.mux_stream_identity_replay import create
from examples.mux_stream_identity_receipt import capture
def replay():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d);video=p/"video.mkv";audio=p/"audio.mkv";good=p/"good.mkv"
        create(video,32,1,"red",440);create(audio,32,1,"blue",701)
        v,a=capture(video),capture(audio)
        plan=json.dumps({"video":v["video"],"audio":a["audio"]},sort_keys=True).encode()
        approved=p/"approved.json";approved.write_bytes(plan);pin=hashlib.sha256(plan).hexdigest()
        subprocess.run(["ffmpeg","-v","error","-nostdin","-n","-i",str(audio),"-i",str(video),"-map","1:v:0","-map","0:a:0","-c","copy",str(good)],check=True,timeout=15)
        extra=p/"unexpected-audio.mkv";silent=p/"missing-audio.mkv"
        # Correct first two streams are insufficient if the delivered roster
        # contains an additional stream or omits a required stream.
        subprocess.run(["ffmpeg","-v","error","-nostdin","-n","-i",str(good),"-i",str(audio),
            "-map","0:v:0","-map","0:a:0","-map","1:a:0","-c","copy",str(extra)],check=True,timeout=15)
        subprocess.run(["ffmpeg","-v","error","-nostdin","-n","-i",str(good),
            "-map","0:v:0","-c","copy",str(silent)],check=True,timeout=15)
        rows=[]
        for name,path,key,limit,expected in (
            ("correct",good,pin,65536,0),("wrong_audio_same_shape",video,pin,65536,1),
            ("wrong_video_same_shape",audio,pin,65536,1),("stale_pin",good,"0"*64,65536,2),
            ("decode_budget",good,pin,512,2),("unexpected_audio",extra,pin,65536,2),("missing_audio",silent,pin,65536,2)):
            before=hashlib.sha256(path.read_bytes()).hexdigest()
            r=subprocess.run([sys.executable,"-S","-B","-m","examples.mux_stream_identity_receipt",str(path),"--approved",str(approved),
                "--require-plan-sha256",key,"--max-decoded-bytes",str(limit)],capture_output=True)
            assert r.returncode==expected,r.stderr
            assert hashlib.sha256(path.read_bytes()).hexdigest()==before and approved.read_bytes()==plan
            rows.append({"case":name,"exit":r.returncode})
    return {"decisions":rows}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
