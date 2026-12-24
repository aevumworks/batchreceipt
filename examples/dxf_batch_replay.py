"""Replay a fictional DXF batch with independent structural and length receipts."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CASES = ("a_mm", "b_wrong_default", "c_m", "d_unitless", "e_missing")
PRODUCER = """import ezdxf, sys
from pathlib import Path
out = Path(sys.argv[1])
for name, units, length in [
    ('a_mm', 4, 1200), ('b_wrong_default', None, 1200),
    ('c_m', 6, 1.2), ('d_unitless', 0, 1200)
]:
    doc = ezdxf.new('R2010') if units is None else ezdxf.new('R2010', units=units)
    line = doc.modelspace().add_line((0, 0), (length, 0))
    assert line.dxf.handle == '2F'
    doc.saveas(out / (name + '.dxf'))
# Fifth fictional delivery intentionally omitted.
"""


def replay():
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        contract = base / "contract.json"
        contract.write_text(json.dumps({"version": 1, "inputs": [
            {"id": case, "artifacts": [{"path": case + ".dxf", "kind": "nonempty"}]}
            for case in CASES
        ]}), encoding="utf-8")
        producer = base / "producer.py"
        producer.write_text(PRODUCER, encoding="utf-8")
        stage = base / "stage"
        run = subprocess.run([sys.executable, str(ROOT / "batchreceipt.py"),
                              "--contract", str(contract), "--stage", str(stage),
                              "--", sys.executable, str(producer), "{out}"],
                             text=True, capture_output=True)
        report = json.loads(run.stdout)
        if run.returncode != 1 or report["producer_exit"] != 0:
            raise RuntimeError("unexpected structural replay result")
        if report["retry_candidates"] != ["e_missing"]:
            raise RuntimeError("unexpected structural retry candidates")
        rows = []
        for item in report["inputs"]:
            case = item["id"]
            path = stage / (case + ".dxf")
            if not item["ok"]:
                rows.append({"id": case, "file": "missing", "line": "not_checked"})
                continue
            digest = hashlib.sha256(path.read_bytes()).digest()
            check = subprocess.run([sys.executable, str(ROOT / "examples/dxf_line_receipt.py"),
                                    str(path), "--handle", "2F", "--expected-mm", "1200",
                                    "--tolerance-mm", "0.001"],
                                   text=True, capture_output=True)
            status = {0: "matched", 1: "mismatch", 2: "unavailable"}.get(check.returncode)
            if status is None or hashlib.sha256(path.read_bytes()).digest() != digest:
                raise RuntimeError("unexpected line-check result or file changed")
            rows.append({"id": case, "file": "present_nonempty", "line": status})
        if [row["line"] for row in rows] != [
                "matched", "mismatch", "matched", "unavailable", "not_checked"]:
            raise RuntimeError("line status did not match the closed fixture")
        return {"producer_exit": report["producer_exit"], "file_receipt_exit": run.returncode,
                "file_retry_candidates": report["retry_candidates"], "rows": rows,
                "needs_review": [row["id"] for row in rows if row["line"] != "matched"]}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
