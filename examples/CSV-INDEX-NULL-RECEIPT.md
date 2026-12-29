# An inferred CSV index can change the null policy

[pandas #73365](https://github.com/pandas-dev/pandas/issues/73365)
reports a Python-engine assertion with dict `na_values` when data rows
contain one more field than the header and pandas infers the leading index.
With optimized Python (assertions disabled), the same unsupported case
can instead raise TypeError. The original reporter intends to work on that fix. This independent
delivery experiment is not an upstream patch.

Actual pandas 2.2.3 and 3.1.2, three fictional CSV inputs, two engines
and three options yield 36 imports. The inputs include a literal dash
in the ID and in another column, a quoted Chinese ID with a comma,
embedded newlines, blanks, whitespace and leading-zero IDs.

| Variant | Result (both versions) |
| --- | --- |
| Inferred leading index, per-column dict | C: 6 exact; Python: 6 explicit AssertionErrors |
| Inferred leading index, global list | 8 exact; 4 successful but wrong |
| Declared index header, explicit index_col, per-column dict | 12 exact |

Simply replacing the per-column dictionary with a global list can turn
a real ID `-` and an ordinary field `-` into null. That is not the
desired workaround for such input. Supply an independently specified
schema and make the leading index explicit.

For example, source.csv:

```csv
a,b
-,1,-
y,-,4
```

Approved plan.json:

```json
{"index_name":"id","columns":["a","b"],"null_values":{"a":["-"]}}
```

The independent literal parser declares one leading, unique, nonempty
ID field not named in the source header. Each row must have exactly that
one additional field. Only declared per-column markers are null; text
and empty strings in all other positions retain their original spelling.
Markers match literal field contents regardless of quoting.
There is no index inference, numerical conversion, default missing-value
list, or silently truncated row.

Normalize the header in memory, preserving all raw parsed field values:

```python
from examples.csv_index_null_receipt import normalize_header
from pathlib import Path
import hashlib, json, io, pandas as pd

source = Path("source.csv").read_bytes()
plan = json.loads(Path("plan.json").read_text(encoding="utf8"))
# In real use, obtain this digest from the approved source independently.
normalized = normalize_header(source, plan, hashlib.sha256(source).hexdigest())
frame = pd.read_csv(io.BytesIO(normalized), index_col=plan["index_name"],
                    dtype=str, keep_default_na=False, na_values=plan["null_values"])
```

The read-only receipt compares an independently approved original CSV
and plan with a separately collected observation of literal columns,
ordered index identities and cells. For the sample, observation.json
is:

```json
{"columns":["a","b"],"index":["-","y"],"values":[["1","-"],[null,"4"]]}
```

```sh
python -S -B -m examples.csv_index_null_receipt source.csv plan.json observation.json \
  --require-source-sha256 <approved-source-digest> \
  --require-plan-sha256 <approved-plan-digest>
```

Exit 0 indicates matching literal table; 1 indicates a mismatch; 2
indicates invalid or unsupported evidence. Columns, ordered IDs and
values are checked, not DataFrame index naming or dtype metadata.
The sample's explicit normalized import also verified the chosen index
name. No files are modified or field values printed by the reviewer.
This is a narrow ordinary UTF-8 comma-delimited, one-header, one-leading-
index contract, not a general CSV repair algorithm or an assertion that
every pandas format or null policy works.

```sh
python -m pip install pandas==3.1.2
python -B -m unittest examples.test_csv_index_null_receipt -v
```


## Standalone and installed CLI

The development source, single-file zipapp and installed wheel share the
same receipt implementation. Normalize into an exclusive new path:

```sh
python batchreceipt.py --normalize-index-csv source.csv plan.json explicit.csv \
  --require-source-sha256 <approved-source-digest> \
  --require-plan-sha256 <approved-plan-digest>

python batchreceipt.py --verify-index-csv source.csv plan.json observation.json \
  --require-source-sha256 <approved-source-digest> \
  --require-plan-sha256 <approved-plan-digest>
```

Use the same flags with the development zipapp or installed `batchreceipt`.
The normalizer checks exact source/plan hashes, preserves parsed field
contents and refuses an existing output. It does not rewrite the source.
The reviewer remains read-only. The former example CLI is compatible.
These are development commands, not a statement about the beta.2 release.
