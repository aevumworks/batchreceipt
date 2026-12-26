"""Replay separate Whisper writer proposal; verify fresh-stage boundary of beta.2."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from examples.whisper_native_receipt_replay import APP_SHA256, FORMATS

WRITER_COMMIT = "5d2457f489b59058da3bf8498d6af37a11281630"


def fixture(label, fail=False):
    result = {"text": label, "segments": [{"start": 0.0, "end": .1, "text": label}],
              "language": "en"}
    if fail:
        result["intentional_json_failure"] = {"not JSON serializable"}
    return result


def writer(checkout):
    spec = importlib.util.spec_from_file_location("whisper_writer_only",
                                                 checkout/"whisper/utils.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def states(folder):
    rows = {}
    for name in FORMATS:
        path = folder/("sample."+name)
        if not path.exists():
            rows[name] = "missing"
            continue
        text = path.read_text(encoding="utf-8")
        old, new = "ATTEMPT_A" in text, "ATTEMPT_B" in text
        if old == new:
            raise AssertionError("expected exactly one generation label")
        if name == "json":
            json.loads(text)
        if name == "jsonl":
            for line in text.splitlines():
                json.loads(line)
        rows[name] = "A" if old else "B"
    return rows


def replay(checkout, app):
    checkout, app = checkout.resolve(), app.resolve()
    def git(*args):
        return subprocess.check_output(["git", "-C", str(checkout), *args],
                                       text=True, timeout=30).strip()
    if git("rev-parse", "HEAD") != WRITER_COMMIT or git("status", "--porcelain"):
        raise ValueError("expected exact clean Whisper writer PR checkout")
    if not app.is_file() or app.stat().st_size != 16980 or hashlib.sha256(app.read_bytes()).hexdigest() != APP_SHA256:
        raise ValueError("expected checksum-matching released beta.2")
    module = writer(checkout)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        reused, fresh = root/"reused", root/"fresh"
        reused.mkdir(); fresh.mkdir()
        write = module.get_writer("all", str(reused))
        write(fixture("ATTEMPT_A"), "sample.wav")
        first = {p.name: p.read_bytes() for p in reused.iterdir()}
        assert states(reused) == dict.fromkeys(FORMATS, "A")
        write(fixture("ATTEMPT_A"), "sample.wav")
        assert first == {p.name: p.read_bytes() for p in reused.iterdir()}
        # Real WriteJSON serialization is intentionally failed after four formats.
        for folder in (reused, fresh):
            try:
                module.get_writer("all", str(folder))(fixture("ATTEMPT_B", True), "sample.wav")
            except TypeError:
                pass
            else:
                raise AssertionError("expected intentional JSON encoding failure")
        observed = {"reused_failure": states(reused), "fresh_failure": states(fresh)}
        assert observed["reused_failure"] == dict(zip(FORMATS, ["B"]*4+["A"]*2))
        assert observed["fresh_failure"] == dict(zip(FORMATS, ["B"]*4+["missing"]*2))
        assert all((reused/("sample."+n)).read_bytes() == first["sample."+n]
                   for n in ("json","jsonl"))
        contract = root/"contract.json"
        contract.write_text(json.dumps({"version":1,"inputs":[{"id":"sample","artifacts":[
            {"path":"sample."+n,"kind":"json" if n=="json" else "file"} for n in FORMATS]}]}))
        marker=root/"producer-launched"
        before={p.name:p.read_bytes() for p in reused.iterdir()}
        p=subprocess.run([sys.executable,str(app),"--contract",str(contract),
                          "--stage",str(reused),"--",sys.executable,"-c",
                          "from pathlib import Path; import sys; Path(sys.argv[2]).write_text('launched')",
                          "{out}",str(marker)],capture_output=True,text=True,timeout=30)
        report=json.loads(p.stdout)
        assert p.returncode==2 and "preflight_error" in report and not marker.exists()
        assert before=={p.name:p.read_bytes() for p in reused.iterdir()}
        observed["released_beta2_existing_stage"]={"exit":p.returncode,"producer_launched":False,
                                                   "preserved_previous_files":True}
        observed["successful_same_generation_repeat_byte_identical"]=True
        return observed


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--whisper-checkout",type=Path,required=True)
    p.add_argument("--app",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(replay(a.whisper_checkout,a.app),indent=2))
