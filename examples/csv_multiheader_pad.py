"""Pad a pinned two-header CSV into a new, exclusive rectangular file."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from examples.csv_multiheader_receipt import MAX_BYTES, _read, review


def pad(source, source_sha256):
    if not isinstance(source,bytes) or len(source)>MAX_BYTES or hashlib.sha256(source).hexdigest()!=source_sha256:
        raise ValueError("bounded approved source required")
    headers,rows,_ = _read(source,ragged=True)
    stream=io.StringIO(newline="")
    # CRLF ensures both embedded CR and LF receive CSV quoting.
    writer=csv.writer(stream,lineterminator="\r\n")
    writer.writerows(headers)
    for key,values in rows.items():
        writer.writerow((key,*values))
    output=stream.getvalue().encode("utf-8")
    if len(output)>MAX_BYTES:
        raise ValueError("padded output exceeds byte budget")
    receipt=review(source,output,source_sha256)
    if not receipt["matched"]:
        raise ValueError("independent literal review failed")
    return output,receipt


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--source-sha256",required=True)
    a=p.parse_args()
    try:
        with a.source.open("rb") as f:
            source=f.read(MAX_BYTES+1)
        output,receipt=pad(source,a.source_sha256)
        # No in-place modification, overwrite or automatic retry.
        with a.output.open("xb") as f:
            if f.write(output)!=len(output):
                raise OSError("short write")
        with a.output.open("rb") as f:
            delivered=f.read(MAX_BYTES+1)
        if delivered!=output:
            raise OSError("delivered bytes differ")
    except (ValueError,OSError,csv.Error) as exc:
        p.exit(2,f"Cannot prepare: {type(exc).__name__}\n")
    print(json.dumps(dict(receipt,output_sha256=hashlib.sha256(delivered).hexdigest()),sort_keys=True,indent=2))


if __name__=="__main__":
    main()
