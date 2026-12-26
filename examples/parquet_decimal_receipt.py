"""Check exact fixed-scale decimal values by approved stable row ID in Parquet."""
import argparse
import csv
from decimal import Decimal
from fractions import Fraction
import json
from pathlib import Path
import re

MAX_ROWS = 100000


def source(path, key, value, precision, scale):
    if Path(path).stat().st_size > 1024 * 1024:
        raise ValueError("reference too large")
    pattern = r"-?(?:0|[1-9][0-9]*)" + (rf"\.[0-9]{{{scale}}}" if scale else "")
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        fields = next(reader, None)
        if not fields or len(fields) != len(set(fields)) or not {key,value} <= set(fields):
            raise ValueError("invalid reference headers")
        ki, vi = fields.index(key), fields.index(value)
        rows = {}
        for number,row in enumerate(reader,1):
            if len(row) != len(fields) or number > MAX_ROWS:
                raise ValueError("invalid reference row")
            k, raw = row[ki], row[vi]
            if (not k.strip() or k in rows or len(raw) > precision+3 or
                    not re.fullmatch(pattern, raw)):
                raise ValueError("invalid reference key or decimal")
            digits = raw.lstrip("-").replace(".","").lstrip("0")
            if len(digits) > precision or raw.startswith("-") and not digits:
                raise ValueError("precision exceeded or unsupported negative zero")
            rows[k] = number, Fraction(Decimal(raw))
    if not rows:
        raise ValueError("empty reference")
    return rows


def candidate(path,key,value):
    import pyarrow as pa
    import pyarrow.parquet as pq
    if Path(path).stat().st_size > 64*1024*1024:
        raise ValueError("candidate too large")
    file = pq.ParquetFile(path)
    try:
        schema = file.schema_arrow
        if (len(schema.names)!=len(set(schema.names)) or not {key,value}<=set(schema.names)
                or file.metadata.num_rows>MAX_ROWS):
            raise ValueError("unsupported schema or size")
        kt, vt = schema.field(key).type, schema.field(value).type
        if not (pa.types.is_string(kt) or pa.types.is_large_string(kt)) or not pa.types.is_decimal(vt):
            raise ValueError("require literal text keys and a decimal column")
        table = file.read(columns=[key,value])
        if table.num_rows!=file.metadata.num_rows:
            raise ValueError("decoded count inconsistent")
        rows={}
        for number,(k,v) in enumerate(zip(table[key].to_pylist(),table[value].to_pylist()),1):
            if not isinstance(k,str) or not k.strip() or k in rows:
                raise ValueError("missing or duplicate candidate key")
            rows[k]=number,None if v is None else Fraction(v)
        return rows,{"bits":vt.bit_width,"precision":vt.precision,"scale":vt.scale}
    finally:
        file.close()


def review(reference, artifact, *, key, expected_column, decimal_column, precision, scale):
    if (key in (expected_column,decimal_column) or type(precision) is not int or type(scale) is not int
            or not 1<=precision<=38 or not 0<=scale<=min(18,precision)):
        raise ValueError("invalid decimal128 contract")
    before=source(reference,key,expected_column,precision,scale)
    after,schema=candidate(artifact,key,decimal_column)
    schema_matches=schema=={"bits":128,"precision":precision,"scale":scale}
    issues=[]
    for k,(number,expected) in before.items():
        if k not in after:
            issues.append({"reference_row":number,"status":"missing"})
        else:
            row,observed=after[k]
            if observed!=expected:
                issues.append({"reference_row":number,"parquet_row":row,
                               "status":"null_decimal" if observed is None else "decimal_mismatch"})
    issues.extend({"parquet_row":row,"status":"extra"} for k,(row,_) in after.items() if k not in before)
    return {"matched":schema_matches and not issues,"schema_matches":schema_matches,
            "numeric_matches":not issues,"stored":schema,"reference_rows":len(before),
            "decoded_rows":len(after),"issues":issues}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference");p.add_argument("parquet")
    p.add_argument("--key",required=True);p.add_argument("--expected-column",required=True)
    p.add_argument("--decimal-column",required=True)
    p.add_argument("--precision",required=True,type=int);p.add_argument("--scale",required=True,type=int)
    a=p.parse_args()
    try:
        import pyarrow
    except ImportError:
        p.exit(2,"Optional PyArrow dependency required\n")
    try:
        result=review(a.reference,a.parquet,key=a.key,expected_column=a.expected_column,
                      decimal_column=a.decimal_column,precision=a.precision,scale=a.scale)
    except (OSError,ValueError,TypeError,csv.Error,pyarrow.ArrowException):
        print(json.dumps({"matched":None,"status":"review_unavailable"}))
        return 2
    print(json.dumps(result))
    return int(not result["matched"])


if __name__=="__main__":
    raise SystemExit(main())
