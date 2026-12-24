# A copied Excel date serial is not necessarily the same date

For archive reporting, dates must be compared as interpreted dates,
rather than raw spreadsheet serial numbers. The
[Excel date-system documentation](https://support.microsoft.com/en-us/excel/date-systems-in-excel)
describes the 1900 and 1904 systems and their 1,462-day offset.

The optional read-only receipt compares explicitly selected stored
date cells against independently supplied ISO calendar dates. For a
fictional worksheet:

```sh
python -m pip install openpyxl==3.1.5
python examples/xlsx_date_value_receipt.py report.xlsx --sheet Archive --expect B2=2026-02-01
```

Repeat --expect for up to 100 distinct cells. Choose independently
verified cell identities; this is not a row-key matching tool and
cannot handle reordered records automatically. The report contains
the workbook's reported date system and statuses by cell, not source
date values. It accepts date objects and midnight naive datetimes
from 1904-01-02 onward. Formula cells, text dates, ordinary numbers,
time-of-day values and earlier dates are unsupported. In particular
it does not try to reconstruct the fictional 1900 leap date, infer
whether a number is meant as a date, recalculate formulas or validate
all of a workbook. It reads only a small trusted workbook in read-only
mode and does not modify it.

Exit 0 means every selected date matched; 1 means a mismatch or an
unsupported cell; 2 means the comparison could not be completed.

## Actual XlsxWriter/openpyxl replay

Using XlsxWriter 3.3.5, three tiny fictional archive workbooks were
written and read with openpyxl 3.1.5. The independently expected date
is 2026-02-01. In the third workbook the first workbook's raw serial
was deliberately copied into a 1904-system date-formatted cell.

| Fixture | Raw worksheet XML serial | Date system | Re-read calendar date | Receipt |
| --- | ---: | ---: | --- | --- |
| Correct old epoch | 46054 | 1900 | 2026-02-01 | match |
| Correct new epoch | 44592 | 1904 | 2026-02-01 | match |
| Unconverted copied serial | 46054 | 1904 | 2030-02-02 | mismatch |

The first and last raw serials agree but represent different dates;
the two correct dates have different serials. This is a controlled
replay of documented date-system behavior, not a claim that either
library or Excel always copies date cells incorrectly. The actual
test also rejects a formula even when its saved numeric value looks
like the desired serial, and verifies workbook hashes are unchanged.

```sh
python -m pip install openpyxl==3.1.5 XlsxWriter==3.3.5
python -m unittest discover -s examples -p test_xlsx_date_value_receipt.py -v
```

For a month-membership or row-identity audit, use the relevant
BatchReceipt CSV examples with independently verified row keys.
This check is a narrower precondition on the stored calendar value.
