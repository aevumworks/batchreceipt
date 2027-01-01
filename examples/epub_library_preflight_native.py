"""Mixed real EPUB imports: native writer and invented fallback books."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from examples.epub_spine_fallback_native import make
from examples.epub_library_preflight import inspect_books

def replay(pandoc):
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        paths=[]
        for nested in (False,True):
            p=root/("nested.epub" if nested else "clean.epub")
            text="# Fictional chapter\n\n"+("[Example^[Note.]](https://example.com)" if nested else "[Example](https://example.com)^[Note.]")
            subprocess.run([pandoc,"-f","markdown","-t","epub3","--metadata","title=Fictional book","-o",str(p)],input=text.encode(),check=True,capture_output=True)
            paths.append(p)
        for kind in ("direct","bitmap","chain","unavailable"):
            p=root/(kind+".epub");make(p,kind,"middle");paths.append(p)
        # One missing input doesn't hide valid earlier or later books.
        paths.insert(3,root/"missing.epub")
        report=inspect_books(paths)
        for r in report["books"]:
            r["file"]=Path(r["file"]).name
            r["has_sha256"]=r.pop("sha256") is not None
        return report
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--pandoc",default="pandoc")
    print(json.dumps(replay(p.parse_args().pandoc),sort_keys=True,indent=2))
