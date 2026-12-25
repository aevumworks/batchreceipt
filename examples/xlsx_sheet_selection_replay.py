"""Replay positional workbook reading when sheet order differs from the intended sheet."""
import json
from pathlib import Path
import tempfile

import openpyxl
import pandas as pd
import xlsxwriter


def write(path, order, hide_archive):
    book = xlsxwriter.Workbook(path)
    sheets = {}
    for name in order:
        sheet = sheets[name] = book.add_worksheet(name)
        sheet.write_row(0, 0, ["ID", "Amount"])
        for row, amount in enumerate((10, 20), 1):
            sheet.write_row(row, 0, [f"{name}-{row}", amount])
    sheets["Current"].activate()
    if hide_archive:
        sheets["Archive"].hide()
    book.close()


def replay():
    cases = {"current_first": (("Current", "Archive"), False),
             "archive_first": (("Archive", "Current"), False),
             "hidden_archive_first": (("Archive", "Current"), True)}
    outputs = {}
    with tempfile.TemporaryDirectory() as temp:
        for case, (order, hide_archive) in cases.items():
            path = Path(temp) / (case + ".xlsx")
            write(path, order, hide_archive)
            workbook = openpyxl.load_workbook(path, read_only=True)
            try:
                sheets = [(sheet.title, sheet.sheet_state) for sheet in workbook.worksheets]
                active = workbook.active.title
            finally:
                workbook.close()
            positional = pd.read_excel(path)
            explicit = pd.read_excel(path, sheet_name="Current")
            outputs[case] = {"sheets": sheets, "active_sheet": active,
                "default": {"ids": positional.ID.tolist(), "count": len(positional),
                            "sum": int(positional.Amount.sum())},
                "explicit": {"ids": explicit.ID.tolist(), "count": len(explicit),
                             "sum": int(explicit.Amount.sum())}}
    return outputs


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True))
