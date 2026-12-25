"""Check an independent list of required CI jobs and their required steps.

Input is a local GitHub Actions jobs response from one selected run attempt.
The caller must acquire all pages and verify the run/attempt/commit separately.
A successful step is metadata, not proof of which tests executed.
"""
import argparse
import json
from pathlib import Path
import sys


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON member")
        result[key] = value
    return result


def fail_constant(_):
    raise ValueError("non-JSON number")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=strict_object, parse_constant=fail_constant)


def label(value):
    return isinstance(value, str) and bool(value.strip())


def positive(value):
    return type(value) is int and value > 0


def passed(row):
    return row.get("status") == "completed" and row.get("conclusion") == "success"


def audit(contract, observed):
    if not isinstance(contract, dict) or set(contract) != {"run_id", "jobs"}:
        raise ValueError("expected run_id and jobs in the contract")
    run_id, expected = contract["run_id"], contract["jobs"]
    if not positive(run_id) or not isinstance(expected, dict) or not expected:
        raise ValueError("declare a run ID and at least one job")
    for name, steps in expected.items():
        if (not label(name) or not isinstance(steps, list) or
                not all(label(step) for step in steps) or len(steps) != len(set(steps))):
            raise ValueError("required job and step names must be distinct nonblank strings")
    if not isinstance(observed, dict) or not isinstance(observed.get("jobs"), list):
        raise ValueError("expected an object containing the jobs array")
    jobs = observed["jobs"]
    # If supplied by the source, make a truncated single-page response fail closed.
    if "total_count" in observed and (type(observed["total_count"]) is not int or
                                           observed["total_count"] != len(jobs)):
        raise ValueError("job list does not match the supplied total_count")
    ids, groups = set(), {}
    for job in jobs:
        if (not isinstance(job, dict) or not positive(job.get("id")) or
                job["id"] in ids or not positive(job.get("run_id")) or
                job["run_id"] != run_id or
                not label(job.get("name"))):
            raise ValueError("invalid, duplicate, or foreign-run job record")
        ids.add(job["id"])
        groups.setdefault(job["name"], []).append(job)
    results = {}
    for name, required_steps in expected.items():
        rows = groups.get(name, [])
        if len(rows) != 1:
            results[name] = {"job": "missing" if not rows else "ambiguous", "steps": {}}
            continue
        job = rows[0]
        steps = job.get("steps")
        if steps is None:
            steps = []
        if not isinstance(steps, list) or any(not isinstance(s, dict) or
                                             not label(s.get("name")) for s in steps):
            raise ValueError("invalid step records")
        by_name = {}
        for step in steps:
            by_name.setdefault(step["name"], []).append(step)
        statuses = {}
        for step in required_steps:
            matches = by_name.get(step, [])
            statuses[step] = ("missing" if not matches else "ambiguous" if len(matches) > 1
                              else "passed" if passed(matches[0]) else "not_passed")
        results[name] = {"job": "passed" if passed(job) else "not_passed", "steps": statuses}
    extra = sorted(set(groups) - set(expected))
    matched = not extra and all(
        row["job"] == "passed" and all(state == "passed" for state in row["steps"].values())
        for row in results.values())
    return {"matched": matched, "run_id": run_id, "jobs": results, "unexpected_jobs": extra}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract")
    parser.add_argument("jobs")
    args = parser.parse_args(argv)
    try:
        report = audit(read(args.contract), read(args.jobs))
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=True, sort_keys=True))
    return 0 if report["matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
