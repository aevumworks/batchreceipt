"""Replay a code-loss and null-join case from an independently downloaded UN table.

Optional dependencies: pandas and lxml. No downloads or changes to input files.
"""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile

import id_receipt
import row_grain_receipt


def read_codes(path):
    from lxml import html

    rows = html.parse(str(path)).xpath('//table[@id="downloadTableEN"]//tr')
    if not rows:
        raise ValueError("Missing English M49 table")
    header = [cell.text_content().strip() for cell in rows[0].xpath("./th|./td")]
    columns = [header.index(name) for name in
               ("ISO-alpha3 Code", "ISO-alpha2 Code", "Country or Area")]
    result = []
    for row in rows[1:]:
        cells = [cell.text_content().strip() for cell in row.xpath("./td")]
        if len(cells) != len(header):
            raise ValueError("Unexpected M49 table row")
        result.append(tuple(cells[i] for i in columns))
    if (not result or len({r[0] for r in result}) != len(result)
            or len({r[1] for r in result}) != len(result)
            or any(not a or not b for a, b, _ in result)
            or ("NAM", "NA", "Namibia") not in result):
        raise ValueError("Expected unique nonblank country codes and the Namibia control")
    return result


def replay(records):
    import pandas as pd

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        source = root / "original.csv"
        with source.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["alpha3", "alpha2", "country"])
            writer.writerows(records)
        report = {"rows": len(records), "pandas": pd.__version__, "imports": {}}
        frames = {}
        for label, options in (
            ("default_string", {"dtype": str}),
            ("literal_string", {"dtype": str, "keep_default_na": False}),
        ):
            frame = pd.read_csv(source, **options)
            frames[label] = frame
            output = root / (label + ".csv")
            frame.to_csv(output, index=False)
            identity = id_receipt.audit(id_receipt.load(source, "alpha3", "alpha2"),
                                        id_receipt.load(output, "alpha3", "alpha2"))
            grain = row_grain_receipt.audit(row_grain_receipt.read_counts(source, "alpha3"),
                                            row_grain_receipt.read_counts(output, "alpha3"))
            report["imports"][label] = {
                "rows": len(frame), "grain_review": grain["review_count"],
                "id_review": identity["review_count"],
                "id_flags": [r for r in identity["rows"] if r["flags"]],
            }

        transactions = "row,alpha2\nknown,NA\nunknown,\n"
        default = pd.read_csv(io.StringIO(transactions), dtype=str)
        explicit = pd.read_csv(io.StringIO(transactions), dtype=str,
                               keep_default_na=False, na_values={"alpha2": [""]})
        def join(frame, lookup):
            data = frame.merge(lookup[["alpha2", "alpha3"]], how="left",
                               on="alpha2", validate="many_to_one")
            return {row: None if pd.isna(code) else code for row, code in
                    data[["row", "alpha3"]].itertuples(index=False, name=None)}

        with sqlite3.connect(":memory:") as db:
            db.execute("create table lookup(alpha3 text, alpha2 text, country text)")
            db.executemany("insert into lookup values (?, ?, ?)", records)
            db.execute("create table tx(row text, alpha2 text)")
            db.executemany("insert into tx values (?, ?)", [("known", "NA"), ("unknown", None)])
            sql = dict(db.execute("select tx.row, lookup.alpha3 from tx left join lookup "
                                  "on tx.alpha2=lookup.alpha2"))
        report["synthetic_transactions"] = {
            "default_pandas": join(default, frames["default_string"]),
            "explicit_pandas": join(explicit, frames["literal_string"]),
            "sqlite_explicit_null": sql,
        }
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path, help="Downloaded UN M49 overview HTML")
    args = parser.parse_args()
    report = replay(read_codes(args.html))
    report["html_sha256"] = hashlib.sha256(args.html.read_bytes()).hexdigest()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
