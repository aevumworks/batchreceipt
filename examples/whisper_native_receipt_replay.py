"""Exercise the released portable receipt and native Whisper CLI, with a stub model."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import wave

WHISPER_COMMIT = "c0c781076ad170450a1808fcd8e909c7913d5ccb"
APP_SHA256 = "562cdc809b301d18117318ab93852fb2e5dc09f52203477103790c5a297d3971"
FORMATS = ("txt", "vtt", "srt", "tsv", "json", "jsonl")

# This fixed temporary adapter replaces model inference only. Whisper's
# native CLI, decoder and writers are imported and exercised normally.
PRODUCER = """
import importlib
from pathlib import Path
import sys
checkout, stage, *paths = sys.argv[1:]
sys.path.insert(0, checkout)
import whisper
from whisper.audio import load_audio
cli = importlib.import_module("whisper.transcribe")
if any(Path(path).stem == "partial" for path in paths):
    (Path(stage) / "partial.json").mkdir()
def transcribe(model, path, **kwargs):
    if load_audio(path).shape != (1600,):
        raise ValueError("unexpected synthetic audio length")
    return {"text":"decoded","segments":[{"start":0.0,"end":0.1,"text":"decoded"}],"language":"en"}
whisper.load_model = lambda *args, **kwargs: object()
cli.transcribe = transcribe
sys.argv = ["whisper", *paths, "-o", stage, "-f", "all", "--device", "cpu"]
cli.cli()
"""


def checkouts(whisper, app):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(whisper), *args],
                                       text=True, timeout=30).strip()
    if git("rev-parse", "HEAD") != WHISPER_COMMIT or git("status", "--porcelain"):
        raise ValueError("expected the exact clean Whisper PR checkout")
    if not app.is_file() or app.stat().st_size != 16980:
        raise ValueError("expected the beta.2 portable release")
    if hashlib.sha256(app.read_bytes()).hexdigest() != APP_SHA256:
        raise ValueError("portable release checksum mismatch")


def replay(whisper, app):
    whisper, app = whisper.resolve(), app.resolve()
    checkouts(whisper, app)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        script = root / "producer.py"
        script.write_text(PRODUCER, encoding="utf-8")
        inputs = {}
        for name in ("good", "partial"):
            wav = root / f"{name}.wav"
            with wave.open(str(wav), "wb") as f:
                f.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                f.writeframes(bytes(3200))
            inputs[name] = str(wav)
        cases = [
            (("good",), 0, 0, []),
            (("partial",), 1, 1, ["partial"]),
            (("partial", "good"), 0, 1, ["partial"]),
            (("good", "partial"), 0, 1, ["partial"]),
        ]
        observed = []
        for i, (names, producer_exit, receipt_exit, retry) in enumerate(cases):
            plan, contract = root / f"plan-{i}.csv", root / f"plan-{i}.json"
            with plan.open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(("input_id", "path", "kind"))
                for name in names:
                    for extension in FORMATS:
                        w.writerow((name, f"{name}.{extension}", "json" if extension == "json" else "file"))
            subprocess.run([sys.executable, str(app), "--compile-contract", str(plan),
                            "--out", str(contract)], check=True, capture_output=True, timeout=30)
            stage = root / f"stage-{i}"
            proc = subprocess.run([sys.executable, str(app), "--contract", str(contract),
                                   "--stage", str(stage), "--", sys.executable, str(script),
                                   str(whisper), "{out}", *(inputs[n] for n in names)],
                                  capture_output=True, timeout=60)
            report = json.loads(proc.stdout)
            if (report["producer_exit"], proc.returncode, report["retry_candidates"]) != (
                    producer_exit, receipt_exit, retry):
                raise AssertionError("unexpected CLI or receipt behavior")
            for row in report["inputs"]:
                states = [a["status"] for a in row["artifacts"]]
                expected = ["ok"] * 6 if row["id"] == "good" else (
                    ["ok"] * 4 + ["not_regular_file", "missing"])
                if states != expected:
                    raise AssertionError("unexpected artifact states")
            observed.append({"inputs": names, "producer_exit": report["producer_exit"],
                             "receipt_exit": proc.returncode, "retry_candidates": retry})
        return observed


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--whisper-checkout", required=True, type=Path)
    p.add_argument("--app", required=True, type=Path)
    a = p.parse_args()
    print(json.dumps(replay(a.whisper_checkout, a.app), indent=2))
