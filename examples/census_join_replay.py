"""Rejoin two projections of the same public county estimates snapshot."""

import argparse
import csv
import hashlib
import io
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

from row_grain_receipt import audit


def read_counties(path):
    raw = Path(path).read_bytes()
    with io.StringIO(raw.decode("latin-1"), newline="") as f:
        reader = csv.DictReader(f, strict=True)
        keys = {"SUMLEV", "STATE", "COUNTY", "STNAME", "CTYNAME", "POPESTIMATE2024"}
        if (
            not reader.fieldnames
            or len(reader.fieldnames) != len(set(reader.fieldnames))
            or not keys <= set(reader.fieldnames)
        ):
            raise ValueError("expected Vintage 2024 county estimates fields")
        rows = []
        for r in reader:
            if None in r or any(v is None for v in r.values()):
                raise ValueError("malformed county estimates row")
            if r["SUMLEV"] != "050":
                continue
            state, county = r["STATE"], r["COUNTY"]
            if (
                len(state) != 2
                or len(county) != 3
                or not (state + county).isascii()
                or not (state + county).isdigit()
            ):
                raise ValueError("unexpected county code")
            population = int(r["POPESTIMATE2024"])
            if population < 0 or not r["CTYNAME"].strip() or not r["STNAME"].strip():
                raise ValueError("invalid county name or population")
            rows.append((state + county, r["STNAME"], r["CTYNAME"], population))
    if not rows or len({r[0] for r in rows}) != len(rows):
        raise ValueError("expected unique county GEOIDs")
    return raw, rows


def run(path):
    raw, rows = read_counties(path)
    names = Counter(row[2] for row in rows)
    source = Counter(row[0] for row in rows)
    source_total = sum(row[3] for row in rows)
    with sqlite3.connect(":memory:") as db:
        db.execute(
            "create table facts(id text primary key, state text, name text, population integer)"
        )
        db.execute("create table lookup(id text primary key, state text, name text)")
        db.executemany("insert into facts values (?,?,?,?)", rows)
        db.executemany("insert into lookup values (?,?,?)", [r[:3] for r in rows])
        cases = {
            "name_only": "f.name=l.name",
            "name_deduplicated": "l.id=(select min(x.id) from lookup x where x.name=f.name)",
            "full_geoid": "f.id=l.id",
        }
        reports = {}
        for label, condition in cases.items():
            result = db.execute(
                "select f.id,l.id,f.population from facts f join lookup l on "
                + condition
                + " order by f.id,l.id"
            ).fetchall()
            r = audit(source, Counter(x[0] for x in result))
            reports[label] = {
                "output_count": r["output_count"],
                "expanded_ids": len(r["expanded"]),
                "missing_ids": len(r["missing"]),
                "unexpected_ids": len(r["unexpected"]),
                "grain_review": r["review_count"],
                "joined_population": sum(x[2] for x in result),
                "wrong_lookup_ids": sum(x[0] != x[1] for x in result),
            }
    return {
        "sha256": hashlib.sha256(raw).hexdigest(),
        "source_count": len(rows),
        "source_population": source_total,
        "distinct_names": len(names),
        "repeated_names": sum(n > 1 for n in names.values()),
        "ids_with_repeated_name": sum(n for n in names.values() if n > 1),
        "largest_name_groups": names.most_common(5),
        "cases": reports,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.snapshot), indent=2))
    except (OSError, ValueError, csv.Error) as exc:
        print(f"Cannot replay: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
