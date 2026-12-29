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
