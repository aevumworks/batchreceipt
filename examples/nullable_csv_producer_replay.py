"""Actual Arrow export versus pandas re-export under an explicit null dialect."""
import csv
import itertools
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.csv as arrow_csv
import pandas as pd

from batchreceipt import inspect_artifact

VALUES = [None, "", "0", "NA", "甲", 'a"b', "a,b", "a\r\nb", "\n", "\r"]


def replay():
    rows = [dict(zip(("left", "right"), values))
            for values in itertools.product(VALUES, repeat=2)]
    table = pa.Table.from_pylist(rows, schema=pa.schema([("left", pa.string()), ("right", pa.string())]))
    with TemporaryDirectory(prefix="nullable-csv-") as directory:
        root = Path(directory)
        arrow = root / "arrow.csv"
        pandas = root / "pandas.csv"
        arrow_csv.write_csv(table, arrow, write_options=arrow_csv.WriteOptions(quoting_style="all_valid"))
        table.to_pandas().to_csv(pandas, index=False, quoting=csv.QUOTE_ALL, lineterminator="\n")
        result = []
        for name in ("arrow.csv", "pandas.csv"):
            path = root / name
            actual = arrow_csv.read_csv(path,
                parse_options=arrow_csv.ParseOptions(newlines_in_values=True, ignore_empty_lines=False),
                convert_options=arrow_csv.ConvertOptions(
                    column_types={"left":pa.string(), "right":pa.string()},
                    strings_can_be_null=True, quoted_strings_can_be_null=False, null_values=[""]))
            ordinary = {"path": name, "kind": "csv", "columns": ["left", "right"], "expected_rows": 100}
            exact = {**ordinary, "expected_null_counts": {"left": 10, "right": 10}, "csv_record_ending": "lf"}
            pinned_observation = {}
            status = inspect_artifact(root, exact, "trial", observed=pinned_observation)[0]
            result.append({
                "producer": name.split(".")[0],
                "records": len(actual),
                "exact_rows": sum(a == b for a, b in zip(rows, actual.to_pylist())),
                "null_counts": {column: actual[column].null_count for column in ("left", "right")},
                "ordinary_verdict": inspect_artifact(root, ordinary, "trial")[0],
                "declared_null_count_verdict": status,
                "wrong_line_ending_verdict": inspect_artifact(root, {**exact, "csv_record_ending": "crlf"}, "trial")[0],
            })
        return {"arrow_version": pa.__version__, "pandas_version": pd.__version__, "cases": result}


if __name__ == "__main__":
    print(json.dumps(replay(), sort_keys=True))
