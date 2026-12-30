# The CSV kept its headers and row count, but lost the data

[pandas issue #73364](https://github.com/pandas-dev/pandas/issues/73364)
describes a short first record silently clearing values in later records
when a two-level header is read with the C engine. A reporter wants to
fix it; this is a separate receiver-side verification, not an upstream patch.

We tested six synthetic CSVs in pandas 2.2.3 and 3.1.2, using the real
C and Python readers, string projection, and actual CSV export. In both
versions all 12 outputs have the right literal headers and complete
ordered row roster. But the C engine loses two later nonempty cells
in each of the short-first and quoted/multiline fixtures. All six Python
engine outputs and four C outputs match.

The independent checker uses Python's standard CSV parser and a pinned
source digest. It supports exactly two header records, an explicit first
column index, distinct complete header pairs, unique ordered row keys,
and strict UTF-8. The source may omit trailing values, explicitly treated
as blank output cells. Delivery must be rectangular. It compares all
literal cells, including embedded newlines and leading zeros, without
printing cell contents. This is not general inference of header/index
layout, dtype equivalence, nor a distinction between absent and empty.

```sh
python -m examples.csv_multiheader_receipt source.csv delivered.csv --source-sha256 APPROVED_SHA256
python -m unittest examples.test_csv_multiheader_receipt
```

Use a digest independently calculated from the approved source, not a
newly selected candidate. Exit 0 means exact acceptance under this
contract; 1 means mismatch, 2 means unsupported input. Neither file is
modified. If a candidate is already corrupted, the checker detects the
difference; it does not reconstruct missing values.

## Prevent the observed loss before importing

For the explicitly declared trailing-absence-as-blank policy, a separate
standard-library command prepares a rectangular CSV, preserving literal
header pairs, row keys, quoted values, and embedded CR/LF. It verifies
the approved source pin and independently reviews all padded values before
creating the destination. The destination must not exist (including the
source itself); the command reads the output back and returns its digest.
It does not automatically overwrite or retry, and a failed write may
leave an incomplete new destination that should not be used.

```sh
python -m examples.csv_multiheader_pad source.csv padded.csv --source-sha256 APPROVED_SHA256
```

The six native fixtures are all accepted after padding, for both pandas
engines; original and padded CSV files represent the same literal cells
under the explicit blank policy. Verify the eventual producer delivery
against the original approved source, not just the padded file.

## A byte-identical CSV export can still hide a missing imported record

Padding solves the demonstrated short-record failure, not every reader
interpretation. Consider a rectangular source with two explicit headers:
```csv
Group,A,A
,qty,cost
r0,,
r1,1,2
```
Under this project's declared policy, r0 is a genuine data row with two
blank values. Both pandas engines in both tested versions instead
interpret the first all-blank-valued record as index-name metadata:
the frame has only r1 and index name r0. The resulting CSV export is
**byte-identical** to the approved original, and the CSV-only
receipt accepts it. Padding changes neither interpretation. A later
blank row and a nonblank first row are exact controls. This is a
format-interpretation ambiguity, not necessarily a pandas bug.

To verify or load the actual frame, use the optional pandas bridge:
```python
from examples.csv_multiheader_frame import load_frame, review_frame
frame = load_frame(source_bytes, approved_sha256)
receipt = review_frame(source_bytes, approved_sha256, frame)
assert receipt["matched"]
```

The explicit loader builds a MultiIndex from the two literal header
records and treats every subsequent record as data, with no inferred
index-name row. The receipt checks column pairs and their level names,
single unnamed index, ordered literal keys, and all literal values
before serialization. It uses the existing trailing-absence/blank-cell
policy and does not coerce nonmissing numeric values into strings.
On two versions, two engines, original/padded input, and three fixtures,
all 24 exports match bytes; eight frames lose r0. The explicit loader
preserves both rows in all three fixtures on both versions. This does not
claim a universal parser or preserve pandas dtype inference.

## Standalone and installed CLI

The development source now includes the same dependency-free padding and
CSV delivery checks in the BatchReceipt entry point. Build the portable
zipapp locally from this checkout; these options are not claimed for the
previous beta.2 release.

```sh
python scripts/build_zipapp.py --out batchreceipt-source.pyz
python batchreceipt-source.pyz --pad-multiheader-csv source.csv padded.csv --source-sha256 APPROVED_SHA256
python batchreceipt-source.pyz --verify-multiheader-csv source.csv padded.csv --source-sha256 APPROVED_SHA256
```

The original example commands remain compatibility entry points for the
same implementation. The installed console command uses the same two
options. Byte-identical source/portable results and installed execution
are covered by the CLI smoke tests; no pandas dependency is required for
these two operations. In-memory frame verification still requires pandas.

For a different one-header CSV format with an extra leading ID and per-column
missing-value rules, see [the explicit index and null-scope receipt](CSV-INDEX-NULL-RECEIPT.md).
It does not infer the index, and distinguishes literal dash IDs/values from
missing data in the explicitly declared column.

### Stream padded output, retain independent verification

Padding now consumes validated source rows directly into a UTF-8 byte
buffer using the same CRLF CSV writer. It no longer retains a complete
source row dictionary throughout generation and independent verification,
or builds a complete Unicode output before encoding it. Every source
row and duplicate identity is still checked; the resulting byte buffer
must pass the same independent literal delivery review before publication.

Compared with `f508c52`, 80,000 invented rows with five literal data
columns and an index (480,000 cells), mixed Chinese text, leading zeroes
and trailing absent cells produced exactly the same 1,562,249 output
bytes and complete receipt. Local Python 3.12 traced extra peak (inputs
already allocated) fell from 61,345,070 to 37,371,304 bytes, about
39% less; three-run median padding plus verification time fell from
1.150 s to 0.695 s. No general I/O throughput claim is implied.
An independent CRLF writer oracle verifies Unicode, embedded delimiters,
literal zeroes, trailing blank padding and late duplicate rejection.
