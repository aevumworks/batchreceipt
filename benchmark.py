"""Compare exit-only and exit+declared-path checks to BatchReceipt."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
CASES = [
    ("valid", "good", "json", False, True),
    ("allowed_empty", "empty", "file", False, True),
    ("no_output", "none", "json", False, False),
    ("one_missing", "partial", "json", False, False),
    ("truncated_json", "invalid", "json", False, False),
    ("wrong_input_identity", "swap", "json", False, False),
    ("stale_files", "none", "json", True, False),
    ("colliding_paths", "good", "json", False, False),
    ("producer_error", "failed", "json", False, False),
]
totals = {k: {"false_accept": 0, "false_reject": 0}
          for k in ("exit_only", "exit_and_paths", "batchreceipt")}
print("case\texpected\texit_only\texit_and_paths\tbatchreceipt")
for name, mode, kind, stale, truth in CASES:
    with tempfile.TemporaryDirectory() as root:
        tmp = Path(root)
        control = tmp / "control"
        control.mkdir()
        stage = tmp / "stage"
        if stale:
            for output in (stage, control):
                output.mkdir(exist_ok=True)
                for ident in ("a", "b"):
                    (output / f"{ident}.json").write_text(json.dumps({"id": ident}), encoding="utf-8")
        subjects = ["a"] if mode == "empty" else ["a", "b"]
        rows = []
        for ident in subjects:
            path = "a.json" if name == "colliding_paths" else f"{ident}.json"
            artifact = {"path": path, "kind": kind}
            if kind == "json":
                artifact["identity_key"] = "id"
            rows.append({"id": ident, "artifacts": [artifact]})
        contract = tmp / "contract.json"
        contract.write_text(json.dumps({"version": 1, "inputs": rows}), encoding="utf-8")
        producer = [sys.executable, str(HERE / "fixture.py")]
        base = subprocess.run(producer + [str(control), mode], check=False)
        wrap = subprocess.run([sys.executable, str(HERE / "batchreceipt.py"), "--contract",
                               str(contract), "--stage", str(stage), "--",
                               *producer, "{out}", mode], check=False, capture_output=True)
        result = [base.returncode == 0,
                  base.returncode == 0 and all((control / a["path"]).is_file()
                                               for row in rows for a in row["artifacts"]),
                  wrap.returncode == 0]
        if name == "colliding_paths":
            assert not stage.exists(), "producer was allowed to run on collision"
        assert result[-1] == truth, (name, wrap.stdout)
        for k, observed in zip(totals, result):
            if observed != truth:
                totals[k]["false_reject" if truth else "false_accept"] += 1
        print(name, *map(lambda b: "pass" if b else "reject", [truth, *result]), sep="\t")
print(json.dumps(totals, indent=2))
