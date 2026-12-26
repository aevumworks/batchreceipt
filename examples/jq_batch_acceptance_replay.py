"""Compare jq exit-status aggregations with the local Batch API ID receipt.

Only invented request/response records, no API calls. Requires jq on PATH.
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def replay():
    jq = shutil.which("jq")
    if not jq:
        raise RuntimeError("jq is required for this optional replay")

    def row(ident, code=200, state="completed"):
        return {"custom_id": ident, "error": None,
                "response": {"status_code": code, "body": {"status": state}}}

    cases = {
        "complete": [row("a"), row("b")],
        "failed_first": [row("a", 500), row("b")],
        "failed_last": [row("a"), row("b", 500)],
        "empty": [],
        "missing": [row("b")],
        "duplicate": [row("a"), row("a")],
        "unexpected": [row("c"), row("b")],
        "incomplete_body": [row("a", state="incomplete"), row("b")],
    }
    predicate = '(has("error") and .error == null and .response.status_code == 200)'
    report = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        requests = root / "requests.jsonl"
        requests.write_text("".join(json.dumps({"custom_id": key, "url": "/v1/responses"}) + "\n"
                                    for key in ("a", "b")), encoding="utf-8")
        for name, records in cases.items():
            output = root / "output.jsonl"
            payload = "".join(json.dumps(record) + "\n" for record in records)
            output.write_text(payload, encoding="utf-8")
            last = subprocess.run([jq, "-e", predicate], input=payload, text=True,
                                  capture_output=True, check=False, timeout=10)
            every = subprocess.run([jq, "-e", "-s", f"all(.[]; {predicate})"],
                                   input=payload, text=True, capture_output=True,
                                   check=False, timeout=10)
            receipt = subprocess.run([sys.executable, "-m", "examples.batch_id_receipt",
                                      str(requests), "--output", str(output),
                                      "--require-responses-completed"], cwd=ROOT,
                                     text=True, capture_output=True, check=False, timeout=10)
            if last.returncode not in (0, 1, 4) or every.returncode not in (0, 1):
                raise RuntimeError("jq invocation failed")
            if receipt.returncode not in (0, 1):
                raise RuntimeError("receipt invocation failed: " + receipt.stderr)
            result = json.loads(receipt.stdout)
            oracle = (sorted(r["custom_id"] for r in records) == ["a", "b"] and
                      all(r["response"]["status_code"] == 200 and
                          r["response"]["body"]["status"] == "completed" for r in records))
            if result["all_succeeded"] != oracle or (receipt.returncode == 0) != oracle:
                raise AssertionError(f"receipt disagrees with independent oracle: {name}")
            report[name] = {"last_exit": last.returncode, "all_exit": every.returncode,
                            "receipt_exit": receipt.returncode, "expected": oracle,
                            "unobserved": result["unobserved"], "duplicates": result["duplicates"],
                            "unexpected": result["unexpected"],
                            "not_completed": result["responses_not_completed"]}
    return {"jq": subprocess.check_output([jq, "--version"], text=True).strip(), "cases": report}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
