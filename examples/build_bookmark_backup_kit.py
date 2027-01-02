"""Build the small fictional receipt demonstration; no server or dependencies."""
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

from examples.test_bookmark_backup_receipt import material, canonical

ROOT=Path(__file__).resolve().parents[1]


def zip_bytes(files):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,data in sorted(files.items()):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            info.create_system=3
            info.external_attr=0o100644<<16
            info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,data,compresslevel=9)
    return stream.getvalue()


def build():
    plan,files=material()
    raw=canonical(plan)
    metadata=(ROOT/"examples/bookmark-backup-metadata-observed.json").read_bytes()
    wrong=files.copy()
    names=list(wrong)
    wrong[names[0]],wrong[names[2]]=wrong[names[2]],wrong[names[0]]
    pin=hashlib.sha256(raw).hexdigest()
    tail=f" --plan-sha256 {pin}"
    cmd="python -I -S bookmark_backup_receipt.py approved.json metadata.zip"+tail
    readme=("# Bookmark backup receipt demo\n\n"
            "All data is fictional. The metadata ZIP mirrors the tagged Karakeep v0.36.0 export "
            "format, not an actual server backup. Originals are kept in a separate ZIP. "
            "Only the independently approved scope is tested, not all server contents. "
            "Python 3.10+, no dependency install, run from the extracted directory.\n\n"
            "1. Metadata correct but no original evidence (exit 1):\n\n"
            f"    {cmd}\n\n"
            "2. Metadata and all 16 approved original files match (exit 0):\n\n"
            f"    {cmd} --evidence-zip originals.zip\n\n"
            "3. Same number of files, two originals swapped (exit 1):\n\n"
            f"    {cmd} --evidence-zip swapped.zip\n\n"
            "For your own trusted backups, create a separate approved record/asset manifest before migration. "
            "This kit does not discover native server file ownership or validate an actual restore. "
            "No files are extracted by the verifier, and the input files are not modified.\n")
    return zip_bytes({"approved.json":raw,"metadata.zip":zip_bytes({"karakeep-backup-demo.json":metadata}),
                      "originals.zip":zip_bytes(files),"swapped.zip":zip_bytes(wrong),
                      "bookmark_backup_receipt.py":(ROOT/"examples/bookmark_backup_receipt.py").read_bytes(),
                      "README.md":readme.encode("utf-8"),"LICENSE":(ROOT/"LICENSE").read_bytes()})


if __name__=="__main__":
    output=Path(sys.argv[1])
    with output.open("xb") as f:
        f.write(build())
