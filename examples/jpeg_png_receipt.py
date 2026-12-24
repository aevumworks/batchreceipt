"""Check decoded RGB pixels after applying JPEG orientation to a PNG delivery."""
import argparse
import json
from pathlib import Path

MAX_PIXELS = 4_000_000
MAX_BYTES = 32_000_000


def check(source, delivered):
    from PIL import Image, ImageOps

    source, delivered = Path(source), Path(delivered)
    if any(path.stat().st_size > MAX_BYTES for path in (source, delivered)):
        raise ValueError("file exceeds limit")
    with Image.open(source) as before, Image.open(delivered) as after:
        for image, kind in ((before, "JPEG"), (after, "PNG")):
            if (image.format != kind or image.mode != "RGB" or
                    getattr(image, "n_frames", 1) != 1 or
                    image.width * image.height > MAX_PIXELS or
                    image.info.get("icc_profile") or "transparency" in image.info):
                raise ValueError("requires bounded, single-frame RGB JPEG and PNG without ICC or transparency")
        orientation = before.getexif().get(274, 1)
        if orientation not in range(1, 9) or after.getexif().get(274, 1) != 1:
            raise ValueError("requires recognized JPEG orientation and upright PNG metadata")
        expected = ImageOps.exif_transpose(before)
        same_size = expected.size == after.size
        exact = same_size and expected.tobytes() == after.tobytes()
        return {
            "jpeg_orientation": orientation,
            "expected_size": list(expected.size),
            "delivered_size": list(after.size),
            "exact_decoded_rgb": exact,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("delivered", type=Path)
    args = parser.parse_args()
    try:
        report = check(args.source, args.delivered)
    except (OSError, ValueError, ImportError) as exc:
        parser.exit(2, f"Check unavailable: {exc}\n")
    print(json.dumps(report))
    return 0 if report["exact_decoded_rgb"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
