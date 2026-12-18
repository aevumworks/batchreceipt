"""Run MLX Whisper one input at a time with unambiguous output names.

From the BatchReceipt checkout, with mlx_whisper on PATH and a local model:

    python3 examples/mlx_receipt.py --stage new-output --model LOCAL_MODEL_PATH \
        --format srt folder-a/meeting.wav folder-b/meeting.wav

Input IDs are positional within this run (input-0001, input-0002, ...).
The ID-to-source mapping is printed to stderr; stdout is the JSON receipt.
One invocation per input can reload the model each time. A file must have
at least one byte to pass; this does not validate transcript text or timing.

The parser and writers were tested with the upstream MLX CLI and simulated
transcription on Linux. No Apple Silicon model performance was measured.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def produce(exe, model, fmt, stage, inputs):
    failed = False
    for i, path in enumerate(inputs, 1):
        name = f"input-{i:04d}"
        print(f"{name}: {path}", file=sys.stderr)
        cmd = [exe, path, "--model", model, "--output-format", fmt,
               "--output-dir", stage, "--output-name", name]
        try:
            failed |= subprocess.run(cmd, check=False).returncode != 0
        except OSError as exc:
            print(str(exc), file=sys.stderr)
            return 1
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--model", required=True)
    parser.add_argument("--format", choices=["txt", "srt", "vtt"], default="txt")
    parser.add_argument("--exe", default="mlx_whisper")
    parser.add_argument("audio", nargs="+", type=Path)
    args = parser.parse_args()
    paths = [str(p.resolve()) for p in args.audio]
    if not all(Path(p).is_file() for p in paths):
        parser.error("every audio argument must be a regular local file")

    items = []
    for i, _ in enumerate(paths, 1):
        name = f"input-{i:04d}"
        items.append({"id": name, "artifacts": [{"path": f"{name}.{args.format}", "kind": "nonempty"}]})
    with tempfile.TemporaryDirectory() as directory:
        contract = Path(directory, "contract.json")
        contract.write_text(json.dumps({"version": 1, "inputs": items}), encoding="utf-8")
        job = Path(directory, "job.json")
        job.write_text(json.dumps([args.exe, args.model, args.format, paths]), encoding="utf-8")
        script = Path(__file__).resolve()
        cli = script.parent.parent / "batchreceipt.py"
        return subprocess.run(
            [sys.executable, str(cli), "--contract", str(contract),
             "--stage", str(args.stage.resolve()), "--", sys.executable, str(script),
             "_produce", str(job), "{out}"],
            check=False,
        ).returncode


if __name__ == "__main__":
    if sys.argv[1:2] == ["_produce"]:
        exe, model, fmt, paths = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        raise SystemExit(produce(exe, model, fmt, sys.argv[3], paths))
    raise SystemExit(main())
