# Null is not the empty string in a typed export

A successful CSV-to-Parquet conversion can retain all row keys and the
same string schema but erase a distinction in the approved data. In a
local PyArrow 25.0.1 replay, the CSV contained six invented rows: unquoted
empty, quoted empty, unquoted NULL, quoted NULL, NA and two spaces.
The declared null tokens were empty and NULL; the intended policy treats
quoted tokens as text.

| CSV options `strings_can_be_null` / `quoted_strings_can_be_null` | First four decoded values | Changed reference rows |
| --- | --- | --- |
| false / false | "", "", "NULL", "NULL" | 1, 3 |
| true / true | null, null, null, null | 2, 4 |
| true / false | null, "", null, "NULL" | none |

Each table had six identical string row IDs and the same string field
type, and each was actually written to Parquet then read back. The last
policy is correct **for this declared contract**, not every CSV. This is
a producer-option distinction, not a PyArrow bug.

For your own trusted settled local artifact, retain an independently
approved UTF-8 JSON reference with exactly the declared key and field:

```json
[{"id":"001","text":null},{"id":"002","text":""},{"id":"003","text":"NULL"}]
```

```sh
python examples/parquet_text_receipt.py approved.json delivered.parquet --key id --field text
```

The receipt matches literal text (including whitespace and newlines)
and JSON null without coercion, allows row reordering, refuses repeated
or blank keys, detects missing/extra rows and reports record positions
rather than values. Exit 0 matches, 1 differs, 2 is unavailable. Limits:
4 MiB reference, 64 MiB artifact, 100,000 rows and 64 MiB declared
uncompressed data for the selected flat string columns. These are
ordinary-input limits, not an adversarial-file sandbox. Requires the
optional PyArrow dependency. Other fields and Parquet physical encoding
are not checked. Source-tree example; not in the existing beta.2 release.

```sh
python -m unittest discover -s examples -p test_parquet_text_receipt.py -v
```
