# Stream literal CSV fields into a verified workbook

[Pandas issue #34710](https://github.com/pandas-dev/pandas/issues/34710)
documents the conflict between column-major Excel export and
XlsxWriter's row-sequential constant-memory mode. In a pinned
pandas 2.2.3 / XlsxWriter 3.3.5 / openpyxl 3.1.5 experiment, all nine
workbooks have the expected sheet dimensions and headers. A native
reader nevertheless found missing data:

| Data rows × columns | Normal pandas | Pandas + XlsxWriter constant_memory | Direct row-major writer |
| --- | ---: | ---: | ---: |
| 5 × 3 | 15/15 | 7/15 | 15/15 |
| 128 × 6 | 768/768 | 133/768 | 768/768 |
| 1500 × 8 | 12000/12000 | 1507/12000 | 12000/12000 |

All missing counts refer solely to these fictional fixtures. The
row-major control writes explicit integer/text values with the same
XlsxWriter constant-memory option. No measured process memory or
performance claim; no upstream fix is claimed.

## Current-version calibration: pandas 3.1.2

On 2026-12-29 the unchanged [experiment](xlsx_row_major_replay.py)
(SHA-256 `afd22d8769266ef9d59c291f6dd60de5ac67bcdb6fe512e964de489e1d311bab`)
ran in a fresh CPython 3.12.16 environment with pandas 3.1.2,
XlsxWriter 3.3.5 and openpyxl 3.1.5. All nine observed case rows were
identical to the older pandas 2.2.3 result, including dimensions, present,
empty and typed mismatch counts. The [separate native record](xlsx-row-major-observed-pandas-3.1.2.json)
shows 11,136 missing out of 12,783 data cells across the three
constant-memory pandas fixtures; both controls match every expected
literal field. This is current-version calibration of a known limitation,
not a new pandas issue or a performance measurement.

In a new virtual environment:

```sh
python -m pip install pandas==3.1.2 XlsxWriter==3.3.5 openpyxl==3.1.5
python -B examples/xlsx_row_major_replay.py
```

The [tagged pandas formatter](https://github.com/pandas-dev/pandas/blob/v3.1.2/pandas/io/formats/excel.py)
still yields body cells down each column, whereas
[XlsxWriter constant memory](https://xlsxwriter.readthedocs.io/working_with_memory.html)
requires sequential rows. Either use normal pandas mode if memory permits,
or write each complete row directly to the worksheet in order. Read the
result independently and compare the expected values and types, not only
the header and shape. The following literal CSV converter is narrower
than a general DataFrame/styled-workbook export.

## Try an actual literal-text CSV conversion

Install the two pinned dependencies in an isolated environment:

```sh
python -m pip install XlsxWriter==3.3.5 openpyxl==3.1.5
python -B -m examples.csv_literal_xlsx write examples/csv-literal-demo.csv new-report.xlsx --require-csv-sha256 8425acbc1f6c4abcfdf751450ec415487afb8034bd17c42d4fbd6095547fa617
python -B -m examples.csv_literal_xlsx verify examples/csv-literal-demo.csv new-report.xlsx --require-csv-sha256 8425acbc1f6c4abcfdf751450ec415487afb8034bd17c42d4fbd6095547fa617
```

The included source contains leading-zero identifiers, empty strings,
formula-looking text, Unicode, quoted newlines, spaces and URL
strings. All fields are written as literal text in one sheet called
Data; there is deliberately no numeric, date, formula or hyperlink
inference. Independent openpyxl read-only validation checks every
row and actual string cell, including empty strings, ignoring the
declared worksheet dimensions as a bound. The separate verify
command needs only openpyxl. This is not a full workbook security,
schema, styling, calculation, hyperlink or hidden metadata audit.

For your own UTF-8 comma-delimited CSV, use an independently retained
SHA-256 of the exact source bytes. One way to compute it is:

```sh
python -c "import hashlib; from pathlib import Path; print(hashlib.sha256(Path('input.csv').read_bytes()).hexdigest())"
```

The writer snapshots the approved source, accepts a nonempty
rectangular table of at most 100,000 rows, 128 columns and 1,000,000
cells (32 MiB input). Unsupported control characters, cells exceeding
Excel's string length, malformed/ragged or unverified input are
rejected. Ordinary CRLF **record separators** are supported, as are LF
and tab within quoted fields. Embedded CR/CRLF and escape-shaped literal
text such as `_x000D_` are refused in both modes until independently
verified spreadsheet semantics are available. XlsxWriter encodes these
using SpreadsheetML escapes; the pinned openpyxl reader can expose raw
escape spellings instead. An openpyxl-created workbook can also return
the original literal spelling without demonstrating Microsoft Excel
semantics. Actual openpyxl 3.1.5 output also differs with the XML
writer: lxml preserves embedded carriage returns via character
references; the pure-Python serializer can write literal CR bytes
that the XML parser normalizes. Hosted Windows tests observed CRLF
inside a cell return as two LF characters. This is why matching or
normalizing one reader's text cannot establish the contract. See [Microsoft’s ST_Xstring implementation
notes](https://learn.microsoft.com/en-us/openspecs/office_standards/ms-oi29500/d34ae755-c53f-4a44-a363-c6dd3ee018a4).
No silent newline or escape normalization is performed. It streams rows through XlsxWriter constant-memory mode
and verifies the staged workbook before an exclusive same-directory
hard-link publication. Existing output is never overwritten. A
filesystem that cannot support the exclusive hard link fails with no
fallback to a partial copy. Trusted ordinary local files and a
writable output directory only; no symlink/reparse-point source or
hostile filesystem guarantee. The writer never modifies the CSV.

The receipt returns exact source and artifact digests and dimensions,
not cell contents. Exit 0 means match, 1 means literal comparison
mismatch, and 2 means unavailable or invalid input. Compare the
artifact digest independently when transferring the result. A data
cell that is a formula rather than literal text is explicitly rejected
even when the formula spelling matches.

Native tests cover 24,582 literal cells, invalid CSV inputs, false
worksheet dimensions, wrong stored types, an existing destination and
a simulated destination appearance immediately before publication.
The separate [row-major experiment](xlsx-row-major-observed.json)
can be replayed with the pinned pandas package:

```sh
python -B examples/xlsx_row_major_replay.py
```

## Two independent readers disagree on identical workbook bytes

Replay the same 17 fictional source fields through three native writer
modes, then read each artifact with openpyxl and python-calamine. This
is a separately pinned experiment, not a required dependency for the
literal writer or a claim about a desktop Excel display.

```sh
python -m pip install XlsxWriter==3.3.5 openpyxl==3.1.5 lxml==6.1.1 python-calamine==0.6.1
python -B -m examples.xlsx_xstring_replay > observed-xstring.json
```

The [recorded 102 comparisons](xlsx-xstring-observed.json), using
lxml for the openpyxl writer, give exact string matches:

| Native writer | openpyxl | Calamine |
| --- | ---: | ---: |
| XlsxWriter inline (constant memory) | 10/17 | 16/17 |
| XlsxWriter shared strings | 13/17 | 16/17 |
| openpyxl inline (write only) | 16/17 | 12/17 |

The workbook is unchanged between the two readers. For example,
XlsxWriter encodes an embedded CR as `_x000D_`; Calamine restores the
CR, while openpyxl exposes the escape spelling. Conversely an
openpyxl-generated unescaped literal `_x000D_` is read as a CR by
Calamine and remains literal in openpyxl. Both readers disagree with
the intended nested-escape value in the XlsxWriter fixtures.
The openpyxl inline writer also has a distinct empty-cell result
(`None` versus an empty string). Neither a majority vote nor
automatic escape decoding establishes the approved source contract.
The fictional report includes XML-text spellings, cell kinds, exact
reader results and per-field comparisons; the production verification
receipt still omits private values. All nine fields in the current
supported subset agree under both readers of the XlsxWriter inline
artifact. Calamine's returned grid is not a replacement for the
production checks on actual cells and row coverage. The unsupported
subset remains rejected; no desktop Excel test was run.


## Optional desktop line-feed compatibility diagnostic

For desktop handover, Microsoft [lists 253 line feeds per cell](https://support.microsoft.com/en-us/excel/excel-specifications-and-limits),
independently of its character limit. The stored-text contract cannot
establish desktop UI compatibility. Add `--excel-lf-diagnostic` to either
`write` or `verify` to include a separate aggregate in a successful receipt:

```json
{"documented_limit_per_cell":253,"max_line_feeds":1000,
 "cells_over_limit":2,"within_documented_limit":false,
 "first_over_limit_cells":[{"row":4,"column":2,"line_feeds":254},
                           {"row":5,"column":2,"line_feeds":1000}],
 "locations_truncated":false}
```

These fields describe the decoded CSV cell content independently checked
in the workbook, not a count of physical CSV newlines. The first 16
over-limit cell locations are reported in row-major order, using
one-based row and column numbers including the header; the total count
is exact and `locations_truncated` indicates omitted locations. No
field value is printed. The optional
diagnostic does not alter the default receipt, change the literal match
verdict or exit code, split or truncate fields, or modify the source.
Only the documented line-feed limit is assessed; a positive result
is not a guarantee of desktop Excel compatibility.

Actual XlsxWriter 3.3.5 / openpyxl 3.1.5 controls with 252, 253, 254
and 1,000 LF characters **inside one quoted field** preserved every
character and passed the literal contract. The latter two exceed the
documented limit. A separate 300-record CRLF-delimited source passed
all 600 fields with zero embedded LFs. No desktop Excel import or
rendering test was run. The native regression verifies the distinct
literal and compatibility results, including the unchanged default
receipt, and never writes back to the source or verified artifact.
