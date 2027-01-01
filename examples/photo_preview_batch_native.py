"""Read-only local actual JPEG, PNG and WebP archive samples."""
import hashlib,json,tempfile,subprocess
from pathlib import Path
from PIL import Image
from examples.photo_preview_batch_receipt import assess

def replay():
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);src=root/"source.jpg";dark=root/"dark.png"
        im=Image.new("RGB",(32,32));im.putdata([(x*7,y*7,(x+y)*3) for y in range(32) for x in range(32)]);im.save(src)
        Image.new("RGB",(32,32)).save(dark)
        im.resize((16,16)).save(root/"preview.webp");(root/"wrong.jpg").write_bytes((root/"preview.webp").read_bytes())
        Image.new("RGB",(16,16)).save(root/"black.png")
        (root/"truncated.jpg").write_bytes(bytes.fromhex("89504e470d0a1a0a"))
        def row(i,source,preview,pin=None):
            return dict(id=i,source=source,preview=preview,source_sha256=pin or hashlib.sha256((root/source).read_bytes()).hexdigest())
        plan={"version":1,"pairs":[row(1,"source.jpg","preview.webp"),row(2,"source.jpg","wrong.jpg"),row(3,"source.jpg","black.png"),row(4,"source.jpg","missing.jpg"),row(5,"dark.png","preview.webp"),row(6,"source.jpg","truncated.jpg"),row(7,"source.jpg","preview.webp","0"*64)]}
        # Pair preview paths are unique by contract; alias a byte-identical file for separate cases.
        for i,old in [(5,"preview.webp"),(7,"preview.webp")]:
            n=f"copy{i}.webp";(root/n).write_bytes((root/old).read_bytes());plan["pairs"][i-1]["preview"]=n
        before={p.name:p.read_bytes() for p in root.iterdir()}
        r=assess(root,plan)
        assert [x["outcome"] for x in r["pairs"]]==["pass","review","review","unavailable","unavailable","unavailable","unavailable"],r
        assert [x["known_mismatch"] for x in r["pairs"]]==[False,True,True,False,False,True,False]
        assert before=={p.name:p.read_bytes() for p in root.iterdir()}
        return [{"id":x["id"],"outcome":x["outcome"],"known_mismatch":x["known_mismatch"],"source_pin_match":x["source_pin_match"],"source_header":x["source_header"]["status"],"preview_header":x["preview_header"]["status"],"signal":x["signal"]["outcome"]} for x in r["pairs"]]
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
