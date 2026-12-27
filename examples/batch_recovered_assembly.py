"""Assemble verified missing Batch outputs without overwriting prior successes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from examples.batch_candidate_selection import snapshot, MAX_INPUT, MAX_RESULT
from examples.batch_id_receipt import reconcile


def row_index(path):
    index = {}
    with path.open("rb") as f:
        while True:
            start = f.tell()
            line = f.readline()
            if not line:
                break
            ident = json.loads(line.decode("utf8"))["custom_id"]
            if ident in index:
                raise ValueError("duplicate row ID")
            index[ident] = (start, len(line))
    return index


def assemble(requests, requests_pin, original, original_pin, candidates, candidates_pin,
             recovered, recovered_pin, destination, *, require_responses_completed=False):
    dest = Path(destination)
    if os.path.lexists(dest):
        raise FileExistsError(dest)
    with TemporaryDirectory(prefix=".batch-assemble-", dir=dest.parent) as tmp:
        root = Path(tmp)
        req = snapshot(requests, requests_pin, MAX_INPUT, root/"requests")
        old = snapshot(original, original_pin, MAX_RESULT, root/"old")
        chosen = snapshot(candidates, candidates_pin, MAX_INPUT, root/"selected")
        new = snapshot(recovered, recovered_pin, MAX_RESULT, root/"recovered")
        options = {"require_responses_completed": require_responses_completed}
        initial = reconcile(req, old, **options)
        missing = set(initial["unobserved"])
        # This conservative path only fills missing output IDs. Existing
        # unsuccessful, ambiguous or incomplete rows are never replaced.
        initial_ok = (bool(missing) and bool(initial["succeeded"]) and
                      len(initial["succeeded"])+len(missing)==initial["request_count"] and
                      not (initial["duplicates"] or initial["unexpected"] or initial["unclassified_outputs"]))
        result = {"published":False, "retry_authorized":False,
                  "original_success_count":len(initial["succeeded"]),
                  "missing_count":len(missing), "recovered_count":0,
                  "reason":None, "assembled_sha256":None}
        if not initial_ok:
            result["reason"]="original_not_unambiguous_success_subset"
            return result
        # Independently verify the candidate *request bytes*, not just IDs.
        expected_sha = hashlib.sha256()
        with req.open("rb") as f:
            for line in f:
                if json.loads(line.decode("utf8"))["custom_id"] in missing:
                    expected_sha.update(line)
        if expected_sha.hexdigest() != candidates_pin:
            result["reason"]="candidate_request_bytes_not_exact_missing_subset"
            return result
        recovery = reconcile(chosen, new, **options)
        result["recovered_count"]=len(recovery["succeeded"])
        if not recovery["all_succeeded"]:
            result["reason"]="recovered_outputs_not_exact_success_subset"
            return result
        req_idx, old_idx, new_idx = row_index(req), row_index(old), row_index(new)
        # Require exact independent ID partition before any assembly.
        if set(old_idx)&set(new_idx) or set(old_idx)|set(new_idx)!=set(req_idx):
            result["reason"]="source_partition_mismatch"
            return result
        assembled = root/"assembled.jsonl"
        digest = hashlib.sha256()
        total = 0
        with old.open("rb") as left, new.open("rb") as right, assembled.open("xb") as f:
            for ident in req_idx:
                stream, (start, length) = (left,old_idx[ident]) if ident in old_idx else (right,new_idx[ident])
                stream.seek(start)
                row = stream.read(length)
                # Preserve row bytes; add LF only if a source's last row
                # had no terminator, so the new JSONL remains valid.
                payload = row if row.endswith(b"\n") else row+b"\n"
                total += len(payload)
                if total>MAX_RESULT:
                    raise ValueError("assembled result exceeds size budget")
                f.write(payload)
                digest.update(payload)
        final = reconcile(req, assembled, **options)
        if not final["all_succeeded"]:
            raise ValueError("assembled result failed independent reconciliation")
        os.link(assembled,dest)
        result.update({"published":True,"reason":"complete",
                       "assembled_sha256":digest.hexdigest(),
                       "original_sha256":original_pin,"recovered_sha256":recovered_pin,
                       "requests_sha256":requests_pin,"candidates_sha256":candidates_pin})
        return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("requests","original","candidates","recovered"):
        parser.add_argument("--"+name,type=Path,required=True)
        parser.add_argument("--require-"+name+"-sha256",required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--require-responses-completed",action="store_true")
    a=parser.parse_args()
    files=[]
    for name in ("requests","original","candidates","recovered"):
        files.extend((getattr(a,name),getattr(a,"require_"+name+"_sha256")))
    try:
        result=assemble(*files,a.out,require_responses_completed=a.require_responses_completed)
    except (ValueError,OSError,UnicodeError) as exc:
        parser.exit(2,f"Cannot assemble: {exc}\n")
    print(json.dumps(result,sort_keys=True))
    return 0 if result["published"] else 1


if __name__=="__main__":
    raise SystemExit(main())
