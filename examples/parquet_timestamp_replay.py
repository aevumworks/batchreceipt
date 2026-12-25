"""Replay exact timestamp delivery across a Parquet serialization resolution change."""
import json
from pathlib import Path
import tempfile

import pyarrow as pa
import pyarrow.parquet as pq

BASE = 1_700_000_000_000_000_000
VALUES = [BASE + x for x in (1, 2, 999, 1000, 1001)]
ALIGNED = [BASE + x for x in (0, 1000, 2000, 3000, 4000)]
SCALE = {"ns": 1, "us": 1000, "ms": 1000000, "s": 1000000000}


def table(values):
    return pa.table({"id": [f"row-{i+1}" for i in range(len(values))],
        "timestamp": pa.array(values, type=pa.int64()).cast(pa.timestamp("ns", tz="UTC"))})


def replay():
    cases = [
        ("native", VALUES, {"version": "2.6"}),
        ("strict_us", VALUES, {"version": "2.6", "coerce_timestamps": "us"}),
        ("lossy_us", VALUES, {"version": "2.6", "coerce_timestamps": "us", "allow_truncated_timestamps": True}),
        ("aligned_us", ALIGNED, {"version": "2.6", "coerce_timestamps": "us"}),
    ]
    rows = {}
    with tempfile.TemporaryDirectory() as directory:
        for name, values, options in cases:
            path = Path(directory) / (name + ".parquet")
            source = table(values)
            try:
                pq.write_table(source, path, **options)
            except pa.ArrowInvalid:
                rows[name] = {"write": "rejected"}
                continue
            f = pq.ParquetFile(path)
            schema = f.schema_arrow
            read = f.read()
            ids = read["id"].to_pylist()
            unit = schema.field("timestamp").type.unit
            ns = [v * SCALE[unit] for v in read["timestamp"].cast(pa.int64()).to_pylist()]
            expected = dict(zip(source["id"].to_pylist(), values))
            rows[name] = {"write": "success", "unit": unit,
                "metadata_rows": f.metadata.num_rows,
                "decoded_rows": len(ns), "ids_match": set(ids) == set(expected),
                "distinct_timestamps": len(set(ns)),
                "changed_rows": sum(t != expected[k] for k,t in zip(ids,ns))}
    return rows


if __name__ == "__main__":
    result = replay()
    print(json.dumps(result,indent=2,sort_keys=True))
    assert result["native"]["changed_rows"] == 0
    assert result["strict_us"] == {"write": "rejected"}
    assert result["lossy_us"]["changed_rows"] == 4
    assert result["lossy_us"]["distinct_timestamps"] == 2
    assert result["aligned_us"]["changed_rows"] == 0
