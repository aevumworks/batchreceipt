"""Compare raw and EXIF-oriented pixels of a trusted JPEG and selected JPEG/PNG output."""
import argparse
import hashlib
import io
import json
import os
import stat
from pathlib import Path


MAX_BYTES = 32 * 1024 * 1024
MAX_PIXELS = 8_000_000


def inspect(path, *, expected_format="JPEG"):
    from PIL import Image, ImageOps

    if expected_format not in ("JPEG", "PNG"):
        raise ValueError("unsupported declared format")
    path = Path(path)
    if not path.is_file():
        raise ValueError("regular local file required")
    with path.open("rb") as source:
        before = os.fstat(source.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES:
            raise ValueError("image byte budget or file type")
        blob = source.read(MAX_BYTES + 1)
        after = os.fstat(source.fileno())
    if (len(blob) != before.st_size or len(blob) > MAX_BYTES
            or (before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            != (after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
        raise ValueError("image snapshot unavailable")
    try:
        opened = Image.open(io.BytesIO(blob))
    except Image.DecompressionBombError as exc:
        raise ValueError("image exceeds decoder pixel safety budget") from exc
    with opened as image:
        if image.format != expected_format or image.mode != "RGB":
            raise ValueError("declared ordinary RGB image required")
        if expected_format == "PNG":
            # Pillow can expose some higher-bit-depth PNG data as 8-bit RGB.
            # Require actual 8-bit truecolour IHDR and no transparency/animation.
            if (len(blob) < 33 or blob[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR"
                    or blob[24:26] != bytes((8,2))
                    or "transparency" in image.info
                    or getattr(image,"n_frames",1) != 1):
                raise ValueError("single opaque RGB8 PNG required")
        if image.width * image.height > MAX_PIXELS:
            raise ValueError("image pixel budget exceeded")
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
    return {"format": expected_format, "file_sha256": hashlib.sha256(blob).hexdigest(),
            "orientation": orientation, "orientation_present": 274 in exif,
            "raw_size": raw_size, "raw_rgb_sha256": raw_digest,
            "oriented_size": oriented_size, "oriented_rgb_sha256": oriented_digest}


def compare(approved, delivered, *, policy, delivered_format="JPEG"):
    if policy not in ("raw", "oriented"):
        raise ValueError("explicit raw or oriented policy required")
    a, b = inspect(approved), inspect(delivered, expected_format=delivered_format)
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
    parser.add_argument("--delivered-format", choices=("jpeg","png"), default="jpeg")
    args = parser.parse_args()
    try:
        result = compare(args.approved, args.delivered, policy=args.policy, delivered_format=args.delivered_format.upper())
    except (OSError, ValueError, ImportError, SyntaxError, TypeError, RuntimeError):
        parser.exit(2, "JPEG orientation evidence unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
