"""Test a worksheet-to-CSV handoff with unchanged IDs and shifted value associations."""
import csv
import json
from pathlib import Path
import tempfile

import pandas as pd
import xlsxwriter

from csv_xlsx_id_receipt import compare, read_xlsx
from id_receipt import load, audit
from row_grain_receipt import read_counts, audit as audit_count

HEADERS = ("Row", "ID", "Amount")
CURRENT = (("R1", "001", 10), ("R2", "002", 20))
ARCHIVE = (("R1", "001", 20), ("R2", "002", 10))


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(HEADERS)
        writer.writerows(rows)


def replay():
    result = {}
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        approved = root / "approved.csv"
        write_csv(approved, CURRENT)
        for hidden in (False, True):
            workbook = root / f"report-{hidden}.xlsx"
            book = xlsxwriter.Workbook(workbook)
            old = book.add_worksheet("Archive")
            current = book.add_worksheet("Current")
            current.activate()
            if hidden:
                old.hide()
            for sheet, rows in ((old, ARCHIVE), (current, CURRENT)):
                sheet.write_row(0, 0, HEADERS)
                for index, row in enumerate(rows, 1):
                    sheet.write_row(index, 0, row)
            book.close()
            for selector, params in (("positional", {}), ("named", {"sheet_name": "Current"})):
                output = root / "export.csv"
                frame = pd.read_excel(workbook, dtype={"Row": str, "ID": str}, **params)
                frame.to_csv(output, index=False)
                actual_sheet = "Archive" if selector == "positional" else "Current"
                stage = compare(load(approved, "Row", "ID"),
                                read_xlsx(workbook, actual_sheet, "Row", "ID"))
                grain = audit_count(read_counts(approved, "Row"), read_counts(output, "Row"))
                identifiers = audit(load(approved, "Row", "ID"), load(output, "Row", "ID"))
                values = audit(load(approved, "Row", "Amount"), load(output, "Row", "Amount"),
                               allow_repeated_ids=True)
                result[f"{'hidden' if hidden else 'visible'}_{selector}"] = {
                    "row_count": len(frame), "sum": int(frame.Amount.sum()),
                    "xlsx_identifier_review": stage["review_rows"],
                    "csv_grain_review": grain["review_count"],
                    "csv_identifier_review": identifiers["review_count"],
                    "csv_exact_value_review": values["review_count"],
                }
    return result


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True))
