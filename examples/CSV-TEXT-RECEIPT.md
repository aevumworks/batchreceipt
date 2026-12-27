# Exact CSV text delivery after a successful structural receipt

CSV record counts and header checks cannot specify the values in
individual fields. A local producer can preserve record identity and
column counts while normalizing the text in one field. Whether that is
acceptable depends on the consumer's declared contract.

## Reproduce the distinction

```sh
python -m unittest discover -s examples -p test_csv_text_receipt.py -v
```

The fixture contains two invented data records, one multiline note
containing CRLF and one intentionally blank status. Actual Python CSV
read/write produces two variants: newline-preserving input and universal
newline translation. The producer returns 0, and the BatchReceipt core
accepts both against identical ordered headers and two data records.
The same experiment was separately rerun with the downloaded
[public beta.2 portable artifact](https://github.com/aevumworks/batchreceipt/releases/tag/v0.1.0-beta.2)
after independently checking its published SHA-256.

| Output | Structural artifact status | Exact text review |
| --- | --- | --- |
| Preserve | ok | matches all selected fields |
| Normalize | ok | record 1, note field changed |

The independently retained approved CSV remains unchanged. This is a
deliberate producer policy difference, not a CSV parser defect or a
false claim that the core promises content identity. See also
[ByteBoundary's native line-source study](https://github.com/aevumworks/byteboundary/blob/c114f3a7d68d4c205c822c3acb0e3c3e74846459/CSV-LINE-REPLAY.md)
for the relationship between byte chunks and CSV record/field boundaries.

## Check your own export

For an independently approved source and a delivery that must retain
some text fields by a stable unique row key:

```sh
python examples/csv_text_receipt.py approved.csv delivered.csv --key id --field note --field status
```

This compares selected fields exactly, including empty values, whitespace
and embedded newline characters. It accommodates column and row reordering,
requires each key to be nonblank and unique, flags missing or unexpected
rows, and reports changed field names and data-record positions (not
physical line numbers, record keys or raw cell contents). Other columns
are intentionally not checked. Uses the standard comma dialect, strict
UTF-8 with optional initial BOM, a 4 MiB limit per input and at most
100,000 data records. No files are modified. Exit 0 means selected text
and row identity match; exit 1 means changes; exit 2 means comparison
unavailable. It does not validate numbers, functions, CSV formatting
equivalence beyond parsed strings, or the validity of the approved data.
This is a source-tree example, not included in the existing beta.2 wheel.

## Same row count and literal identifiers, wrong joined payload

The [native SQLite collation replay](sqlite_collation_join_replay.py)
uses a deliberately authored roster of 16 distinct identifier strings
and an independently authored payload for each. A scalar SQL lookup
with a deterministic first-match rule can hide the multiple matches
caused by a different comparison policy. All input rows are still
exported, with the original literal key and identifier.

```sh
python -B -m examples.sqlite_collation_join_replay
python -B -m unittest discover -s examples -p test_sqlite_collation_join_replay.py -v
```

Actual Python SQLite 3.55.0 produced these three CSV files in a new
BatchReceipt stage. The process and structural acceptance exited 0,
and the exact stage had no unexpected or missing files.

| Explicit lookup collation | Expected/actual rows | Structural receipt | Exact text receipt |
| --- | --- | --- | --- |
| BINARY | 16/16 | ok | exit 0 |
| NOCASE | 16/16 | ok | exit 1 — records 2,3,4 |
| RTRIM | 16/16 | ok | exit 1 — records 6,7 |

The independent stable row key and original identifier both match in
all 16 rows. Only the associated payload changes. This is why preserving
identifiers or counts alone does not establish the right relationship.
The [DigitWitness native collation audit](https://github.com/aevumworks/digitwitness/blob/70f233c437644023de868031e841ddfc17d52804/sqlite-collation-audit.mjs)
separately demonstrates the 16/28/22 raw same-roster join cardinalities
on the same literal-string fixture. The scalar lookup deliberately
collapses that cardinality to make a wrong result appear complete;
it is not recommended as a way to fix a join.

For a real approved export, declare the independent row key and the
payload field together in the text receipt, not just the identifier.
The source fixture stays unchanged. All databases are disposable and
in memory; neither product accesses a user's database or prescribes a
collation for a business rule. This is a source-only synthetic replay,
not a field error-rate measurement.

## One-to-one validation can pass with an unintended NULL match

[pandas documents its null-key matching policy](https://pandas.pydata.org/docs/reference/api/pandas.merge.html):
null keys on opposing sides may match, unlike ordinary SQL equality.
This is not a defect. The appropriate policy depends on the independently
approved relationship.

```sh
python -B examples/pandas_null_join_replay.py
python -B -m unittest discover -s examples -p test_pandas_null_join_replay.py -v
```

The native replay uses pandas 2.2.3 and SQLite 3.55.0 with five
invented source IDs, including a typed missing key, a literal empty
string, literal "NA", a normal key and an unmatched normal key.
Both pandas merges run with `validate="one_to_one"`. Ordinary SQL
`=` and a deliberately null-safe SQLite `IS` lookup are independent
comparison policies. The approved CSV is authored separately under
the ordinary equality policy; the separate lookup-kind column
preserves the difference between missing and literal empty text.

| Lookup policy | Rows | Structural receipt | Row-grain receipt | Exact selected text |
| --- | ---: | --- | --- | --- |
| SQLite equality | 5 | pass | pass | pass |
| SQLite null-safe equality | 5 | pass | pass | record 2 changed |
| pandas default left merge | 5 | pass | pass | record 2 changed |
| pandas left merge with null lookup rows removed | 5 | pass | pass | pass |

The second and third output attach a payload to the missing key, while
all IDs and original key fields remain intact. The literal empty and
"NA" keys still match their explicit lookup rows. Filtering the
right-side null keys is a control for **this** left-join equality
contract, not a universal rule for joins. For your own export, retain
an independently approved expected match/payload column pair in the
text receipt. Row-grain checks alone establish neither the matching
policy nor associated values. This is typed in-memory input; CSV
import null coercion is a separate issue. Nothing reads user data or
modifies the approved fixture.
