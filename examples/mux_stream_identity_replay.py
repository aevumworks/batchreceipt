"""Native MoviePy stream merge vs explicit FFmpeg map, using diagnostic fixtures."""
import json,os,subprocess,tempfile
from importlib.metadata import version
from pathlib import Path
from examples.mux_stream_identity_receipt import capture,review

def create(path,size,channels,color,frequency):
    subprocess.run(["ffmpeg","-v","error","-nostdin","-n","-f","lavfi","-i",
       f"color=c={color}:s={size}x{size}:r=2:d=1","-f","lavfi","-i",
       f"sine=frequency={frequency}:sample_rate=8000:duration=1",
       "-map","0:v:0","-map","1:a:0","-c:v","ffv1","-c:a","pcm_s16le","-ac",str(channels),str(path)],check=True,timeout=15)

def replay():
    import shutil
    os.environ["FFMPEG_BINARY"]=shutil.which("ffmpeg")
    from moviepy.video.io.ffmpeg_tools import ffmpeg_merge_video_audio
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        for i,(vsize,asize) in enumerate(((16,64),(64,16),(32,32))):
            for j,(vchannels,achannels) in enumerate(((2,1),(1,2),(1,1))):
                video=p/f"video-{i}-{j}.mkv";audio=p/f"audio-{i}-{j}.mkv"
                create(video,vsize,vchannels,"red",440)
                create(audio,asize,achannels,"blue",701)
                v,a=capture(video),capture(audio)
                for mode in ("native","explicit_map"):
                    out=p/f"{i}-{j}-{mode}.mkv"
                    if mode=="native":ffmpeg_merge_video_audio(video,audio,out,logger=None)
                    else:subprocess.run(["ffmpeg","-v","error","-nostdin","-n","-i",str(audio),"-i",str(video),
                         "-map","1:v:0","-map","0:a:0","-c","copy",str(out)],check=True,timeout=15)
                    got=capture(out);r=review(v["video"],a["audio"],got)
                    rows.append({"video_size":vsize,"other_video_size":asize,"other_audio_channels":vchannels,
                                 "audio_channels":achannels,"mode":mode,**r,
                                 "observed_video_width":got["video"]["width"],"observed_audio_channels":got["audio"]["channels"]})
    if not all(r["matched"] for r in rows if r["mode"]=="explicit_map"):raise AssertionError("explicit mapping control")
    return {"moviepy_distribution":version("moviepy"),"ffmpeg":subprocess.check_output(["ffmpeg","-version"],text=True).splitlines()[0],"cases":rows}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
