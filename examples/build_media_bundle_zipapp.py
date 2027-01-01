"""Reproducible stored ZIP app from exact repository module and license bytes."""
import argparse,io,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MODULES=("episode_name_preflight.py","episode_bundle_preflight.py","media_bundle_cli.py")

def build():
    files={"__main__.py":b"from examples.media_bundle_cli import main\nraise SystemExit(main())\n",
           "examples/__init__.py":b"", "LICENSE":(ROOT/"LICENSE").read_bytes()}
    for name in MODULES:files["examples/"+name]=(ROOT/"examples"/name).read_bytes()
    # Source checkout on Windows may use CRLF. Protected source attributes
    # ensure the selected module and license bytes are reproducible.
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_STORED) as z:
        for name,raw in sorted(files.items()):
            entry=zipfile.ZipInfo(name,(1980,1,1,0,0,0));entry.create_system=3
            entry.external_attr=0o100644<<16
            z.writestr(entry,raw)
    return stream.getvalue()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("output",type=Path);a=p.parse_args()
    with a.output.open("xb") as f:f.write(build())
if __name__=="__main__":main()
