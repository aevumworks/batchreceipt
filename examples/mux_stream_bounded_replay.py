"""Actual larger decode/hash vs buffered baseline, and refusal controls."""
import subprocess,tempfile,tracemalloc,hashlib,json
from pathlib import Path
from examples.mux_stream_identity_receipt import capture,bounded_output

def replay():
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"diagnostic.mkv"
        subprocess.run(["ffmpeg","-v","error","-nostdin","-n","-f","lavfi","-i","color=c=red:s=256x256:r=30:d=6",
          "-f","lavfi","-i","sine=frequency=440:sample_rate=8000:duration=6","-c:v","ffv1","-c:a","pcm_s16le",str(path)],check=True,timeout=30)
        cmd=["ffmpeg","-v","error","-xerror","-nostdin","-i",str(path),"-map","0:v:0","-fps_mode","passthrough","-pix_fmt","rgb24","-f","rawvideo","-"]
        tracemalloc.start();raw=subprocess.check_output(cmd,timeout=30);base_peak=tracemalloc.get_traced_memory()[1]
        n=len(raw);sha=hashlib.sha256(raw).hexdigest();del raw;tracemalloc.stop()
        tracemalloc.start();r=bounded_output(cmd,64*1024*1024,30);stream_peak=tracemalloc.get_traced_memory()[1];tracemalloc.stop()
        full=capture(path)
        rejected=False
        try:capture(path,max_decoded_bytes=4*1024*1024)
        except ValueError as e:rejected="budget" in str(e)
        assert r["bytes"]==n and r["sha256"]==sha==full["video"]["sha256"] and rejected
        assert stream_peak<base_peak/10
        return {"ffmpeg":subprocess.check_output(["ffmpeg","-version"],text=True).splitlines()[0],
                "decoded_video_bytes":n,"decoded_frames":full["video"]["frames"],"stream_sha_matches":True,
                "smaller_budget_refused":rejected,"buffered_python_peak":base_peak,"streamed_python_peak":stream_peak}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
