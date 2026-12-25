# A stored formula is not a stored result

For spreadsheet consumers that read cached cell values without
recalculating the workbook, a correct formula alone does not establish
the expected delivered result. XlsxWriter documents its
[default formula cache behavior](https://xlsxwriter.readthedocs.io/working_with_formulas.html),
and openpyxl documents [data_only](https://openpyxl.readthedocs.io/en/stable/tutorial.html).

An actual synthetic workbook with A1=2 and A2=3 was generated using
XlsxWriter 3.3.5 and read with openpyxl 3.1.5. The independently intended
ordinary formula at B1 was `=SUM(A1:A2)` and its expected cached integer
was 5. The ZIP worksheet XML was checked independently.

| Output | Formula | Cached value | Acceptance |
| --- | --- | --- | --- |
| Explicit correct cache | matches | 5 | pass |
| Writer default cache | matches | 0 | reject |
| Explicit stale cache | matches | 9 | reject |
| Correct cached workbook resaved with an unrelated edit by openpyxl | matches | absent | reject |
| Different formula with correct cache | differs | 5 | reject |

These are synthetic, independently specified controls, not a native
Excel recalculation experiment or a bug report against either library.
A workbook intended to recalculate on opening may legitimately omit
the cache; only use this receipt where a stored result is required.

Save an independent expected contract, for example:

    [{"sheet":"Data","cell":"B1","formula":"=SUM(A1:A2)","value":5}]

Then run:

    python examples/xlsx_formula_cache_receipt.py delivered.xlsx expected.json

The local read-only checker uses openpyxl's two modes separately; it
never calculates formulas, opens external links, launches Excel, or
writes workbooks. It requires both the ordinary formula string and
stored numeric value to match. Its deliberately limited contract is
1–128 unique cells, rows up to 10,000, and integer expected values
within the exact binary64 safe-integer range. Dates, text, Boolean
values, array formulas and formula equivalence are not supported;
an observed equal numeric integer or float is accepted. Status fields
distinguish absent cache, unsupported type, different value and
different formula. No actual formula strings or cache values are
printed; sheet names and cell addresses may be sensitive. A match
does not establish that the stored value was calculated correctly
or independently approved. Exit 0 matches, 1 differs, 2 is unavailable.

    python -m unittest discover -s examples -p test_xlsx_formula_cache_receipt.py -v
