"""Publish an all-success Batch JSONL stream only after independent ID reconciliation."""
import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from examples.batch_id_receipt import reconcile

REQUEST_LIMIT = 64 * 1024 * 1024
DEFAULT_LIMIT = 512 * 1024 * 1024


def receive(requests, approved_sha256, chunks, destination, *, max_bytes=DEFAULT_LIMIT,
            require_responses_completed=False):
    """Consume bytes in a private sibling directory; exclusively publish on success.

    The output directory must be trusted and quiet. Requires hard-link support.
    Leaves an existing destination untouched, even if it appears during validation.
    Exceptions propagate; an incomplete transfer never becomes the destination.
    """
    destination = Path(destination)
    if os.path.lexists(destination):
        raise FileExistsError(destination)
    if type(max_bytes) is not int or not 0 < max_bytes <= DEFAULT_LIMIT:
        raise ValueError("invalid receiver byte limit")
    with Path(requests).open("rb") as source:
        approved = source.read(REQUEST_LIMIT + 1)
    if len(approved) > REQUEST_LIMIT or hashlib.sha256(approved).hexdigest() != approved_sha256:
        raise ValueError("request snapshot not independently approved")
    with TemporaryDirectory(prefix=".batch-receive-", dir=destination.parent) as tmp:
        root = Path(tmp)
        request_snapshot = root / "requests.jsonl"
        request_snapshot.write_bytes(approved)
        # Validate the independent request roster before consuming the stream.
        reconcile(request_snapshot, require_responses_completed=require_responses_completed)
        candidate = root / "candidate.jsonl"
        digest = hashlib.sha256()
        size = 0
        with candidate.open("xb") as f:
            for chunk in chunks:
                if not isinstance(chunk, bytes):
                    raise TypeError("expected bytes from receiver")
                size += len(chunk)
                if size > max_bytes:
                    raise ValueError("receiver byte limit exceeded")
                f.write(chunk)
                digest.update(chunk)
        receipt = reconcile(request_snapshot, candidate,
                            require_responses_completed=require_responses_completed)
        receipt.update({"published": False, "received_bytes": size,
                        "received_sha256": digest.hexdigest(), "requests_sha256": approved_sha256})
        if receipt["all_succeeded"]:
            os.link(candidate, destination)
            receipt["published"] = True
        return receipt
