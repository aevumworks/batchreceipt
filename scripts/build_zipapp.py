"""Build a deterministic, standalone BatchReceipt Python zip application."""
import argparse
import hashlib
import io
from pathlib import Path
import zipfile

SOURCE = Path(__file__).resolve().parents[1]


def build(source):
    files = {
        "__main__.py": b"from batchreceipt import main\nraise SystemExit(main())\n",
        "batchreceipt.py": (source / "batchreceipt.py").read_bytes(),
        "LICENSE": (source / "LICENSE").read_bytes(),
    }
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as z:
        for path, content in sorted(files.items()):
            info = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    return archive.getvalue()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args(argv)
    try:
        payload = build(SOURCE)
        with a.out.open("xb") as f:
            f.write(payload)
    except OSError as exc:
        p.error(str(exc))
    print(f"{len(payload)} bytes sha256={hashlib.sha256(payload).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
