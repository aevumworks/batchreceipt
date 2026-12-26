# Exact Parquet decimal values and declared scale are separate contracts

A delivered table can have the same row IDs and a decimal128 column
with the expected precision and scale, yet contain values lost at an
earlier binary-float conversion. Numeric equality also does not imply
the fixed-scale schema was preserved.

Actual PyArrow 25.0.1 wrote six invented exact values at decimal128(25,4)
and a second candidate via binary64 followed by native Arrow cast back
to that same declared decimal type (explicitly allowing truncation).
All six records and all IDs survived. Three values changed:

| Approved value | After float bridge |
| --- | --- |
| 9007199254740993.0000 | 9007199254740992.0000 |
| 123456789012345.6789 | 123456789012345.6719 |
| -9007199254740993.0001 | -9007199254740994.0000 |

The other three values 0.0001, 1.2000, and 0.0000 matched in this
specific fixture. Exact Arrow decimal input reordered by row ID passed;
widening to decimal128(26,5) or decimal128(27,4) preserved all six numeric
values but failed the independent schema contract. A missing ID, a
null decimal and an extra ID were identified separately. This is
observed conversion behavior, not a report of an Arrow defect.

## Use the approved independent CSV

Create a UTF-8 CSV with literal unique text row IDs and canonical
decimal strings of the declared fixed scale, for example:

```csv
id,amount
001,9007199254740993.0000
002,0.0001
```

```sh
python examples/parquet_decimal_receipt.py approved.csv delivered.parquet --key id --expected-column amount --decimal-column result --precision 25 --scale 4
```

The read-only checker requires an independently declared decimal128
precision 1–38 and scale 0–18 (not greater than precision), exact
numeric values by rational comparison, and exact stable ID
membership. The candidate decimal type's width, precision and scale
are reported separately. Zero rows, blank or duplicate IDs,
noncanonical decimal strings, negative-zero references, null approved
values and unsupported schemas are rejected. The size limits are
1 MiB CSV, 64 MiB Parquet and 100,000 rows. Use only trusted local
files; compressed file size is not a decompression resource guarantee.
The report contains row positions and statuses, not the input IDs or
values. Exit 0 requires exact values and schema, 1 a mismatch, and 2
invalid/unavailable review. It does not infer whether the approved
values were correct, apply a monetary rounding policy, or repair
lost precision.

```sh
python -m unittest discover -s examples -p test_parquet_decimal_receipt.py -v
```

The optional real writer test requires PyArrow; the rich Linux CI job
explicitly requires it to execute.
