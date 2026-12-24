"""Generate local Batch JSONL fixtures and measure the actual receipt CLI."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def write(path, rows):
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, separators=(",", ":")) + "\n")


def successful(ident, state="completed"):
    return {"custom_id": ident, "response": {
        "status_code": 200, "body": {"status": state}}, "error": None}


def replay(count=50_000):
    if not 4 <= count <= 50_000:
        raise ValueError("fixture count must be 4 through 50,000")
    ids = [f"fixture-{i:05d}" for i in range(count)]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        requests = folder / "requests.jsonl"
        output = folder / "output.jsonl"
        errors = folder / "errors.jsonl"
        write(requests, ({"custom_id": ident, "method": "POST", "url": "/v1/responses",
                          "body": {"model": "fictional", "input": "fixture"}} for ident in ids))
        prefix = [sys.executable, "-m", "examples.batch_id_receipt", str(requests),
                  "--output", str(output), "--require-responses-completed"]
        results = {}
        for mode in ("valid", "same_count_wrong", "mixed"):
            if mode == "valid":
                write(output, (successful(i) for i in reversed(ids)))
                command = prefix
            elif mode == "same_count_wrong":
                write(output, (successful(i) for i in
                               [*reversed(ids[2:]), ids[2], "unexpected"]))
                command = prefix
            else:
                write(output, (successful(i, "incomplete" if i == ids[2] else "completed")
                               for i in reversed(ids[2:])))
                write(errors, ({"custom_id": i, "response": None,
                                "error": {"code": "fixture_failure"}} for i in ids[:2]))
                command = prefix + ["--errors", str(errors)]
            start = time.perf_counter()
            proc = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=60)
            elapsed = time.perf_counter() - start
            if proc.returncode not in (0, 1):
                raise RuntimeError(proc.stderr)
            report = json.loads(proc.stdout)
            results[mode] = {
                "exit": proc.returncode, "wall_seconds": round(elapsed, 3),
                "request_count": report["request_count"], "observed_count": report["observed_count"],
                "accounted": report["accounted"], "all_succeeded": report["all_succeeded"],
                "succeeded_count": len(report["succeeded"]),
                "unobserved": report["unobserved"], "duplicates": report["duplicates"],
                "unexpected": report["unexpected"], "recorded_failures": report["recorded_failures"],
                "responses_not_completed": report["responses_not_completed"],
            }
        assert results["valid"]["all_succeeded"]
        assert results["same_count_wrong"]["request_count"] == results["same_count_wrong"]["observed_count"]
        assert results["same_count_wrong"]["unobserved"] == ids[:2]
        assert results["same_count_wrong"]["duplicates"] == [ids[2]]
        assert results["same_count_wrong"]["unexpected"] == ["unexpected"]
        assert results["mixed"]["accounted"] and not results["mixed"]["all_succeeded"]
        assert results["mixed"]["recorded_failures"] == ids[:2]
        assert results["mixed"]["responses_not_completed"] == [ids[2]]
        return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=50_000)
    print(json.dumps(replay(parser.parse_args().count), indent=2))
