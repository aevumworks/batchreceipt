"""Compile independently authored JSON parameters, without importing pytest."""
import argparse
import hashlib
import json
from pathlib import Path

if __package__:
    from .required_pytest_receipt import parameter_digest
else:
    from required_pytest_receipt import parameter_digest


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def compile_contract(source):
    with source.open("rb") as stream:
        raw = stream.read(256 * 1024 + 1)
    if not raw or len(raw) > 256 * 1024:
        raise ValueError("matrix byte budget")
    matrix = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
    if type(matrix) is not dict or not 1 <= len(matrix) <= 128:
        raise ValueError("required node roster")
    if any(not k.strip() or len(k) > 2048 for k in matrix):
        raise ValueError("bounded exact node ID required")
    table = {ident: parameter_digest(params) for ident, params in matrix.items()}
    result = (json.dumps(table, ensure_ascii=True, sort_keys=True, indent=2) + "\n").encode("ascii")
    if len(result) > 256 * 1024:
        raise ValueError("compiled byte budget")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path, help="trusted intended node IDs mapped to JSON literal parameters")
    parser.add_argument("--out", required=True, type=Path, help="new digest contract; never overwrites")
    args = parser.parse_args()
    try:
        result = compile_contract(args.matrix)
        with args.out.open("xb") as stream:
            stream.write(result)
    except (OSError, ValueError, TypeError, RecursionError):
        parser.exit(2, "Parameter matrix unavailable or output already exists\n")
    print(json.dumps({"node_count": len(json.loads(result)), "sha256": hashlib.sha256(result).hexdigest()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
