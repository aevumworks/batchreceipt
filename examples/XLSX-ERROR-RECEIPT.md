# Do stored XLSX error cells disappear during export?

A CSV export can preserve every row while silently replacing an Excel
error cell with an empty field. Before exporting a trusted workbook,
use an explicit worksheet and bounded cell range:

```sh
python -m pip install openpyxl==3.1.5
python examples/xlsx_error_receipt.py report.xlsx --sheet Report --range B2:B17
```

Exit 0 means no **stored error cells** were found in the selected range.
Exit 1 identifies their coordinates (without cell values); exit 2
means the comparison could not be made. Blank cells and literal text
that spells an error are not typed error cells. This example reads at
most a 32 MiB input file, covers up to 20,000 selected cells and row
100,000, and assumes locally trusted, ordinary XLSX files. It is not a
resource sandbox. It reads the cached values and never recalculates,
changes or uploads the workbook. A missing or stale formula cache,
incorrect result, or error elsewhere is **not** ruled out by exit 0.

## Actual offline replay

With pandas 2.2.3, openpyxl 3.1.5 and XlsxWriter 3.3.5, the fixture
stores seven synthetic formula-error caches, seven matching literal
strings, one blank, and one ordinary value. Each of three
read_excel/to_csv round trips preserves all 16 rows:

| Import configuration | Error labels retained | Literal labels retained |
| --- | ---: | ---: |
| Default | 0/7 | 6/7 |
| dtype=str, keep_default_na=False | 0/7 | 7/7 |
| dtype=str, na_filter=False | 0/7 | 7/7 |

All seven typed errors become empty CSV fields, like the genuine blank.
The independent source check identifies B2, B4, B6, B8, B10, B12 and
B14. The experiment deliberately writes cached errors instead of running
an Excel calculation engine; the installed pandas reader intentionally
maps typed error cells to missing values. This is not a claim of an
Excel or pandas bug. A row-count or string-type check alone cannot
recover the lost distinction.

```sh
python -m pip install openpyxl==3.1.5 XlsxWriter==3.3.5 pandas==2.2.3
python -m unittest discover -s examples -p test_xlsx_error_receipt.py -v
```
