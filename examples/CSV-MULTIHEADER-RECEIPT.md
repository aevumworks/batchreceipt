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
