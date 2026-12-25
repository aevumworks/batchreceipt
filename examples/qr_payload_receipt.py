"""Verify one decoded ordinary QR payload in the final local raster, byte-exact."""

import argparse
import json
from pathlib import Path

MAX_PIXELS = 20_000_000
MAX_EXPECTED_BYTES = 4096


def check(image_path, expected_path):
    """Use an independent expected-byte file; do not disclose decoded payloads."""
    from PIL import Image, ImageOps
    import zxingcpp

    with expected_path.open("rb") as stream:
        expected = stream.read(MAX_EXPECTED_BYTES + 1)
    if not 1 <= len(expected) <= MAX_EXPECTED_BYTES:
        raise ValueError("expected payload length outside supported range")
    with Image.open(image_path) as image:
        if (image.format not in ("PNG", "JPEG") or getattr(image, "n_frames", 1) != 1
                or image.width * image.height > MAX_PIXELS):
            raise ValueError("expected bounded single-frame PNG or JPEG")
        rgba = ImageOps.exif_transpose(image).convert("RGBA")
        if rgba.getchannel("A").getextrema() != (255, 255):
            raise ValueError("flatten transparency using the actual delivery background first")
        codes = zxingcpp.read_barcodes(rgba.convert("RGB"), formats=zxingcpp.BarcodeFormat.QRCode)
    n = len(codes)
    match = n == 1 and codes[0].bytes == expected
    status = ("matched" if match else "no_decoded_qr" if n == 0 else
              "multiple_decoded_qr" if n > 1 else "wrong_payload")
    return {"matched": match, "status": status, "decoded_qr_count": n}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("image", type=Path)
    p.add_argument("expected_payload_file", type=Path,
                   help="independently saved bytes, including any trailing newline")
    args = p.parse_args(argv)
    try:
        from PIL import Image
        result = check(args.image, args.expected_payload_file)
    except ImportError:
        print(json.dumps({"matched": False, "status": "missing_optional_dependency"}))
        return 2
    except (OSError, ValueError, RuntimeError, Image.DecompressionBombError):
        print(json.dumps({"matched": False, "status": "invalid_input_or_decoder_error"}))
        return 2
    print(json.dumps(result))
    return 0 if result["matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
