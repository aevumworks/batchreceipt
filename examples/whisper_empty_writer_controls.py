"""Actual pinned Whisper format writers and valid-empty records, without importing the model."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from whisper_native_receipt_replay import checkouts, FORMATS

PRODUCER = """
import importlib.util
from pathlib import Path
import sys
sys.dont_write_bytecode=True
source, stage = sys.argv[1:]
spec=importlib.util.spec_from_file_location("whisper_pinned_utils",str(Path(source)/"whisper"/"utils.py"))
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
writer=module.get_writer("all",stage)
writer({"text":"fixture","segments":[{"start":0.0,"end":0.1,"text":"fixture"}],"language":"en"},"good.wav")
writer({"text":"","segments":[],"language":"en"},"silent.wav")
"""


def replay(whisper,app):
    whisper,app=whisper.resolve(),app.resolve()
    checkouts(whisper,app)
    observed={}
    with TemporaryDirectory() as tmp:
        root=Path(tmp);producer=root/"produce.py";producer.write_text(PRODUCER,encoding="utf-8")
        for policy in ("declared_files","known_jsonl_counts","default_jsonl","require_nonempty"):
            entries=[]
            for name in ("good","silent"):
                artifacts=[]
                for fmt in FORMATS:
                    a={"path":f"{name}.{fmt}","kind":"json" if fmt=="json" else "file"}
                    if fmt=="jsonl" and policy in ("known_jsonl_counts","default_jsonl"):
                        a["kind"]="jsonl"
                        if policy=="known_jsonl_counts":a["expected_rows"]=1 if name=="good" else 0
                    if policy=="require_nonempty" and fmt!="json":a["kind"]="nonempty"
                    artifacts.append(a)
                entries.append({"id":name,"artifacts":artifacts})
            contract=root/(policy+".json")
            contract.write_text(json.dumps({"version":1,"inputs":entries}),encoding="utf-8")
            stage=root/(policy+"-stage")
            proc=subprocess.run([sys.executable,str(app),"--contract",str(contract),"--stage",str(stage),
                "--",sys.executable,"-B",str(producer),str(whisper),"{out}"],capture_output=True,timeout=30)
            r=json.loads(proc.stdout)
            if r["producer_exit"]!=0:raise AssertionError("writer adapter did not complete")
            states={item["id"]:[a["status"] for a in item["artifacts"]] for item in r["inputs"]}
            if states["good"]!=["ok"]*6:raise AssertionError("nonempty control failed")
            expected={"declared_files":["ok"]*6,"known_jsonl_counts":["ok"]*6,
                      "default_jsonl":["ok"]*5+["empty"],
                      "require_nonempty":["empty","ok","empty","ok","ok","empty"]}[policy]
            if states["silent"]!=expected:raise AssertionError((policy,states))
            wanted=0 if expected==["ok"]*6 else 1
            if proc.returncode!=wanted or r["retry_candidates"]!=(["silent"] if wanted else []):
                raise AssertionError("unexpected receipt outcome")
            sizes={fmt:(stage/f"silent.{fmt}").stat().st_size for fmt in FORMATS}
            if any(sizes[fmt]!=0 for fmt in ("txt","srt","jsonl")):raise AssertionError("expected valid empty artifacts")
            observed[policy]={"producer_exit":0,"receipt_exit":proc.returncode,"retry_candidates":r["retry_candidates"],
                              "silent_artifact_status":states["silent"],"silent_artifact_bytes":sizes}
    checkouts(whisper,app)
    return observed


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--whisper-checkout",type=Path,required=True)
    p.add_argument("--app",type=Path,required=True)
    a=p.parse_args();print(json.dumps(replay(a.whisper_checkout,a.app),indent=2))
