"""Replay public Census identifiers in two CSV tools, locally and read-only.

Download the public SSCCC codebook separately; no network calls are made here.
Optional demo dependencies: pandas==2.2.3, duckdb==1.4.3.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import tempfile

from id_receipt import audit, load


def write_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["county_state", "geoid"], *rows])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("codebook", type=Path, help="Official codebook__SSCCC.csv")
    args = parser.parse_args()
    import duckdb
    import pandas as pd

    source = args.codebook
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    with source.open(encoding="utf-8-sig", newline="") as f:
        rows = [
            (r["label"], r["code"]) for r in csv.DictReader(f)
            if r["dict_id"] == "SSCCC" and r["code"].startswith("01")
            and r["code"] != "01000" and r["label"].endswith(", AL")
        ]
    rows.sort()
    if (len(rows) != 67 or len({k for k, _ in rows}) != 67
            or len({v for _, v in rows}) != 67
            or not all(len(v) == 5 and v.isascii() and v.isdigit() for _, v in rows)):
        raise ValueError("Expected 67 unique Alabama county labels and 5-digit codes in this snapshot")

    outcomes = []
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        before = root / "before.csv"
        write_rows(before, rows)
        with duckdb.connect(":memory:") as con:
            for label, options, expected in (
                ("duckdb_default", {}, None),
                ("duckdb_text", {"dtype": {"geoid": "VARCHAR"}}, 0),
                ("duckdb_forced_numeric", {"dtype": {"geoid": "BIGINT"}}, 67),
            ):
                rel = con.read_csv(str(before), header=True, **options)
                path = root / (label + ".csv")
                rel.order("county_state DESC").write_csv(str(path), header=True)
                outcomes.append((label, str(rel.types[1]), path, expected))
        for label, options, expected in (
            ("pandas_default", {}, None),
            ("pandas_text", {"dtype": {"geoid": "string"}, "keep_default_na": False}, 0),
        ):
            frame = pd.read_csv(before, **options)
            path = root / (label + ".csv")
            frame.sort_values("county_state", ascending=False).to_csv(path, index=False)
            outcomes.append((label, str(frame["geoid"].dtype), path, expected))
        swapped = rows[:]
        swapped[0] = (rows[0][0], rows[1][1])
        swapped[1] = (rows[1][0], rows[0][1])
        if Counter(v for _, v in rows) != Counter(v for _, v in swapped):
            raise AssertionError("swap control changed the multiset")
        path = root / "swapped.csv"
        write_rows(path, swapped)
        outcomes.append(("deliberate_swap", "text", path, 2))

        original = load(before, "county_state", "geoid")
        reports = []
        for label, inferred_type, path, expected in outcomes:
            result = audit(original, load(path, "county_state", "geoid"))
            count = result["review_count"]
            if expected is not None and count != expected:
                raise AssertionError(f"{label}: expected {expected}, got {count}")
            reports.append({"scenario": label, "type": inferred_type, "rows": len(result["rows"]),
                            "review_count": count, "receipt_would_exit": int(bool(count))})
        print(json.dumps({"source_sha256": digest, "duckdb_version": duckdb.__version__,
                          "pandas_version": pd.__version__, "results": reports}, indent=2))


if __name__ == "__main__":
    main()
