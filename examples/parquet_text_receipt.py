"""Check declared nullable UTF-8 text fields by stable row ID in trusted Parquet."""
import argparse
import json
from pathlib import Path

MAX_ROWS = 100000
MAX_REFERENCE = 4 * 1024 * 1024
MAX_ARTIFACT = 64 * 1024 * 1024


def unique_object(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate reference property")
        result[k] = v
    return result


def rows_by_key(rows, key, field):
    result = {}
    for number, row in enumerate(rows, 1):
        if number > MAX_ROWS or not isinstance(row, dict) or set(row) != {key, field}:
            raise ValueError("unsupported row shape or count")
        k, v = row[key], row[field]
        if (not isinstance(k, str) or not k.strip() or k in result
                or (v is not None and not isinstance(v, str))):
            raise ValueError("invalid row key or text")
        # Reject JSON surrogate escapes that cannot be represented as UTF-8.
        k.encode("utf-8")
        if v is not None:
            v.encode("utf-8")
        result[k] = number, v
    return result


def source(path, key, field):
    if Path(path).stat().st_size > MAX_REFERENCE:
        raise ValueError("reference budget exceeded")
    rows = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected a nonempty JSON array")
    return rows_by_key(rows, key, field)


def candidate(path, key, field):
    import pyarrow as pa
    import pyarrow.parquet as pq
    if Path(path).stat().st_size > MAX_ARTIFACT:
        raise ValueError("candidate budget exceeded")
    with pq.ParquetFile(path) as file:
        schema = file.schema_arrow
        if (len(schema.names) != len(set(schema.names)) or not {key, field} <= set(schema.names)
                or file.metadata.num_rows > MAX_ROWS):
            raise ValueError("unsupported schema or row count")
        for name in (key, field):
            t = schema.field(name).type
            if not (pa.types.is_string(t) or pa.types.is_large_string(t)):
                raise ValueError("expected literal string columns")
        # Bound the declared uncompressed sizes of selected flat leaf columns.
        size = 0
        for i in range(file.metadata.num_row_groups):
            group = file.metadata.row_group(i)
            for j in range(group.num_columns):
                column = group.column(j)
                if column.path_in_schema in (key, field):
                    size += column.total_uncompressed_size
                    if size > MAX_ARTIFACT:
                        raise ValueError("selected column budget exceeded")
        table = file.read(columns=[key, field])
        if table.num_rows != file.metadata.num_rows or set(table.schema.names) != {key, field}:
            raise ValueError("decoded row count or schema inconsistent")
        return rows_by_key(table.to_pylist(), key, field)


def review(reference, artifact, *, key, field):
    if not key or not field or key == field or "." in key or "." in field:
        raise ValueError("require two distinct flat column names")
    before, after = source(reference, key, field), candidate(artifact, key, field)
    issues = []
    for k, (number, expected) in before.items():
        if k not in after:
            issues.append({"reference_row":number,"status":"missing"})
            continue
        row, observed = after[k]
        if observed != expected:
            kind = "unexpected_null" if observed is None else "null_became_text" if expected is None else "text_mismatch"
            issues.append({"reference_row":number,"parquet_row":row,"status":kind})
    issues.extend({"parquet_row":row,"status":"extra"} for k,(row,_) in after.items() if k not in before)
    return {"matched":not issues,"reference_rows":len(before),"decoded_rows":len(after),"issues":issues}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference");p.add_argument("parquet")
    p.add_argument("--key",required=True);p.add_argument("--field",required=True)
    a=p.parse_args()
    try:
        import pyarrow
    except ImportError:
        p.exit(2,"Optional PyArrow dependency required\n")
    try:
        result=review(a.reference,a.parquet,key=a.key,field=a.field)
    except (OSError,ValueError,TypeError,pyarrow.ArrowException):
        print(json.dumps({"matched":None,"status":"review_unavailable"}))
        return 2
    print(json.dumps(result))
    return int(not result["matched"])


if __name__=="__main__":
    raise SystemExit(main())
