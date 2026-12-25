# A valid Parquet file can preserve row IDs while losing timestamp precision

An event dataset can have the correct row count and unique identifiers
after serialization while the timestamp associations are no longer
exact. The [PyArrow 25.0 Parquet documentation](https://arrow.apache.org/docs/25.0/python/parquet.html)
describes resolution coercion, including an explicit option to allow
truncation. That option can be legitimate when the downstream contract
only needs microsecond precision; it is not exact nanosecond delivery.

```sh
python -m pip install pyarrow==25.0.1
python examples/parquet_timestamp_replay.py
python -m unittest discover -s examples -p test_parquet_timestamp_replay.py -v
```

The actual replay uses PyArrow 25.0.1 / CPython 3.12.16 to write
four small fictional files. The independent reference has five stable
row IDs with UTC timestamps at a fixed integer epoch in nanoseconds,
offset by 1, 2, 999, 1000, and 1001 ns. The aligned positive control
uses offsets 0, 1000, 2000, 3000 and 4000 ns. It reads actual Parquet
metadata and decoded integer timestamp counts at the stored resolution
and converts them to nanoseconds using exact integer arithmetic.

| Writer configuration | Write | Stored unit | Rows / IDs | Changed timestamp rows | Distinct times |
|---|---|---|---|---:|---:|
| Native 2.6 | success | ns | 5 / all | 0 | 5 |
| Strict microsecond coercion | rejected | — | — | — | — |
| Explicitly allowed truncation | success | us | 5 / all | 4 | 2 |
| Microsecond-aligned control | success | us | 5 / all | 0 | 5 |

Two runs gave identical output. The actual integration test passed.
This does not imply PyArrow is faulty: the lossy case is explicitly
requested. It illustrates why the delivery receipt needs the
independent expected timestamps and stable row identity, not just
Parquet readability, schema precision or row counts. A narrower
representation may preserve the exact instants of aligned inputs,
as the control demonstrates. The replay does not infer timezone
semantics, data provenance, intended accuracy, or business meaning.
