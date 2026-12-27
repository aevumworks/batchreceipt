"""Select original request rows for review; never submit or authorize retries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from batchreceipt import bad_constant, unique_object
from examples.batch_id_receipt import reconcile

MAX_INPUT = 64 * 1024 * 1024
MAX_RESULT = 512 * 1024 * 1024
REASONS = ("recorded_failures", "unobserved", "responses_not_completed")


def snapshot(path, pin, limit, target):
    if path is None:
        if pin is not None:
            raise ValueError("pin supplied without a file")
        return None
    if pin is None:
        raise ValueError("every observed source needs its independent SHA-256")
    digest = hashlib.sha256()
    size = 0
    with Path(path).open("rb") as source, target.open("xb") as sink:
        while True:
            chunk = source.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > limit:
                raise ValueError("source exceeds its size budget")
            digest.update(chunk)
            sink.write(chunk)
    if digest.hexdigest() != pin:
        raise ValueError("source does not match its independently retained hash")
    return target


def select(requests, request_pin, output, output_pin, errors, error_pin, reasons,
           destination, *, require_responses_completed=False):
    reasons = tuple(reasons)
    if not reasons or len(set(reasons)) != len(reasons) or any(r not in REASONS for r in reasons):
        raise ValueError("explicit unique candidate classes required")
    if "responses_not_completed" in reasons and not require_responses_completed:
        raise ValueError("Responses completion mode required")
    destination = Path(destination)
    if os.path.lexists(destination):
        raise FileExistsError(destination)
    with TemporaryDirectory(prefix=".batch-selection-", dir=destination.parent) as tmp:
        root = Path(tmp)
        req = snapshot(requests, request_pin, MAX_INPUT, root / "requests")
        out = snapshot(output, output_pin, MAX_RESULT, root / "outputs")
        err = snapshot(errors, error_pin, MAX_RESULT, root / "errors")
        if out is None and err is None:
            raise ValueError("at least one observed result file is required")
        report = reconcile(req, out, err, require_responses_completed=require_responses_completed)
        blocked = bool(report["duplicates"] or report["unexpected"] or report["unclassified_outputs"])
        selected = set().union(*(set(report.get(reason, ())) for reason in reasons))
        result = {
            "selection_blocked": blocked, "selected_ids": [], "selected_count": 0,
            "request_sha256": request_pin, "output_sha256": output_pin, "error_sha256": error_pin,
            "selected_sha256": None, "output_created": False,
            "retry_authorized": False,
            "reason_counts": {k: len(report.get(k, ())) for k in REASONS},
            "ambiguous_counts": {k: len(report[k]) for k in ("duplicates", "unexpected", "unclassified_outputs")},
        }
        if blocked or not selected:
            return result
        # Read only the already pinned request snapshot, retaining row bytes
        # and original LF/CRLF framing, including an optional final LF.
        digest = hashlib.sha256()
        ids = []
        candidate = root / "selected"
        with req.open("rb") as raw, candidate.open("xb") as sink:
            for line in raw:
                row = json.loads(line.decode("utf-8"), object_pairs_hook=unique_object,
                                 parse_constant=bad_constant)
                ident = row["custom_id"]
                if ident in selected:
                    ids.append(ident)
                    sink.write(line)
                    digest.update(line)
        if set(ids) != selected or len(ids) != len(selected):
            raise ValueError("selection did not match original request roster")
        # Atomic exclusive publication on a trusted quiet filesystem.
        # The temporary candidate is already complete and validated.
        os.link(candidate, destination)
        result.update({"selected_ids": ids, "selected_count": len(ids),
                       "selected_sha256": digest.hexdigest(), "output_created": True})
        return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("requests", type=Path)
    p.add_argument("--require-requests-sha256", required=True)
    p.add_argument("--output", type=Path)
    p.add_argument("--require-output-sha256")
    p.add_argument("--errors", type=Path)
    p.add_argument("--require-errors-sha256")
    p.add_argument("--reason", choices=REASONS, action="append", required=True)
    p.add_argument("--require-responses-completed", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    try:
        result = select(a.requests, a.require_requests_sha256, a.output, a.require_output_sha256,
                        a.errors, a.require_errors_sha256, a.reason, a.out,
                        require_responses_completed=a.require_responses_completed)
    except (OSError, ValueError, UnicodeError) as exc:
        p.exit(2, f"Cannot select: {exc}\n")
    print(json.dumps(result, sort_keys=True))
    return int(result["selection_blocked"])


if __name__ == "__main__":
    raise SystemExit(main())
