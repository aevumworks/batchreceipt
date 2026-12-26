# Equal spreadsheet data is not proof of equal print declarations

An Excel report may have exactly the same rows and amounts yet change
its explicitly selected print area or repeated header rows. A data-only
export is not necessarily intended to reproduce the printable report.

From a trusted source checkout:

```sh
python -m examples.xlsx_print_scope_receipt approved.xlsx delivered.xlsx --sheet Report
```

This optional dependency-free example compares **literal stored** ordinary
workbook-local `_xlnm.Print_Area` and `_xlnm.Print_Titles` declarations
for the explicitly named sheet; the local sheet index is resolved relative
to each workbook. The independently approved workbook must contain at least
one declaration. It reports only declaration digests and changed categories,
not the declaration text or cell values. Exit 0 means the declared values
match exactly, 1 identifies missing or changed declarations, 2 means the
review is unavailable. Scope is ordinary workbook XML in small trusted XLSX
files (8 MiB archive, 64 MiB declared expanded total, 1,000 members).
It does not evaluate formulas, validate the workbook as a whole, calculate
default effective ranges, render a page, or certify printed/PDF output.
Equivalent but differently serialized declarations can fail this strict
contract. An absent explicit print area is not a claim that nothing prints.

## Actual pandas/openpyxl experiment

CPython 3.12.16, openpyxl 3.1.5 and pandas 2.2.3 authored a fictional
Report sheet containing six records, total 210, nominal print range
A1:B7 and repeated row 1. Every exported or modified workbook was read
back using pandas with the explicit sheet name; its full DataFrame matched
the approved one. Openpyxl's readback and the actual workbook XML confirmed
the cropped and omitted declarations.

| Candidate | DataFrame exactly equal | Stored area | Stored title rows | Receipt exit |
| --- | --- | --- | --- | ---: |
| openpyxl round-trip | yes | A1:B7 | 1:1 | 0 |
| Edited explicit print area | yes | A1:B4 | 1:1 | 1 |
| pandas data-only export | yes | absent | absent | 1 |
| Other worksheet moved before Report | yes | A1:B7 | 1:1 | 0 |

Both malformed print scopes and duplicate selected declarations are
rejected; the comparison does not change the input workbook files.
This is not a pandas bug: exporting a DataFrame and preserving a
workbook's print metadata are different contracts. No actual Excel,
LibreOffice or PDF page rendering was performed.

Run the native validation again with the pinned example dependencies:

```sh
python -m pip install openpyxl==3.1.5 pandas==2.2.3
python -m unittest discover -s examples -p test_xlsx_print_scope_receipt.py -v
```
