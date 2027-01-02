"""Replay real ExifTool reads of synthetic MWG XMP sidecars."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from examples.test_xmp_face_roster import fixture
from examples.xmp_face_roster import extract

def observe(exiftool):
    cmd=["perl",str(Path(exiftool).resolve())]
    version=subprocess.check_output(cmd+["-ver"],text=True).strip()
    rows=[]
    with tempfile.TemporaryDirectory() as directory:
        for i,names in enumerate((None,[],["A"],["B","A","A"],["港口"])):
            file=Path(directory)/f"{i}.xmp"
            data=fixture(names)
            file.write_bytes(data)
            def tags(options):
                result=json.loads(subprocess.check_output(cmd+["-j"]+options+[str(file)]))
                if len(result)!=1:
                    raise AssertionError("unexpected record")
                row=result[0]
                row.pop("SourceFile")
                return row
            flat=tags(["-RegionName","-RegionType"])
            structured=tags(["-struct","-RegionInfo"])
            expected={"state":"absent" if names is None else "present","names":sorted(names or [])}
            actual=extract(data)
            assert actual==expected and file.read_bytes()==data
            rows.append({"case":i,"expected":expected,"receipt":actual,"flat":flat,"structured":structured,"source_sha256":hashlib.sha256(data).hexdigest()})
    assert rows[0]["flat"]==rows[1]["flat"]=={}
    assert rows[0]["structured"]=={} and rows[1]["structured"]["RegionInfo"]["RegionList"]==""
    return {"exiftool":version,"rows":rows}

if __name__=="__main__":
    print(json.dumps(observe(sys.argv[1]),ensure_ascii=True,indent=2))
