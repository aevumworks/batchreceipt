"""Synthetic 1024-input replay: retry damaged inputs, then verify a fresh full stage."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "batchreceipt.py"
COUNT = 1024
SIZE = 32768
BAD = ["0007", "0512", "1023"]
DRIFT = "0999"

COPY = """
import json, shutil, sys
from pathlib import Path
stage, spec = Path(sys.argv[1]), Path(sys.argv[2])
for task in json.loads(spec.read_text(encoding='utf-8')):
    dest = stage / task['path']
    shutil.copyfile(task['source'], dest)
    if task.get('drift'):
        with dest.open('r+b') as stream:
            first = stream.read(1)
            stream.seek(0)
            stream.write(bytes([first[0] ^ 1]))
"""


def execute(*args):
    return subprocess.run([sys.executable, str(CLI), *map(str, args)],
                          capture_output=True, text=True, timeout=60)


def compile_plan(root, name, rows, digest=True):
    table = root / (name + ".csv")
    contract = root / (name + ".json")
    with table.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["input_id", "path", "kind"] + (["expected_sha256"] if digest else []))
        for ident, path, sha in rows:
            writer.writerow([ident, path, "file"] + ([sha] if digest else []))
    result = execute("--compile-contract", table, "--out", contract)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return contract


def stage_hashes(path):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in path.iterdir()}


def run(root, name, contract, tasks):
    task_file = root / (name + "-tasks.json")
    task_file.write_text(json.dumps(tasks), encoding="utf-8")
    result = execute("--contract", contract, "--stage", root / name, "--exact-stage",
                     "--require-distinct-files", "--", sys.executable, "-c", COPY,
                     "{out}", task_file)
    if not result.stdout:
        raise RuntimeError(result.stderr)
    report = json.loads(result.stdout)
    if report["producer_exit"] != 0:
        raise RuntimeError("fixture copy failed")
    return {"exit": result.returncode, "retry": report["retry_candidates"],
            "missing": report["stage_inventory"]["missing_files"],
            "observed": report["stage_inventory"]["observed_regular_count"]}


def replay():
    with TemporaryDirectory(prefix="known-digest-retry-") as tmp:
        root = Path(tmp)
        source = root / "approved"
        source.mkdir()
        rows = []
        for n in range(COUNT):
            ident = f"{n:04d}"
            path = ident + ".bin"
            data = hashlib.shake_256(("synthetic-approved:" + ident).encode()).digest(SIZE)
            (source / path).write_bytes(data)
            rows.append((ident, path, hashlib.sha256(data).hexdigest()))
        plan = compile_plan(root, "approved", rows)
        legacy = compile_plan(root, "legacy-plan", rows, False)
        failure_tasks = []
        for ident, path, digest in rows:
            if ident == BAD[2]:
                continue
            source_path = (BAD[1] + ".bin" if ident == BAD[0] else
                           BAD[0] + ".bin" if ident == BAD[1] else path)
            failure_tasks.append({"path": path, "source": str(source / source_path)})
        # File-count-only cannot see the two swapped equal-length artifacts.
        naive = run(root, "legacy", legacy, failure_tasks)
        first = run(root, "first", plan, failure_tasks)
        if naive["retry"] != [BAD[2]] or first["retry"] != BAD:
            raise RuntimeError("unexpected first attempt verdict")
        first_snapshot = stage_hashes(root / "first")
        retry_rows = [row for row in rows if row[0] in first["retry"]]
        retry_plan = compile_plan(root, "retry-plan", retry_rows)
        retry = run(root, "retry", retry_plan, [{"path": p, "source": str(source / p)}
                                               for _, p, _ in retry_rows])
        retry_snapshot = stage_hashes(root / "retry")
        tasks = [{"path": p, "source": str(root / ("retry" if i in BAD else "first") / p)}
                 for i, p, _ in rows]
        complete = run(root, "final", plan, tasks)
        changed = run(root, "drift", plan, [{**t, "drift": t["path"] == DRIFT+".bin"}
                                          for t in tasks])
        stable = (first_snapshot == stage_hashes(root / "first") and
                  retry_snapshot == stage_hashes(root / "retry") and
                  stage_hashes(source) == {p: sha for _, p, sha in rows})
        if (retry["exit"] != 0 or complete["exit"] != 0 or complete["retry"] or
                changed["exit"] != 1 or changed["retry"] != [DRIFT] or not stable):
            raise RuntimeError("retry or full revalidation did not satisfy pinned controls")
        return {"inputs": COUNT, "artifact_bytes": SIZE,
                "expected_total_bytes": COUNT*SIZE, "legacy_first": naive,
                "known_digest_first": first, "retry_only": retry,
                "fresh_full_stage": complete, "fresh_stage_with_drift": changed,
                "approved_and_prior_stages_unchanged": stable}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
