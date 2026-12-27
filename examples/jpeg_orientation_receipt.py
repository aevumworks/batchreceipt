"""Compare raw and EXIF-oriented pixels of bounded, trusted RGB JPEG files."""
import argparse
import hashlib
import io
import json
import os
import stat
from pathlib import Path


MAX_BYTES = 32 * 1024 * 1024
MAX_PIXELS = 8_000_000


def inspect(path):
    from PIL import Image, ImageOps

    path = Path(path)
    if not path.is_file():
        raise ValueError("regular local file required")
    with path.open("rb") as source:
        before = os.fstat(source.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES:
            raise ValueError("JPEG byte budget or file type")
        blob = source.read(MAX_BYTES + 1)
        after = os.fstat(source.fileno())
    if (len(blob) != before.st_size or len(blob) > MAX_BYTES
            or (before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            != (after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
        raise ValueError("JPEG snapshot unavailable")
    try:
        opened = Image.open(io.BytesIO(blob))
    except Image.DecompressionBombError as exc:
        raise ValueError("JPEG exceeds decoder pixel safety budget") from exc
    with opened as image:
        if image.format != "JPEG" or image.mode != "RGB":
            raise ValueError("ordinary RGB JPEG required")
        if image.width * image.height > MAX_PIXELS:
            raise ValueError("JPEG pixel budget exceeded")
        exif = image.getexif()
        orientation = exif.get(274, 1)
        if type(orientation) is not int or orientation not in range(1, 9):
            raise ValueError("invalid EXIF orientation")
        image.load()
        raw_size = list(image.size)
        raw_digest = hashlib.sha256(image.tobytes()).hexdigest()
        with ImageOps.exif_transpose(image) as displayed:
            oriented_size = list(displayed.size)
            oriented_digest = hashlib.sha256(displayed.tobytes()).hexdigest()
    return {"file_sha256": hashlib.sha256(blob).hexdigest(),
            "orientation": orientation, "orientation_present": 274 in exif,
            "raw_size": raw_size, "raw_rgb_sha256": raw_digest,
            "oriented_size": oriented_size, "oriented_rgb_sha256": oriented_digest}


def compare(approved, delivered, *, policy):
    if policy not in ("raw", "oriented"):
        raise ValueError("explicit raw or oriented policy required")
    a, b = inspect(approved), inspect(delivered)
    raw_matches = (a["raw_size"], a["raw_rgb_sha256"]) == (b["raw_size"], b["raw_rgb_sha256"])
    oriented_matches = (a["oriented_size"], a["oriented_rgb_sha256"]) == (
        b["oriented_size"], b["oriented_rgb_sha256"])
    return {"scope": "pillow_decoded_rgb_and_exif_orientation",
            "policy": policy, "matches": raw_matches if policy == "raw" else oriented_matches,
            "raw_matches": raw_matches, "oriented_matches": oriented_matches,
            "approved": a, "delivered": b}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approved", type=Path)
    parser.add_argument("delivered", type=Path)
    parser.add_argument("--policy", choices=("raw", "oriented"), required=True)
    args = parser.parse_args()
    try:
        result = compare(args.approved, args.delivered, policy=args.policy)
    except (OSError, ValueError, ImportError, SyntaxError, TypeError, RuntimeError):
        parser.exit(2, "JPEG orientation evidence unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
