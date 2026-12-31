"""Compare the current literal-table parser to an explicitly supplied baseline.

Use the baseline file from commit 91a3e3c6295d665083d8b0f31e6fa0890cd0c638.
No download, workbook modification, or third-party dependency occurs here.
"""
import argparse
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import statistics
import tempfile
import time

import xlsx_text_receipt as current


def baseline(path):
    spec = importlib.util.spec_from_file_location("baseline_text_receipt", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def outcome(module, line, mode):
    try:
        return ("ok", module.split_table_row(line, escaped_pipes=mode))
    except ValueError as exc:
        return ("error", str(exc))


def measure(old):
    count = 0
    for size in range(7):
        for chars in itertools.product(" a|\\`海", repeat=size):
            line = "|" + "".join(chars) + "|"
            for mode in (False, True):
                if outcome(old, line, mode) != outcome(current, line, mode):
                    raise RuntimeError("parser outcome differs")
                count += 1
    records = []
    for label, period in (("ordinary", 0), ("mixed", 20), ("dense", 1)):
        lines = [
            f"| row-{i:05d} | 00000000000{i:05d} | "
            + (r"海\|风" if period and i % period == 0 else "海风")
            + " | value-xyz |"
            for i in range(100000)
        ]
        times = {"old": [], "new": []}
        digest = {}
        for run in range(5):
            modules = [("old", old), ("new", current)]
            if run % 2:
                modules.reverse()
            for key, module in modules:
                mark = time.perf_counter()
                result = [module.split_table_row(line, escaped_pipes=True) for line in lines]
                times[key].append(time.perf_counter() - mark)
                digest[key] = hashlib.sha256(json.dumps(result, ensure_ascii=False).encode()).hexdigest()
            if digest["old"] != digest["new"]:
                raise RuntimeError("parsed cells differ")
        records.append({"case": label, "rows": len(lines), "digest": digest["old"],
                        "median_seconds": {k: statistics.median(v) for k, v in times.items()}})
    with tempfile.TemporaryDirectory() as directory:
        table = Path(directory) / "table.md"
        table.write_text("|Row|ID|Region|\n|---|---|---|\n" + "\n".join(
            f"|row-{i:05d}|00000000{i:05d}|" + (r"海\|风" if i % 20 == 0 else "海风") + "|"
            for i in range(80000)), encoding="utf8")
        times = {"old": [], "new": []}
        for run in range(3):
            modules = [("old", old), ("new", current)]
            if run % 2:
                modules.reverse()
            parsed = {}
            for key, module in modules:
                mark = time.perf_counter()
                parsed[key] = module.read_markdown(table, "Row", ["ID", "Region"], escaped_pipes=True)
                times[key].append(time.perf_counter() - mark)
            if parsed["old"] != parsed["new"]:
                raise RuntimeError("complete table records differ")
        full = {"rows": len(parsed["new"]), "median_seconds": {k: statistics.median(v) for k, v in times.items()}}
    return {"exhaustive_outcomes": count, "split": records, "full_markdown": full}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    args = parser.parse_args()
    print(json.dumps(measure(baseline(args.baseline)), indent=2, sort_keys=True))
