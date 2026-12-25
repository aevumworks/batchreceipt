"""Compare Poppler's reported tag structure and text for two approved local PDFs."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_OUTPUT_BYTES = 1024 * 1024


def pdfinfo(path, *args):
    result = subprocess.run(["pdfinfo", "-enc", "UTF-8", *args, str(path.resolve())],
                            capture_output=True, timeout=20,
                            env={**os.environ, "LC_ALL": "C", "LANG": "C"})
    if result.returncode or result.stderr.strip() or len(result.stdout) > MAX_OUTPUT_BYTES:
        raise ValueError("Poppler structure inspection unavailable")
    return result.stdout.decode("utf-8", errors="strict")


def inspect_structure(path):
    if not path.is_file() or not 1 <= path.stat().st_size <= MAX_FILE_BYTES:
        raise ValueError("expected a local PDF within the input budget")
    details = pdfinfo(path)
    if not re.search(r"(?m)^Tagged:[ \t]+yes[ \t]*$", details):
        raise ValueError("tagged PDF required")
    # An empty or structure-only response is not evidence of a textual order.
    structure = pdfinfo(path, "-struct-text")
    if not structure.strip() or not re.search(r'(?m)^\s+"[^"\r\n]+', structure):
        raise ValueError("no nonempty tagged-text line reported")
    return structure


def compare(reference, candidate):
    before = inspect_structure(reference)
    after = inspect_structure(candidate)
    return {"matched": before == after}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference", type=Path)
    p.add_argument("candidate", type=Path)
    a = p.parse_args()
    try:
        result = compare(a.reference, a.candidate)
    except (OSError, ValueError, subprocess.SubprocessError):
        p.error("unable to compare tagged-text structure; check local PDF and Poppler support")
    print(json.dumps(result))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
