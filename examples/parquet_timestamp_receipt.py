"""Compare exact UTC epoch nanoseconds by independently approved stable row ID."""
import argparse
import csv
import json
from pathlib import Path
import re

MAX_ROWS = 100000
SCALE = {"ns": 1, "us": 1000, "ms": 1000000, "s": 1000000000}


def source(path, key, value):
    if Path(path).stat().st_size > 1024*1024:
        raise ValueError("reference too large")
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        fields = next(reader, None)
        if not fields or len(fields) != len(set(fields)) or not {key, value} <= set(fields):
            raise ValueError("invalid reference headers")
        ki, vi = fields.index(key), fields.index(value)
        rows = {}
        for number, row in enumerate(reader, 1):
            if len(row) != len(fields) or number > MAX_ROWS:
                raise ValueError("invalid reference row")
            k, raw = row[ki], row[vi]
            if not k.strip() or k in rows or not re.fullmatch(r"-?[0-9]{1,32}", raw):
                raise ValueError("invalid reference key or integer nanoseconds")
            rows[k] = number, int(raw)
    if not rows:
        raise ValueError("empty reference")
    return rows


def target(path, key, value):
    import pyarrow as pa
    import pyarrow.parquet as pq
    if Path(path).stat().st_size > 64*1024*1024:
        raise ValueError("candidate too large")
    file = pq.ParquetFile(path)
    try:
        schema = file.schema_arrow
        if (len(schema.names) != len(set(schema.names)) or not {key, value} <= set(schema.names)
                or file.metadata.num_rows > MAX_ROWS):
            raise ValueError("unsupported schema or size")
        kt, vt = schema.field(key).type, schema.field(value).type
        if not (pa.types.is_string(kt) or pa.types.is_large_string(kt)):
            raise ValueError("expected literal text row key")
        if not pa.types.is_timestamp(vt) or vt.tz != "UTC" or vt.unit not in SCALE:
            raise ValueError("expected an explicit UTC timestamp")
        table = file.read(columns=[key, value])
        if table.num_rows != file.metadata.num_rows:
            raise ValueError("decoded row count inconsistent")
        rows = {}
        ids = table[key].to_pylist()
        stamps = table[value].cast(pa.int64()).to_pylist()
        for number, (k, stamp) in enumerate(zip(ids, stamps), 1):
            if not isinstance(k, str) or not k.strip() or k in rows:
                raise ValueError("missing or duplicate candidate key")
            rows[k] = number, None if stamp is None else stamp*SCALE[vt.unit]
        return rows, vt.unit
    finally:
        file.close()


def review(reference, artifact, *, key, epoch_column, timestamp_column):
    if key in (epoch_column, timestamp_column):
        raise ValueError("key and value columns must differ")
    before = source(reference, key, epoch_column)
    after, unit = target(artifact, key, timestamp_column)
    issues = []
    for k, (number, expected) in before.items():
        if k not in after:
            issues.append({"reference_row": number, "status": "missing"})
        else:
            row, observed = after[k]
            if observed != expected:
                issues.append({"reference_row": number, "parquet_row": row,
                               "status": "null_timestamp" if observed is None else "timestamp_mismatch"})
    issues.extend({"parquet_row": row, "status": "extra"} for k,(row,_) in after.items() if k not in before)
    return {"matched": not issues, "reference_rows": len(before), "decoded_rows": len(after),
            "stored_unit": unit, "issues": issues}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference")
    p.add_argument("parquet")
    p.add_argument("--key", required=True)
    p.add_argument("--epoch-column", required=True)
    p.add_argument("--timestamp-column", required=True)
    a = p.parse_args(argv)
    try:
        import pyarrow
    except ImportError:
        p.exit(2, "Optional PyArrow dependency required\n")
    try:
        result = review(a.reference,a.parquet,key=a.key,epoch_column=a.epoch_column,
                        timestamp_column=a.timestamp_column)
    except (OSError,ValueError,TypeError,csv.Error,pyarrow.ArrowException):
        print(json.dumps({"matched": None, "status": "review_unavailable"}))
        return 2
    print(json.dumps(result))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
