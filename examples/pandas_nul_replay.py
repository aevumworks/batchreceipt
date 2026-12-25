"""Replay literal CSV identifier preservation in the installed pandas version.

Creates synthetic local UTF-8 CSV files and invokes the existing ID receipt.
Neither a parser benchmark nor a claim that embedded NULs are valid business IDs.
"""
import csv
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import pandas as pd


def main():
    rows = [('a', '001'), ('b', '00\0X'), ('c', '1\0xyz'), ('d', 'True\0xyz'),
            ('e', '1.5\0xyz'), ('f', 'abc\0def'), ('g', '乙\n\0丙'), ('h', '009')]
    receipt = Path(__file__).resolve().with_name("id_receipt.py")
    results = {}
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)
        source = path / "source.csv"
        with source.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["row", "identifier"])
            writer.writerows(rows)
        for engine in ("c", "python", "pyarrow"):
            if engine == "pyarrow" and importlib.util.find_spec("pyarrow") is None:
                results[engine] = {"status": "not_installed"}
                continue
            frame = pd.read_csv(source, engine=engine,
                                dtype={"identifier": str}, keep_default_na=False)
            target = path / f"{engine}.csv"
            frame.to_csv(target, index=False)
            result = subprocess.run(
                [sys.executable, str(receipt), str(source), str(target),
                 "--key", "row", "--id", "identifier", "--allow-repeated-ids"],
                capture_output=True, text=True, check=False,
            )
            if result.returncode not in (0, 1):
                raise RuntimeError("ID receipt could not examine replay files")
            report = json.loads(result.stdout)
            results[engine] = {
                "rows": len(frame),
                "receipt_exit": result.returncode,
                "flagged_keys": [row["key"] for row in report["rows"] if row["flags"]],
            }
    print(json.dumps({"pandas": pd.__version__, "expected_rows": len(rows),
                      "engines": results}, sort_keys=True))


if __name__ == "__main__":
    main()
