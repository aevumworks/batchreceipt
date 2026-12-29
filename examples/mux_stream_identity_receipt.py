"""Compare independently approved decoded video/audio stream identities."""
import hashlib, json, subprocess

def capture(path):
    # Narrow local fixture contract: exactly one video + one audio, bounded
    # decoded fixture sizes. Production callers need their own decode budgets.
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(path)],timeout=15))
    streams=probe["streams"]
    if len(streams)!=2 or sorted(x["codec_type"] for x in streams)!=["audio","video"]:
        raise ValueError("exact one video and audio required")
    video=next(s for s in streams if s["codec_type"]=="video")
    audio=next(s for s in streams if s["codec_type"]=="audio")
    width,height=video["width"],video["height"]
    rate,channels=int(audio["sample_rate"]),audio["channels"]
    if not (1<=width<=256 and 1<=height<=256 and 1<=channels<=2 and 1<=rate<=48000):
        raise ValueError("small synthetic media only")
    def decode(selector,opts):
        raw=subprocess.check_output(["ffmpeg","-v","error","-nostdin","-i",str(path),"-map",selector,*opts,"-"],timeout=15)
        if not raw or len(raw)>4*1024*1024:raise ValueError("fixture decode size")
        return raw
    v=decode("0:v:0",["-fps_mode","passthrough","-pix_fmt","rgb24","-f","rawvideo"])
    a=decode("0:a:0",["-c:a","pcm_s16le","-f","s16le"])
    if len(v)%(width*height*3) or len(a)%(2*channels):raise ValueError("incomplete decoded unit")
    return {"video":{"width":width,"height":height,"frames":len(v)//(width*height*3),"sha256":hashlib.sha256(v).hexdigest()},
            "audio":{"rate":rate,"channels":channels,"samples":len(a)//(2*channels),"sha256":hashlib.sha256(a).hexdigest()}}

def review(approved_video,approved_audio,observed):
    video_ok=observed["video"]==approved_video
    audio_ok=observed["audio"]==approved_audio
    return {"matched":video_ok and audio_ok,"video_matches":video_ok,"audio_matches":audio_ok}
