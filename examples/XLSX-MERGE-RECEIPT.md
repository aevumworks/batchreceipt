# Same spreadsheet values, different merged ranges

A table parsed by a data-frame reader can preserve every visible cell's
value and still lose its exact merged groups. When the independently
approved deliverable requires a particular merged layout, compare that
scope separately:

```sh
python examples/xlsx_merge_receipt.py approved.xlsx delivered.xlsx --sheet Report
```

The read-only check compares all explicitly stored merged-range
declarations on exactly the named worksheet. Exit 0 matches the declared
range set; 1 reports missing or added coordinates; 2 cannot review.
The report lists only range coordinates and counts, not cell contents.
Different sheet order is immaterial; other worksheets are not checked.

## Native fixture

Three invented workbooks written using openpyxl 3.1.5 contain identical
four physical rows with group G and items a/b/c. The latter two group
cells are blank. Only the selected range declarations differ.
Native pandas 2.2.3 reads all three into identical data frames,
including the missing group values. The receipt distinguishes:

| Worksheet | Merged range | Cell values/data frame | Range receipt |
| --- | --- | --- | --- |
| Approved | A2:A3 | Same | Match |
| Unmerged | None | Same | Missing A2:A3 |
| Extended | A2:A4 | Same | Missing A2:A3, added A2:A4 |

An unrelated sheet's changed merge does not affect the selected scope.
A separate test writes a real XlsxWriter workbook with relative
worksheet relationship target; the stored merge is resolved correctly.
All compared bytes remain unchanged. Duplicate/overlapping ranges and
unavailable selected sheets are rejected.

```sh
python -m pip install openpyxl==3.1.5 pandas==2.2.3 XlsxWriter==3.3.5
python -m unittest examples.test_xlsx_merge_receipt -v
```

Scope: trusted ordinary transitional XLSX ZIP, at most 8 MiB compressed,
64 MiB total expanded members, 1,000 member names, selected XML≤8 MiB,
UTF-8, and up to 512 non-overlapping canonical rectangular merges within
Excel grid bounds. It resolves an explicit internal worksheet
relationship and compares declarations without creating merged cell
objects across potentially large ranges. Not a general OOXML validator,
formula/content or visibility check, renderer, spreadsheet repair,
or judgment that merging is appropriate for a dataset.
