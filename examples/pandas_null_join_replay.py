"""Same row grain and one-to-one validation cannot establish a join's null policy."""
import argparse
import csv
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
POLICIES = ("sqlite_equal", "sqlite_null_safe", "pandas_default", "pandas_no_null_lookup")
HEADER = ("row_id", "lookup_kind", "lookup", "payload", "matched")
LEFT = (
    ("001", "A"), ("002", None), ("003", ""), ("004", "NA"), ("005", "missing"),
)
RIGHT = (
    ("A", "alpha"), (None, "null sentinel"), ("", "blank literal"), ("NA", "NA literal"),
)
# Independently authored expected output under ordinary SQL equality.
APPROVED = (
    ("001", "literal", "A", "alpha", "yes"),
    ("002", "null", "", "", "no"),
    ("003", "literal", "", "blank literal", "yes"),
    ("004", "literal", "NA", "NA literal", "yes"),
    ("005", "literal", "missing", "", "no"),
)


def write_rows(path, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(HEADER)
        writer.writerows(rows)


def produce(out):
    import pandas as pd

    with sqlite3.connect(":memory:") as db:
        db.executescript(
            "CREATE TABLE lhs(row_id TEXT PRIMARY KEY, lookup TEXT);"
            "CREATE TABLE rhs(lookup TEXT, payload TEXT NOT NULL);"
        )
        db.executemany("INSERT INTO lhs VALUES (?,?)", LEFT)
        db.executemany("INSERT INTO rhs VALUES (?,?)", RIGHT)
        for policy, operator in (("sqlite_equal", "="), ("sqlite_null_safe", "IS")):
            query = (
                "SELECT l.row_id, CASE WHEN l.lookup IS NULL THEN 'null' ELSE 'literal' END,"
                " COALESCE(l.lookup,''), COALESCE(r.payload,''),"
                " CASE WHEN r.payload IS NULL THEN 'no' ELSE 'yes' END "
                f"FROM lhs l LEFT JOIN rhs r ON l.lookup {operator} r.lookup ORDER BY l.row_id"
            )
            write_rows(out / (policy + ".csv"), db.execute(query).fetchall())

    left = pd.DataFrame(LEFT, columns=["row_id", "lookup"], dtype=object)
    right = pd.DataFrame(RIGHT, columns=["lookup", "payload"], dtype=object)
    for policy, lookup in (
        ("pandas_default", right),
        ("pandas_no_null_lookup", right.dropna(subset=["lookup"])),
    ):
        merged = left.merge(lookup, on="lookup", how="left", validate="one_to_one", indicator=True)
        rows = [
            (ident, "null" if pd.isna(key) else "literal",
             "" if pd.isna(key) else key, "" if pd.isna(payload) else payload,
             "yes" if source == "both" else "no")
            for ident, key, payload, source in merged.itertuples(index=False, name=None)
        ]
        write_rows(out / (policy + ".csv"), rows)


def replay():
    import pandas as pd

    with TemporaryDirectory(prefix="batchreceipt-null-join-") as td:
        root = Path(td).resolve()
        approved = root / "approved.csv"
        write_rows(approved, APPROVED)
        approved_bytes = approved.read_bytes()
        contract = root / "contract.json"
        contract.write_text(json.dumps({"version": 1, "inputs": [
            {"id": p, "artifacts": [{"path": p + ".csv", "kind": "csv",
                                    "columns": list(HEADER), "expected_rows": len(LEFT)}]}
            for p in POLICIES
        ]}), encoding="utf-8")
        stage = root / "stage"
        producer = subprocess.run([
            sys.executable, "-B", str(ROOT / "batchreceipt.py"), "--contract", str(contract),
            "--stage", str(stage), "--exact-stage", "--", sys.executable, "-B",
            str(Path(__file__).resolve()), "--produce", "{out}"
        ], capture_output=True, text=True, timeout=45)
        structure = json.loads(producer.stdout)
        if producer.returncode != 0 or not structure["ok"] or structure["producer_exit"] != 0:
            raise RuntimeError("unexpected structural receipt failure")
        rows = []
        for policy, record in zip(POLICIES, structure["inputs"]):
            received = stage / (policy + ".csv")
            grain = subprocess.run([
                sys.executable, "-B", str(ROOT / "examples/row_grain_receipt.py"),
                str(approved), str(received), "--key", "row_id"
            ], capture_output=True, text=True, timeout=30)
            semantic = subprocess.run([
                sys.executable, "-B", str(ROOT / "examples/csv_text_receipt.py"),
                str(approved), str(received), "--key", "row_id",
                "--field", "lookup_kind", "--field", "lookup", "--field", "payload", "--field", "matched"
            ], capture_output=True, text=True, timeout=30)
            report = json.loads(semantic.stdout)
            rows.append({
                "policy": policy, "structural_status": record["artifacts"][0]["status"],
                "grain_exit": grain.returncode, "semantic_exit": semantic.returncode,
                "source_records": report["source_records"], "output_records": report["output_records"],
                "review_records": report["review_records"], "differences": report["differences"],
            })
        return {
            "pandas": pd.__version__, "sqlite": sqlite3.sqlite_version,
            "producer_exit": structure["producer_exit"], "structural_exit": producer.returncode,
            "rows": rows, "approved_unchanged": approved.read_bytes() == approved_bytes,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--produce", type=Path)
    args = parser.parse_args()
    if args.produce:
        produce(args.produce)
    else:
        print(json.dumps(replay(), indent=2))
