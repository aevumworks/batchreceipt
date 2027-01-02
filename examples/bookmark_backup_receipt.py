"""Read-only, pinned metadata and separate evidence ZIP receipt for trusted exports."""
import argparse
import collections
import hashlib
import json
import re
import zipfile
from pathlib import Path

LIMIT = 32 * 1024 * 1024
MAX_MEMBERS = 4096
HEX = re.compile(r"[0-9a-f]{64}\Z")


def unique(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate JSON field")
        d[k] = v
    return d


def parse(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)


def identity(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def roster(rows):
    if type(rows) is not list or any(type(x) is not dict for x in rows):
        raise ValueError("row roster")
    return collections.Counter(identity(x) for x in rows)


def safe_name(name):
    return (type(name) is str and len(name) <= 512 and "\\" not in name
            and ":" not in name and all(p not in ("", ".", "..") for p in name.split("/")))


def members(z):
    infos = z.infolist()
    names = [i.filename for i in infos]
    if (len(infos) > MAX_MEMBERS or len(set(names)) != len(names)
            or any(i.is_dir() or not safe_name(i.filename) for i in infos)
            or sum(i.file_size for i in infos) > LIMIT):
        raise ValueError("archive membership or size")
    return {i.filename: i for i in infos}


def read_member(z, info):
    with z.open(info) as f:
        raw = f.read(LIMIT + 1)
    if len(raw) != info.file_size or len(raw) > LIMIT:
        raise ValueError("archive payload extent")
    return raw


def validate_plan(plan):
    if type(plan) is not dict or set(plan) != {"lists", "bookmarks", "evidence"}:
        raise ValueError("approved plan fields")
    for key in ("lists", "bookmarks"):
        roster(plan[key])
    evidence = plan["evidence"]
    if (type(evidence) is not dict or len(evidence) > MAX_MEMBERS
            or any(not safe_name(n) or type(h) is not str or HEX.fullmatch(h) is None
                   for n, h in evidence.items())):
        raise ValueError("approved evidence roster")


def review(plan, metadata, evidence=None):
    """Compare approved full metadata rows and per-path original bytes independently."""
    validate_plan(plan)
    with zipfile.ZipFile(metadata) as z:
        files = members(z)
        if len(files) != 1:
            raise ValueError("metadata archive extent")
        name = next(iter(files))
        if not (name.startswith("karakeep-backup-") and name.endswith(".json")
                and "/" not in name):
            raise ValueError("metadata filename")
        actual = parse(read_member(z, files[name]))
    if type(actual) is not dict or set(actual) != {"lists", "bookmarks"}:
        raise ValueError("metadata fields")
    differences = {}
    for key in ("lists", "bookmarks"):
        expected, observed = roster(plan[key]), roster(actual[key])
        differences[key] = {"missing": sum((expected-observed).values()),
                            "extra": sum((observed-expected).values())}
    meta_ok = not any(v for d in differences.values() for v in d.values())
    approved = plan["evidence"]
    observed = {}
    if evidence is not None:
        with zipfile.ZipFile(evidence) as z:
            for name, info in members(z).items():
                observed[name] = hashlib.sha256(read_member(z, info)).hexdigest()
    missing = sorted(set(approved) - set(observed))
    extra = sorted(set(observed) - set(approved))
    changed = sorted(n for n in set(approved) & set(observed) if approved[n] != observed[n])
    ev_ok = not (missing or extra or changed)
    return {"approved_scope_accepted": meta_ok and ev_ok,
            "metadata_accepted": meta_ok, "evidence_accepted": ev_ok,
            "metadata_differences": differences, "expected_evidence": len(approved),
            "observed_evidence": len(observed), "missing_evidence": len(missing),
            "extra_evidence": len(extra), "changed_evidence": len(changed)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan", type=Path)
    p.add_argument("metadata_zip", type=Path)
    p.add_argument("--plan-sha256", required=True)
    p.add_argument("--evidence-zip", type=Path)
    a = p.parse_args()
    try:
        with a.plan.open("rb") as f:
            raw = f.read(LIMIT + 1)
        if len(raw) > LIMIT or hashlib.sha256(raw).hexdigest() != a.plan_sha256:
            raise ValueError("plan pin")
        r = review(parse(raw), a.metadata_zip, a.evidence_zip)
    except (OSError, ValueError, TypeError, KeyError, zipfile.BadZipFile,
            RuntimeError, RecursionError, NotImplementedError):
        print(json.dumps({"approved_scope_accepted": False, "error": "invalid evidence"}))
        return 2
    print(json.dumps(r, sort_keys=True))
    return int(not r["approved_scope_accepted"])


if __name__ == "__main__":
    raise SystemExit(main())
