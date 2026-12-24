"""Read-only reconciliation of local Batch API JSONL IDs; no API calls."""
import argparse
from collections import Counter
import json
from pathlib import Path

from batchreceipt import bad_constant, unique_object


def records(path):
    if path is None:
        return
    with path.open(encoding="utf-8", newline="\n") as stream:
        for number, line in enumerate(stream, 1):
            try:
                row = json.loads(line, object_pairs_hook=unique_object,
                                 parse_constant=bad_constant)
            except (ValueError, RecursionError) as exc:
                raise ValueError(f"invalid JSONL record at line {number}") from exc
            if (not isinstance(row, dict) or
                    not isinstance(row.get("custom_id"), str) or
                    not row["custom_id"].strip()):
                raise ValueError(f"invalid custom_id at line {number}")
            yield row


def reconcile(requests, output=None, errors=None, *, require_responses_completed=False):
    expected = set()
    for row in records(requests):
        if require_responses_completed and row.get("url") != "/v1/responses":
            raise ValueError("completed Responses check requires every request URL to be /v1/responses")
        ident = row["custom_id"]
        if ident in expected:
            raise ValueError("duplicate request custom_id")
        expected.add(ident)
    if not expected:
        raise ValueError("request list is empty")
    observed = Counter()
    successes, failures, unknown, not_completed = set(), set(), set(), set()
    for row in records(output):
        ident = row["custom_id"]
        observed[ident] += 1
        response = row.get("response")
        status = response.get("status_code") if isinstance(response, dict) else None
        if ("error" in row and row["error"] is None and
                type(status) is int and 200 <= status < 300):
            body = response.get("body")
            if require_responses_completed and (
                    not isinstance(body, dict) or body.get("status") != "completed"):
                not_completed.add(ident)
            else:
                successes.add(ident)
        else:
            unknown.add(ident)
    for row in records(errors):
        ident = row["custom_id"]
        observed[ident] += 1
        failures.add(ident)
    duplicates = {ident for ident, count in observed.items() if count > 1}
    unexpected = set(observed) - expected
    missing = expected - set(observed)
    unique_expected = expected - duplicates
    succeeded = successes & unique_expected
    recorded_failures = failures & unique_expected
    unclassified = unknown & unique_expected
    accounted = not (missing or duplicates or unexpected or unclassified)
    result = {
        "request_count": len(expected),
        "observed_count": sum(observed.values()),
        "succeeded": sorted(succeeded),
        "recorded_failures": sorted(recorded_failures),
        "unobserved": sorted(missing),
        "duplicates": sorted(duplicates),
        "unexpected": sorted(unexpected),
        "unclassified_outputs": sorted(unclassified),
        "accounted": accounted,
        "all_succeeded": accounted and len(succeeded) == len(expected),
    }
    if require_responses_completed:
        result["responses_not_completed"] = sorted(not_completed & unique_expected)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("requests", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--errors", type=Path)
    parser.add_argument("--require-responses-completed", action="store_true",
                        help="require body.status=completed for /v1/responses requests")
    args = parser.parse_args()
    try:
        result = reconcile(args.requests, args.output, args.errors,
                           require_responses_completed=args.require_responses_completed)
    except (OSError, ValueError, UnicodeError) as exc:
        parser.exit(2, f"Cannot reconcile: {exc}\n")
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["all_succeeded"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
