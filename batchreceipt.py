"""Run an existing batch CLI and verify its declared artifacts per input."""
import argparse
from contextlib import contextmanager, redirect_stdout
import csv
import hashlib
import io
import json
import math
import ntpath
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys
import tempfile
import unicodedata


__version__ = "0.1.0b3.dev0"


class ContractError(ValueError):
    pass


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ContractError(f"duplicate JSON key: {key!r}")
        obj[key] = value
    return obj


def bad_constant(value):
    raise ContractError(f"non-JSON number: {value}")


def read_json(path):
    with path.open(encoding="utf-8") as stream:
        return json.load(stream, object_pairs_hook=unique_object,
                         parse_constant=bad_constant)


def output_parts(value):
    if not isinstance(value, str):
        raise ContractError("artifact path must be a string")
    if any(0xD800 <= ord(char) <= 0xDFFF for char in value):
        raise ContractError(f"artifact path contains an unpaired Unicode surrogate: {value!r}")
    parts = value.split("/")
    forbidden = set('<>:"\\|?*')
    reserved = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"} | {
        f"{kind}{suffix}" for kind in ("COM", "LPT")
        for suffix in "123456789¹²³"
    }
    if any(not part or part in {".", ".."} or part.endswith((".", " "))
           or part.split(".")[0].rstrip(" ").upper() in reserved
           or any(c in forbidden or ord(c) < 32 for c in part)
           for part in parts) or ntpath.isabs(value):
        raise ContractError(f"artifact path must be portable and relative: {value!r}")
    return tuple(parts)


def portable_name_key(part):
    # Unicode canonical caseless matching, used only for comparison.
    return unicodedata.normalize("NFD", unicodedata.normalize("NFD", part).casefold())


def load_contract(path, *, strict_directory_names=False):
    return validate_contract(read_json(path), strict_directory_names=strict_directory_names)


def valid_sha256(value):
    return (isinstance(value, str) and len(value) == 64
            and all(c in "0123456789abcdef" for c in value))


def load_pinned_contract(path, expected, *, strict_directory_names=False):
    """Hash and validate the same loaded bytes; never reread for parsing."""
    if not valid_sha256(expected):
        raise ContractError("required contract SHA-256 must be 64 lowercase hexadecimal digits")
    raw = path.read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if actual != expected:
        raise ContractError("contract SHA-256 does not match the approved bytes")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                      parse_constant=bad_constant)
    return validate_contract(data, strict_directory_names=strict_directory_names), actual


def valid_record_identity(value):
    return (isinstance(value, str) and bool(value.strip())
            and (value.isascii() or not any(0xD800 <= ord(char) <= 0xDFFF for char in value)))


def validate_contract(data, *, strict_directory_names=False):
    if (not isinstance(data, dict) or set(data) != {"version", "inputs"}
            or type(data["version"]) is not int or data["version"] != 1
            or not isinstance(data["inputs"], list) or not data["inputs"]):
        raise ContractError("expected a version 1 contract with nonempty inputs")
    ids, targets = set(), {}
    directory_spellings = {}
    for item in data["inputs"]:
        if (not isinstance(item, dict) or set(item) != {"id", "artifacts"}
                or not isinstance(item["id"], str) or not item["id"].strip()
                or not isinstance(item["artifacts"], list) or not item["artifacts"]):
            raise ContractError("each input needs an id and at least one artifact")
        ident = item["id"]
        if ident in ids:
            raise ContractError(f"duplicate input id: {ident!r}")
        ids.add(ident)
        for art in item["artifacts"]:
            if (not isinstance(art, dict) or set(art) - {"path", "kind", "identity_key", "columns", "expected_rows", "expected_sha256", "expected_null_counts", "csv_record_ending", "jsonl_identity_key", "expected_jsonl_ids", "csv_identity_column", "expected_csv_ids"}
                    or "path" not in art or art.get("kind", "file") not in
                    ("file", "nonempty", "json", "csv", "jsonl")):
                raise ContractError(f"invalid artifact for {ident!r}")
            key = art.get("identity_key")
            if "identity_key" in art and (art.get("kind") != "json"
                                         or not isinstance(key, str) or not key):
                raise ContractError("identity_key requires kind=json and a nonempty key")
            if "jsonl_identity_key" in art or "expected_jsonl_ids" in art:
                roster = art.get("expected_jsonl_ids")
                if (art.get("kind") != "jsonl"
                        or not valid_record_identity(art.get("jsonl_identity_key"))
                        or not isinstance(roster, list)
                        or any(not valid_record_identity(value) for value in roster)
                        or len(set(roster)) != len(roster)
                        or ("expected_rows" in art and art["expected_rows"] != len(roster))):
                    raise ContractError("JSONL identity requires jsonl_identity_key, distinct expected_jsonl_ids and consistent expected_rows")
            if "csv_identity_column" in art or "expected_csv_ids" in art:
                roster = art.get("expected_csv_ids")
                column = art.get("csv_identity_column")
                if (art.get("kind") != "csv"
                        or not valid_record_identity(column)
                        or not isinstance(roster, list)
                        or any(not valid_record_identity(value) for value in roster)
                        or len(set(roster)) != len(roster)
                        or ("expected_rows" in art and art["expected_rows"] != len(roster))):
                    raise ContractError("CSV identity requires csv_identity_column, distinct ordered expected_csv_ids and consistent expected_rows")
            if "columns" in art:
                columns = art["columns"]
                if (art.get("kind") != "csv" or not isinstance(columns, list)
                        or not columns or any(not isinstance(c, str) or not c.strip() for c in columns)
                        or len(set(columns)) != len(columns)):
                    raise ContractError("columns requires kind=csv and distinct nonblank header names")
                if "csv_identity_column" in art and art["csv_identity_column"] not in columns:
                    raise ContractError("CSV identity column must be in the declared columns")
            if "expected_rows" in art and (art.get("kind") not in ("csv", "jsonl")
                                           or type(art["expected_rows"]) is not int
                                           or art["expected_rows"] < 0):
                raise ContractError("expected_rows requires kind=csv or jsonl and a nonnegative integer")
            if "expected_null_counts" in art:
                counts = art["expected_null_counts"]
                if (art.get("kind") != "csv" or len(art.get("columns", [])) < 2
                        or not isinstance(counts, dict) or not counts
                        or not set(counts) <= set(art["columns"])
                        or any(type(count) is not int or count < 0
                               or ("expected_rows" in art and count > art["expected_rows"])
                               for count in counts.values())):
                    raise ContractError("expected_null_counts requires kind=csv, at least two explicit columns, and nonnegative per-column counts")
            if "csv_record_ending" in art and ("expected_null_counts" not in art
                    or art["csv_record_ending"] not in ("crlf", "lf")):
                raise ContractError("csv_record_ending requires expected_null_counts and crlf or lf")
            if "expected_sha256" in art:
                digest = art["expected_sha256"]
                if not valid_sha256(digest):
                    raise ContractError("expected_sha256 requires 64 lowercase hexadecimal digits")
            original = output_parts(art["path"])
            parts = tuple(portable_name_key(part) for part in original)
            if strict_directory_names:
                for depth in range(1, len(parts)):
                    prefix, spelling = parts[:depth], original[:depth]
                    previous = directory_spellings.setdefault(prefix, spelling)
                    if previous != spelling:
                        raise ContractError("directory name collision: "
                                            f"{'/'.join(previous)!r} and {'/'.join(spelling)!r}")
            if parts in targets:
                raise ContractError(f"output collision: {ident!r} and {targets[parts]!r}"
                                    f" both target {art['path']!r}")
            targets[parts] = ident
    for parts in targets:
        for length in range(1, len(parts)):
            if parts[:length] in targets:
                raise ContractError(f"file/directory collision: {'/'.join(parts)!r}")
    return data["inputs"]


def validate_contract_main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate an explicit BatchReceipt JSON contract without a producer or stage.",
        allow_abbrev=False,
    )
    parser.add_argument("contract", type=Path)
    parser.add_argument("--strict-directory-names", action="store_true")
    parser.add_argument("--require-contract-sha256",
                        help="require exact independently approved contract bytes")
    args = parser.parse_args(argv)
    try:
        if args.require_contract_sha256 is not None:
            inputs, pinned = load_pinned_contract(args.contract, args.require_contract_sha256,
                                                  strict_directory_names=args.strict_directory_names)
        else:
            inputs = load_contract(args.contract, strict_directory_names=args.strict_directory_names)
            pinned = None
        kinds = {}
        count = 0
        for item in inputs:
            for artifact in item["artifacts"]:
                kind = artifact.get("kind", "file")
                kinds[kind] = kinds.get(kind, 0) + 1
                count += 1
        report = {"version": 1, "phase": "contract_preflight", "contract_valid": True,
                  "inputs": len(inputs), "artifacts": count, "artifact_kinds": kinds,
                  "strict_directory_names": args.strict_directory_names}
        if pinned is not None:
            report["contract_sha256"] = pinned
    except (OSError, ValueError, RecursionError) as exc:
        print(json.dumps({"version": 1, "phase": "contract_preflight", "contract_valid": False,
                          "preflight_error": str(exc)}, ensure_ascii=True))
        return 2
    print(json.dumps(report, ensure_ascii=True))
    return 0


def contract_from_csv(path, *, strict_directory_names=False):
    """Compile explicit spreadsheet-exported rows, without guessing artifact names."""
    by_id = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, None)
        required = ["input_id", "path", "kind"]
        optional = {"expected_sha256", "identity_key", "expected_rows", "columns_json", "expected_null_counts_json", "csv_record_ending", "jsonl_identity_key", "expected_jsonl_ids_json", "csv_identity_column", "expected_csv_ids_json"}
        if (header is None or header[:3] != required
                or len(set(header)) != len(header)
                or any(name not in optional for name in header[3:])):
            raise ContractError("expected CSV header input_id,path,kind followed by unique optional"
                                " expected_sha256,identity_key,expected_rows,columns_json,expected_null_counts_json,csv_record_ending,jsonl_identity_key,expected_jsonl_ids_json,csv_identity_column,expected_csv_ids_json columns")
        for row in reader:
            if len(row) != len(header):
                raise ContractError(f"expected {len(header)} fields at CSV line {reader.line_num}")
            ident, target, kind = row[:3]
            item = by_id.setdefault(ident, {"id": ident, "artifacts": []})
            artifact = {"path": target, "kind": kind}
            # A literal empty cell opts out; do not trim identifiers, names,
            # digests or values. Structural options use the same JSON validator.
            for name, value in zip(header[3:], row[3:]):
                if value == "":
                    continue
                if name == "expected_rows":
                    if not value.isascii() or not value.isdecimal() or len(value) > 19:
                        raise ContractError("expected_rows CSV cell must contain 1–19 ASCII digits")
                    artifact[name] = int(value)
                elif name in ("columns_json", "expected_null_counts_json", "expected_jsonl_ids_json", "expected_csv_ids_json"):
                    try:
                        artifact[name.removesuffix("_json")] = json.loads(value, object_pairs_hook=unique_object,
                                                                            parse_constant=bad_constant)
                    except (ValueError, RecursionError) as exc:
                        raise ContractError(f"{name} CSV cell must contain valid JSON") from exc
                else:
                    artifact[name] = value
            item["artifacts"].append(artifact)
    data = {"version": 1, "inputs": list(by_id.values())}
    validate_contract(data, strict_directory_names=strict_directory_names)
    return data


def contract_main(argv=None):
    parser = argparse.ArgumentParser(
        description="Compile a validated BatchReceipt contract from an explicit CSV table.",
        allow_abbrev=False,
    )
    parser.add_argument("table", type=Path)
    parser.add_argument("--out", required=True, type=Path,
                        help="new JSON contract file (never overwrites)")
    parser.add_argument("--strict-directory-names", action="store_true")
    parser.add_argument("--csv-field-limit", type=csv_field_budget,
                        help="explicit native CSV field limit in Unicode characters (1–4194304)")
    args = parser.parse_args(argv)
    try:
        with cli_csv_field_limit(args.csv_field_limit):
            data = contract_from_csv(args.table,
                                     strict_directory_names=args.strict_directory_names)
        payload = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        with args.out.open("xb") as stream:
            stream.write(payload)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    print(f"Validated {len(data['inputs'])} input IDs.")
    return 0



def retry_selection(inputs, receipt, contract_sha256):
    """Select whole input contracts from a complete, trusted diagnostic receipt."""
    if (not isinstance(receipt, dict) or type(receipt.get("version")) is not int
            or receipt["version"] != 1 or receipt.get("contract_sha256") != contract_sha256
            or receipt.get("ok") is not False
            or type(receipt.get("producer_exit")) is not int or receipt["producer_exit"] != 0
            or "launch_error" not in receipt or receipt["launch_error"] is not None
            or receipt.get("producer_timed_out", False) is not False
            or "preflight_error" in receipt or "file_identities" in receipt):
        raise ContractError("expected a pinned failed artifact receipt from a completed producer")
    inventory = receipt.get("stage_inventory")
    expected_count = sum(len(item["artifacts"]) for item in inputs)
    if (not isinstance(inventory, dict) or inventory.get("complete") is not True
            or type(inventory.get("expected_count")) is not int
            or inventory["expected_count"] != expected_count
            or inventory.get("unexpected_files") != [] or inventory.get("unsupported_entries") != []
            or not isinstance(inventory.get("missing_files"), list)):
        raise ContractError("complete, unambiguous exact-stage inventory required")
    rows = receipt.get("inputs")
    if not isinstance(rows, list) or len(rows) != len(inputs):
        raise ContractError("receipt does not cover the original input roster")
    selectable = {"ok", "not_in_inventory", "empty", "invalid_json", "wrong_identity",
                  "invalid_csv", "wrong_header", "wrong_row_count", "wrong_null_count", "wrong_csv_ids", "invalid_jsonl", "wrong_jsonl_ids", "wrong_digest"}
    selected, missing = [], []
    for item, row in zip(inputs, rows):
        if (not isinstance(row, dict) or row.get("id") != item["id"]
                or not isinstance(row.get("artifacts"), list)
                or len(row["artifacts"]) != len(item["artifacts"])):
            raise ContractError("receipt input or artifact roster differs")
        statuses = []
        for artifact, observed in zip(item["artifacts"], row["artifacts"]):
            if not isinstance(observed, dict) or observed.get("path") != artifact["path"]:
                raise ContractError("receipt artifact path differs")
            status = observed.get("status")
            if not isinstance(status, str) or status not in selectable:
                raise ContractError("receipt contains unavailable or unsupported artifact evidence")
            if status == "not_in_inventory":
                missing.append(artifact["path"])
            statuses.append(status)
        matched = all(status == "ok" for status in statuses)
        if row.get("ok") is not matched:
            raise ContractError("receipt row verdict differs from artifact statuses")
        if not matched:
            selected.append(item)
    ids = [item["id"] for item in selected]
    if (not ids or receipt.get("retry_candidates") != ids
            or inventory["missing_files"] != sorted(missing)
            or type(inventory.get("observed_regular_count")) is not int
            or inventory["observed_regular_count"] != expected_count - len(missing)):
        raise ContractError("receipt retry selection or inventory does not reconcile")
    return {"version": 1, "inputs": selected}


def retry_contract_main(argv=None):
    parser = argparse.ArgumentParser(
        description="Select whole candidate inputs into a new contract; never launch a producer.",
        allow_abbrev=False)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--require-contract-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--strict-directory-names", action="store_true")
    args = parser.parse_args(argv)
    try:
        inputs, pinned = load_pinned_contract(args.contract, args.require_contract_sha256,
                                              strict_directory_names=args.strict_directory_names)
        with args.receipt.open("rb") as stream:
            raw = stream.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            raise ContractError("receipt exceeds 8 MiB selection budget")
        receipt = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                             parse_constant=bad_constant)
        selected = retry_selection(inputs, receipt, pinned)
        validate_contract(selected, strict_directory_names=args.strict_directory_names)
        payload = (json.dumps(selected, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        with args.out.open("xb") as stream:
            stream.write(payload)
        report = {"version": 1, "phase": "retry_contract_selection", "producer_executed": False,
                  "retry_authorized": False, "selected_input_ids": [item["id"] for item in selected["inputs"]],
                  "source_contract_sha256": pinned, "receipt_sha256": hashlib.sha256(raw).hexdigest(),
                  "selected_contract_sha256": hashlib.sha256(payload).hexdigest()}
    except (OSError, ValueError, RecursionError) as exc:
        print(json.dumps({"version": 1, "phase": "retry_contract_selection",
                          "producer_executed": False, "retry_authorized": False,
                          "preflight_error": str(exc)}, ensure_ascii=True))
        return 2
    print(json.dumps(report, ensure_ascii=True))
    return 0


def csv_field_budget(value):
    try:
        limit = int(value)
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError("CSV field limit must be an integer") from None
    if not 1 <= limit <= 4 * 1024 * 1024:
        raise argparse.ArgumentTypeError("CSV field limit must be 1–4194304 Unicode characters")
    return limit


@contextmanager
def cli_csv_field_limit(limit):
    """Explicit CLI-scoped native parser setting; not a concurrent library API."""
    if limit is None:
        yield
        return
    previous = csv.field_size_limit(limit)
    try:
        yield
    finally:
        csv.field_size_limit(previous)


def nullable_csv_rows(stream, record_ending="crlf"):
    """Explicit quote-all-nonnull dialect; quoted empty is text, bare empty null.

    Read bounded chunks and respect the usual decoded-character field budget.
    Record endings are declared CRLF or LF; embedded CR/LF remain quoted.
    Do not accept mixed record endings.
    """
    if record_ending not in ("crlf", "lf"):
        raise csv.Error("unsupported nullable CSV record ending")
    terminator = "\r" if record_ending == "crlf" else "\n"
    row, field = [], []
    field_length = 0
    state = "start"
    limit = csv.field_size_limit()
    for chunk in iter(lambda: stream.read(65536), ""):
        i = 0
        while i < len(chunk):
            if state == "quoted":
                # Quote-free spans have no state transitions. Retain them as
                # a chunk rather than one Python object per decoded character.
                end = chunk.find('"', i)
                if end == -1:
                    end = len(chunk)
                field_length += end - i
                if field_length > limit:
                    raise csv.Error(f"field larger than field limit ({limit})")
                if end > i:
                    field.append(chunk[i:end])
                if end < len(chunk):
                    state = "quote_end"
                    i = end + 1
                else:
                    i = end
                continue
            char = chunk[i]
            i += 1
            if state == "record_cr":
                if char != "\n":
                    raise csv.Error("expected CRLF")
                yield row
                row, state = [], "start"
            elif state == "quote_end" and char == '"':
                field.append(char)
                field_length += 1
                state = "quoted"
            elif state in ("start", "quote_end") and char in (",", terminator):
                row.append(None if state == "start" else "".join(field))
                field = []
                field_length = 0
                if char == terminator and record_ending == "lf":
                    yield row
                    row, state = [], "start"
                else:
                    state = "record_cr" if char == terminator else "start"
            elif state == "start" and char == '"':
                state = "quoted"
            else:
                raise csv.Error("invalid nullable CSV field or record")
            if field_length > limit:
                raise csv.Error(f"field larger than field limit ({limit})")
    if row or field or state != "start":
        raise csv.Error("unterminated nullable CSV record")


def inspect_csv_stream(stream, art):
    """Check parsed record count, not physical lines or file bytes."""
    null_counts = art.get("expected_null_counts")
    try:
        reader = (nullable_csv_rows(stream, art.get("csv_record_ending", "crlf"))
                  if null_counts is not None else csv.reader(stream, strict=True))
        header = next(reader, None)
        if (not header or any(not isinstance(name, str) or not name.strip() for name in header)
                or len(set(header)) != len(header)):
            return "invalid_csv"
        if "columns" in art and header != art["columns"]:
            return "wrong_header"
        roster = art.get("expected_csv_ids")
        identity_index = None
        if roster is not None:
            column = art["csv_identity_column"]
            if column not in header:
                return "wrong_header"
            identity_index = header.index(column)
        wrong_identity = False
        # The header is already unique. Resolve selected columns in one
        # walk instead of repeating a full header search for each column.
        selected = ({name: index for index, name in enumerate(header) if name in null_counts}
                    if null_counts is not None else {})
        if null_counts is not None and len(selected) != len(null_counts):
            raise ValueError("selected null count column absent")
        observed_nulls = dict.fromkeys(selected, 0)
        count = 0
        for row in reader:
            if len(row) != len(header):
                return "invalid_csv"
            if roster is not None and (
                    count >= len(roster) or row[identity_index] != roster[count]):
                wrong_identity = True
            count += 1
            for name, index in selected.items():
                if row[index] is None:
                    observed_nulls[name] += 1
    except UnicodeError:
        return "invalid_csv"
    except csv.Error as exc:
        if str(exc) == f"field larger than field limit ({csv.field_size_limit()})":
            return "csv_field_limit"
        return "invalid_csv"
    if "expected_rows" in art and count != art["expected_rows"]:
        return "wrong_row_count"
    if null_counts is not None and observed_nulls != null_counts:
        return "wrong_null_count"
    if roster is not None and (wrong_identity or count != len(roster)):
        return "wrong_csv_ids"
    return "ok"


def inspect_csv(path, art):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return inspect_csv_stream(stream, art)


def inspect_jsonl_stream(stream, art):
    """Check one JSON value per LF-delimited UTF-8 record, not splitlines()."""
    count = 0
    remaining = set(art["expected_jsonl_ids"]) if "expected_jsonl_ids" in art else None
    wrong_identity = False
    key = art.get("jsonl_identity_key")
    # Reuse a strict decoder across physical records; the scanner resets
    # per-record state, while duplicate-member and nonfinite hooks stay on.
    decoder = json.JSONDecoder(object_pairs_hook=unique_object,
                               parse_constant=bad_constant)
    try:
        for line in stream:
            value = (decoder.decode(line) if isinstance(line, str) else
                     json.loads(line, object_pairs_hook=unique_object, parse_constant=bad_constant))
            count += 1
            if remaining is not None:
                ident = value.get(key) if isinstance(value, dict) else None
                if not valid_record_identity(ident) or ident not in remaining:
                    wrong_identity = True
                else:
                    remaining.remove(ident)
    except (UnicodeError, ValueError, RecursionError):
        return "invalid_jsonl"
    if remaining is not None and (remaining or wrong_identity):
        return "wrong_jsonl_ids"
    if "expected_rows" in art:
        return "ok" if count == art["expected_rows"] else "wrong_row_count"
    return "ok" if count or remaining is not None else "empty"


def inspect_jsonl(path, art):
    with path.open(encoding="utf-8", newline="\n") as stream:
        return inspect_jsonl_stream(stream, art)


class HashingInput(io.RawIOBase):
    """Hash exactly the bytes supplied to the parser, without a second open."""
    def __init__(self, source):
        super().__init__()
        self.source = source
        self.digest = hashlib.sha256()
        self.length = 0

    def readable(self):
        return True

    def readinto(self, buffer):
        count = self.source.readinto(buffer)
        if count:
            self.digest.update(memoryview(buffer)[:count])
            self.length += count
        return count


def same_file_stamp(a, b, *, same_api=False):
    return (os.path.samestat(a, b) and a.st_size == b.st_size
            and a.st_mtime_ns == b.st_mtime_ns
            and (not same_api or a.st_ctime_ns == b.st_ctime_ns))


def inspect_pinned_artifact(path, art, ident, observed=None):
    """Read a quiet file once; bind semantic checks to the hashed input bytes."""
    initial = path.lstat()
    size = initial.st_size
    if (not stat.S_ISREG(initial.st_mode)
            or getattr(initial, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
        return "unreadable", None
    kind = art.get("kind", "file")
    if kind == "nonempty" and not size:
        return "empty", size
    with path.open("rb") as source:
        before = os.fstat(source.fileno())
        if not same_file_stamp(initial, before):
            return "unreadable", None
        hashed = HashingInput(source)
        if kind in ("csv", "jsonl", "json"):
            encoding = "utf-8-sig" if kind == "csv" else "utf-8"
            newline = "" if kind == "csv" else "\n" if kind == "jsonl" else None
            with io.TextIOWrapper(io.BufferedReader(hashed), encoding=encoding, newline=newline) as stream:
                if kind == "csv":
                    status = inspect_csv_stream(stream, art)
                elif kind == "jsonl":
                    status = inspect_jsonl_stream(stream, art)
                else:
                    try:
                        value = json.load(stream, object_pairs_hook=unique_object,
                                          parse_constant=bad_constant)
                        status = "ok"
                    except (UnicodeError, ValueError, RecursionError):
                        status = "invalid_json"
                    if status == "ok" and "identity_key" in art and (
                            not isinstance(value, dict) or value.get(art["identity_key"]) != ident):
                        status = "wrong_identity"
        else:
            with io.BufferedReader(hashed) as stream:
                while stream.read(1024 * 1024):
                    pass
            status = "ok"
        after = os.fstat(source.fileno())
        current = path.lstat()
        if not same_file_stamp(before, after, same_api=True) or not same_file_stamp(initial, current, same_api=True):
            return "unreadable", None
        if status != "ok":
            return status, size
        if hashed.length != size:
            return "unreadable", None
        digest = hashed.digest.hexdigest()
        if "expected_sha256" in art and digest != art["expected_sha256"]:
            return "wrong_digest", size
        if observed is not None:
            observed["observed_sha256"] = digest
        return "ok", size


def inspect_artifact(stage, art, ident, observed=None):
    path = stage
    for part in output_parts(art["path"]):
        path = path / part
        # Windows directory junctions need not be symbolic links. Apply
        # the same lstat boundary to every artifact, including unpinned ones.
        try:
            info = path.lstat()
        except (FileNotFoundError, NotADirectoryError):
            return "missing", None
        except OSError:
            return "unreadable", None
        if (stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0)
                & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
            return "symlink", None
    try:
        if not path.exists():
            return "missing", None
        if not path.is_file():
            return "not_regular_file", None
        if "expected_sha256" in art or observed is not None:
            return inspect_pinned_artifact(path, art, ident, observed)
        size = path.stat().st_size
        kind = art.get("kind", "file")
        if kind == "nonempty" and not size:
            return "empty", size
        if kind in ("csv", "jsonl"):
            status = inspect_csv(path, art) if kind == "csv" else inspect_jsonl(path, art)
            if status != "ok":
                return status, size
        if kind == "json":
            try:
                value = read_json(path)
            except (UnicodeError, ValueError, RecursionError):
                return "invalid_json", size
            if "identity_key" in art:
                if not isinstance(value, dict) or value.get(art["identity_key"]) != ident:
                    return "wrong_identity", size
        return "ok", size
    except OSError:
        return "unreadable", None


def scan_stage(stage):
    """Enumerate regular file paths in a quiet stage; never descend through links."""
    root = stage.lstat()
    if (not stat.S_ISDIR(root.st_mode) or getattr(root, "st_file_attributes", 0)
            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
        raise OSError("stage is not an ordinary directory")
    regular, unsupported = set(), []
    stack = [(stage, ())]
    while stack:
        folder, prefix = stack.pop()
        with os.scandir(folder) as entries:
            for entry in entries:
                parts = prefix + (entry.name,)
                rel = "/".join(parts)
                info = entry.stat(follow_symlinks=False)
                reparse = getattr(info, "st_file_attributes", 0) & getattr(
                    stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
                if stat.S_ISLNK(info.st_mode) or reparse:
                    unsupported.append(rel)
                elif stat.S_ISDIR(info.st_mode):
                    stack.append((Path(entry.path), parts))
                elif stat.S_ISREG(info.st_mode):
                    regular.add(rel)
                else:
                    unsupported.append(rel)
    return regular, sorted(unsupported)


def distinct_files(stage, paths):
    """Check pairwise file identity, not content equality or external link count."""
    groups = {}
    for relative in paths:
        current = stage
        parts = output_parts(relative)
        for index, part in enumerate(parts):
            current = current / part
            info = current.lstat()
            reparse = getattr(info, "st_file_attributes", 0) & getattr(
                stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
            expected_kind = stat.S_ISREG if index == len(parts) - 1 else stat.S_ISDIR
            if reparse or not expected_kind(info.st_mode):
                raise OSError("unsupported path for file identity")
        if not getattr(info, "st_ino", 0):
            raise OSError("file identity unavailable")
        groups.setdefault((info.st_dev, info.st_ino), []).append(relative)
    return sorted(sorted(group) for group in groups.values() if len(group) > 1)


def run_contract(inputs, stage, command, *, timeout_seconds=None, exact_stage=False,
                 require_distinct_files=False):
    if not command or not any("{out}" in arg for arg in command):
        raise ContractError("command must include the {out} output-directory placeholder")
    if timeout_seconds is not None and (not math.isfinite(timeout_seconds)
                                        or not 0 < timeout_seconds <= 86400):
        raise ContractError("timeout seconds must be finite, positive and at most 86400")
    stage = stage.absolute()
    stage.mkdir(exist_ok=False)
    root_identity = stage.lstat()
    if (not stat.S_ISDIR(root_identity.st_mode) or getattr(root_identity, "st_file_attributes", 0)
            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
        raise ContractError("stage must be a newly created ordinary directory")
    argv = [arg.replace("{out}", str(stage)) for arg in command]
    launch_error = None
    timed_out = False
    try:
        proc = subprocess.run(argv, stdout=sys.stderr, check=False, timeout=timeout_seconds)
        exit_code = proc.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
        exit_code = None
    except OSError as exc:
        launch_error = exc.__class__.__name__
        exit_code = None
    try:
        after = stage.lstat()
        stage_ok = (stat.S_ISDIR(after.st_mode)
                    and not getattr(after, "st_file_attributes", 0)
                    & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
                    and os.path.samestat(root_identity, after))
    except OSError:
        stage_ok = False
    observed = inspect_stage(inputs, stage, stage_ok=stage_ok,
                             exact_stage=exact_stage,
                             require_distinct_files=require_distinct_files)
    result = {"version": 1, "ok": exit_code == 0 and observed["ok"],
              "producer_exit": exit_code, "launch_error": launch_error,
              **{key: value for key, value in observed.items() if key not in {"version", "ok"}}}
    if timeout_seconds is not None:
        result["producer_timed_out"] = timed_out
    return result


def inspect_stage(inputs, stage, *, stage_ok, exact_stage, require_distinct_files,
                  hash_ids=None):
    """Shared artifact/inventory checks, without producer or filesystem writes."""
    inventory = None
    regular = set()
    if exact_stage:
        expected = {art["path"] for item in inputs for art in item["artifacts"]}
        try:
            if not stage_ok:
                raise OSError("stage replaced")
            regular, unsupported = scan_stage(stage)
            inventory = {"complete": True, "expected_count": len(expected),
                         "observed_regular_count": len(regular),
                         "unexpected_files": sorted(regular - expected),
                         "missing_files": sorted(expected - regular),
                         "unsupported_entries": unsupported}
        except OSError:
            inventory = {"complete": False, "expected_count": len(expected),
                         "observed_regular_count": None, "unexpected_files": None,
                         "missing_files": None, "unsupported_entries": None}
    rows = []
    for item in inputs:
        ident = item["id"]
        artifacts = []
        for art in item["artifacts"]:
            observed = {} if hash_ids is not None and ident in hash_ids else None
            if not stage_ok:
                status, size = "stage_replaced", None
            elif inventory is not None and not inventory["complete"]:
                status, size = "inventory_unavailable", None
            elif inventory is not None and art["path"] not in regular:
                status, size = "not_in_inventory", None
            else:
                status, size = inspect_artifact(stage, art, ident, observed)
            row = {"path": art["path"], "status": status, "bytes": size,
                   "identity_checked": status == "ok" and "identity_key" in art}
            if observed:
                row.update(observed)
            if "expected_sha256" in art:
                row["sha256_matches"] = True if status == "ok" else False if status == "wrong_digest" else None
            artifacts.append(row)
        rows.append({"id": ident, "ok": all(a["status"] == "ok" for a in artifacts),
                     "artifacts": artifacts})
    retry = [r["id"] for r in rows if not r["ok"]]
    result = {"version": 1, "ok": not retry,
              "inputs": rows, "retry_candidates": retry}
    if inventory is not None:
        result["stage_inventory"] = inventory
        result["ok"] = (result["ok"] and inventory["complete"]
                        and not inventory["unexpected_files"]
                        and not inventory["missing_files"]
                        and not inventory["unsupported_entries"])
    if require_distinct_files:
        paths = [art["path"] for item in inputs for art in item["artifacts"]]
        try:
            if not stage_ok or retry:
                raise OSError("declared artifacts unavailable")
            aliases = distinct_files(stage, paths)
            evidence = {"complete": True, "expected_count": len(paths),
                        "alias_groups": aliases}
        except OSError:
            evidence = {"complete": False, "expected_count": len(paths),
                        "alias_groups": None}
        result["file_identities"] = evidence
        result["ok"] = result["ok"] and evidence["complete"] and not evidence["alias_groups"]
    return result


def verify_stage_main(argv=None):
    parser = argparse.ArgumentParser(
        description="Read-only verification of an existing quiet delivery directory.",
        allow_abbrev=False)
    parser.add_argument("--contract", required=True, type=Path)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--strict-directory-names", action="store_true")
    parser.add_argument("--require-distinct-files", action="store_true")
    parser.add_argument("--require-contract-sha256")
    parser.add_argument("--csv-field-limit", type=csv_field_budget,
                        help="explicit native CSV field limit in Unicode characters (1–4194304)")
    args = parser.parse_args(argv)
    try:
        if args.require_contract_sha256 is not None:
            inputs, pinned = load_pinned_contract(args.contract, args.require_contract_sha256,
                                                  strict_directory_names=args.strict_directory_names)
        else:
            inputs = load_contract(args.contract, strict_directory_names=args.strict_directory_names)
            pinned = None
        stage = args.stage.absolute()
        before = stage.lstat()
        if (not stat.S_ISDIR(before.st_mode) or getattr(before, "st_file_attributes", 0)
                & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
            raise ContractError("stage must be an existing ordinary directory")
        with cli_csv_field_limit(args.csv_field_limit):
            result = inspect_stage(inputs, stage, stage_ok=True, exact_stage=True,
                                   require_distinct_files=args.require_distinct_files)
        if args.csv_field_limit is not None:
            result["csv_field_limit"] = args.csv_field_limit
        try:
            after = stage.lstat()
            stable = (stat.S_ISDIR(after.st_mode) and os.path.samestat(before, after)
                      and not getattr(after, "st_file_attributes", 0)
                      & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))
        except OSError:
            stable = False
        artifact_ok = result.pop("ok")
        result.update(phase="stage_verification", producer_executed=False,
                      artifacts_match=artifact_ok and stable, stage_identity_stable=stable)
        if pinned is not None:
            result["contract_sha256"] = pinned
    except (OSError, ValueError, RecursionError) as exc:
        print(json.dumps({"version": 1, "phase": "stage_verification",
                          "producer_executed": False, "artifacts_match": False,
                          "preflight_error": str(exc)}, ensure_ascii=True))
        return 2
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["artifacts_match"] else 1



def recovery_root(path):
    info = path.lstat()
    if (not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0)
            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
        raise ContractError("recovery stages must be existing ordinary directories")
    return info


def recovery_matches(inputs, receipt, pin, original_stage, recovered_stage, *, include_byte_roster=False):
    """Recheck complete input groups across disjoint stages; never combine files."""
    selection = retry_selection(inputs, receipt, pin)["inputs"]
    original_stage, recovered_stage = original_stage.absolute(), recovered_stage.absolute()
    a, b = recovery_root(original_stage), recovery_root(recovered_stage)
    ar, br = original_stage.resolve(), recovered_stage.resolve()
    if os.path.samestat(a, b) or ar.is_relative_to(br) or br.is_relative_to(ar):
        raise ContractError("recovery stages must be disjoint")
    limit = receipt.get("csv_field_limit")
    if limit is not None and (type(limit) is not int or not 1 <= limit <= 4 * 1024 * 1024):
        raise ContractError("invalid receipt CSV field limit")
    selected_ids = {i["id"] for i in selection}
    old_hash_ids = {i["id"] for i in inputs} - selected_ids if include_byte_roster else None
    new_hash_ids = selected_ids if include_byte_roster else None
    with cli_csv_field_limit(limit):
        before = inspect_stage(inputs, original_stage, stage_ok=True, exact_stage=True,
                               require_distinct_files=False, hash_ids=old_hash_ids)
        recovered = inspect_stage(selection, recovered_stage, stage_ok=True, exact_stage=True,
                                  require_distinct_files=False, hash_ids=new_hash_ids)
    try:
        stable = (os.path.samestat(a, recovery_root(original_stage))
                  and os.path.samestat(b, recovery_root(recovered_stage)))
    except (OSError, ContractError):
        stable = False
    old_rows = {r["id"]: r for r in before["inputs"]}
    new_rows = {r["id"]: r for r in recovered["inputs"]}
    rows = []
    for item in inputs:
        ident = item["id"]
        source = "recovered" if ident in selected_ids else "original"
        row = (new_rows if source == "recovered" else old_rows)[ident]
        rows.append(dict(row, source_stage=source))
    old_inventory = before["stage_inventory"]
    new_inventory = recovered["stage_inventory"]
    clean_old = (old_inventory["complete"] and not old_inventory["unexpected_files"]
                 and not old_inventory["unsupported_entries"])
    clean_new = (new_inventory["complete"] and not new_inventory["unexpected_files"]
                 and not new_inventory["unsupported_entries"] and not new_inventory["missing_files"])
    matches = stable and clean_old and clean_new and all(row["ok"] for row in rows)
    result = {"version": 1, "phase": "recovery_verification", "producer_executed": False,
              "artifacts_match": matches, "stage_identities_stable": stable,
              "source_contract_sha256": pin, "inputs": rows,
              "unmatched_inputs": [row["id"] for row in rows if not row["ok"]],
              "original_inventory": old_inventory, "recovered_inventory": new_inventory}
    if include_byte_roster:
        # Only expose a *complete* roster after all acceptance checks pass.
        # Unselected original groups and selected recovery groups are scanned
        # and hashed within their semantic read, not chosen from an assembly.
        result["selected_byte_roster"] = None
        if matches:
            result["selected_byte_roster"] = [
                {"input_id": r["id"], "source_stage": r["source_stage"],
                 "path": art["path"], "size": art["bytes"], "sha256": art["observed_sha256"]}
                for r in rows for art in r["artifacts"]
            ]
        for row in rows:
            for artifact in row["artifacts"]:
                artifact.pop("observed_sha256", None)
    if limit is not None:
        result["csv_field_limit"] = limit
    return result


def verify_recovery_main(argv=None):
    parser = argparse.ArgumentParser(
        description="Read-only logical acceptance across original and recovered delivery stages.",
        allow_abbrev=False)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--require-contract-sha256", required=True)
    parser.add_argument("--original-stage", type=Path, required=True)
    parser.add_argument("--recovered-stage", type=Path, required=True)
    parser.add_argument("--strict-directory-names", action="store_true")
    parser.add_argument("--include-byte-roster", action="store_true",
                        help="hash accepted selected source bytes during semantic verification")
    args = parser.parse_args(argv)
    try:
        inputs, pin = load_pinned_contract(args.contract, args.require_contract_sha256,
                                           strict_directory_names=args.strict_directory_names)
        with args.receipt.open("rb") as stream:
            raw = stream.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            raise ContractError("receipt exceeds 8 MiB selection budget")
        receipt = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                             parse_constant=bad_constant)
        result = recovery_matches(inputs, receipt, pin, args.original_stage, args.recovered_stage,
                                  include_byte_roster=args.include_byte_roster)
        result["receipt_sha256"] = hashlib.sha256(raw).hexdigest()
    except (OSError, ValueError, RecursionError, RuntimeError, KeyError) as exc:
        print(json.dumps({"version": 1, "phase": "recovery_verification",
                          "producer_executed": False, "artifacts_match": False,
                          "preflight_error": str(exc)}, ensure_ascii=True))
        return 2
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["artifacts_match"] else 1


def demo():
    """Run three real synthetic producer cases in a private temporary directory."""
    inputs = validate_contract({"version": 1, "inputs": [
        {"id": ident, "artifacts": [
            {"path": ident + ".json", "kind": "json", "identity_key": "id"}
        ]} for ident in ("a", "b")
    ]})
    producer = """
import json
from pathlib import Path
import sys
stage, mode = Path(sys.argv[1]), sys.argv[2]
for ident in ("a", "b"):
    if mode == "missing" and ident == "b":
        continue
    value = "a" if mode == "wrong_identity" and ident == "b" else ident
    (stage / (ident + ".json")).write_text(json.dumps({"id": value}), encoding="utf-8")
"""
    cases = {}
    with tempfile.TemporaryDirectory(prefix="batchreceipt-demo-") as directory:
        for mode in ("complete", "missing", "wrong_identity"):
            cases[mode] = run_contract(inputs, Path(directory) / mode,
                                       [sys.executable, "-I", "-S", "-c", producer, "{out}", mode],
                                       timeout_seconds=30)
    expected = {"complete": "ok", "missing": "missing", "wrong_identity": "wrong_identity"}
    matched = all(
        row["producer_exit"] == 0
        and row["ok"] == (name == "complete")
        and row["retry_candidates"] == ([] if name == "complete" else ["b"])
        and row["inputs"][0]["artifacts"][0]["status"] == "ok"
        and row["inputs"][1]["artifacts"][0]["status"] == expected[name]
        for name, row in cases.items()
    )
    return {"demo_ok": matched, "synthetic": True,
            "temporary_artifacts_removed": True, "cases": cases}



def recovery_demo():
    """Replay a failed delivery and two explicitly separate fictional reruns."""
    plan = {"version": 1, "inputs": [
        {"id": "a", "artifacts": [{"path": "a.json", "kind": "json", "identity_key": "id"}]},
        {"id": "b", "artifacts": [
            {"path": "b.json", "kind": "json", "identity_key": "id"},
            {"path": "b.csv", "kind": "csv", "expected_rows": 1, "columns": ["id"]},
        ]},
    ]}
    producer = """
from pathlib import Path
import sys
stage, mode = Path(sys.argv[1]), sys.argv[2]
if mode == "first":
    (stage / "a.json").write_bytes(b'{"id":"a"}')
    (stage / "b.json").write_bytes(b'{"id":"b"}')
else:
    (stage / "b.csv").write_bytes(b"id\\nb\\n")
    if mode == "complete":
        (stage / "b.json").write_bytes(b'{"id":"b"}')
"""
    def invoke(*args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(list(map(str, args)))
        return code, json.loads(out.getvalue())

    def snapshot(folder):
        return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in folder.rglob("*") if p.is_file()}

    with tempfile.TemporaryDirectory(prefix="batchreceipt-recovery-demo-") as directory:
        root = Path(directory)
        contract, receipt, selected = (root / n for n in ("contract.json", "receipt.json", "selected.json"))
        contract.write_bytes(json.dumps(plan, ensure_ascii=True).encode("utf-8"))
        pin = hashlib.sha256(contract.read_bytes()).hexdigest()
        original = root / "original"
        first_code, first = invoke("--contract", contract, "--require-contract-sha256", pin,
                                   "--stage", original, "--exact-stage", "--timeout-seconds", "30",
                                   "--", sys.executable, "-I", "-S", "-c", producer, "{out}", "first")
        receipt.write_bytes(json.dumps(first, ensure_ascii=True).encode("utf-8"))
        original_before = snapshot(original)
        stages_before_selection = sorted(p.name for p in root.iterdir())
        select_code, selection = invoke("--select-retry-contract", "--contract", contract,
                                        "--receipt", receipt, "--require-contract-sha256", pin,
                                        "--out", selected)
        selected_only = sorted(p.name for p in root.iterdir()) == sorted(stages_before_selection + ["selected.json"])
        cases = {}
        for mode in ("partial", "complete"):
            stage = root / mode
            # These are fixed demo producers, not an automatic retry of a user command.
            rerun_code, rerun = invoke("--contract", selected, "--require-contract-sha256",
                                       selection["selected_contract_sha256"], "--stage", stage,
                                       "--exact-stage", "--timeout-seconds", "30",
                                       "--", sys.executable, "-I", "-S", "-c", producer, "{out}", mode)
            before = snapshot(root)
            verify_code, verified = invoke("--verify-recovery", "--contract", contract,
                                           "--receipt", receipt, "--require-contract-sha256", pin,
                                           "--original-stage", original, "--recovered-stage", stage)
            cases[mode] = {
                "producer_exit": rerun["producer_exit"], "producer_receipt_exit": rerun_code,
                "verification_exit": verify_code, "artifacts_match": verified["artifacts_match"],
                "unmatched_inputs": verified["unmatched_inputs"],
                "source_stages": {r["id"]: r["source_stage"] for r in verified["inputs"]},
                "verification_read_only": before == snapshot(root) and not verified["producer_executed"],
            }
        first_summary = {"producer_exit": first["producer_exit"], "receipt_exit": first_code,
                         "retry_candidates": first["retry_candidates"]}
        selection_summary = {
            "exit": select_code, "selected_input_ids": selection["selected_input_ids"],
            "selected_paths": [a["path"] for i in read_json(selected)["inputs"] for a in i["artifacts"]],
            "producer_executed": selection["producer_executed"], "retry_authorized": selection["retry_authorized"],
            "only_selection_created": selected_only,
        }
        original_unchanged = original_before == snapshot(original)
    removed = not root.exists()
    expected_sources = {"a": "original", "b": "recovered"}
    matched = (
        first_summary == {"producer_exit": 0, "receipt_exit": 1, "retry_candidates": ["b"]}
        and selection_summary == {"exit": 0, "selected_input_ids": ["b"],
                                  "selected_paths": ["b.json", "b.csv"], "producer_executed": False,
                                  "retry_authorized": False, "only_selection_created": True}
        and all(cases[m] == {"producer_exit": 0, "producer_receipt_exit": code,
                             "verification_exit": code, "artifacts_match": code == 0,
                             "unmatched_inputs": unmatched, "source_stages": expected_sources,
                             "verification_read_only": True}
                for m, code, unmatched in (("partial", 1, ["b"]), ("complete", 0, [])))
        and original_unchanged and removed
    )
    return {"demo_ok": matched, "synthetic": True, "first": first_summary,
            "selection": selection_summary, "cases": cases,
            "original_unchanged": original_unchanged, "temporary_artifacts_removed": removed}


MULTIHEADER_MAX_BYTES = 4 * 1024 * 1024
MULTIHEADER_MAX_CELLS = 500_000


def _multiheader_scan(raw, *, ragged):
    if not isinstance(raw, bytes) or len(raw) > MULTIHEADER_MAX_BYTES:
        raise ValueError("CSV byte budget exceeded")
    text = raw.decode("utf-8-sig")
    if "\x00" in text:
        raise ValueError("NUL is not supported")
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    top, lower = next(reader, None), next(reader, None)
    if not top or not lower or not 2 <= len(top) <= 1024 or len(lower) != len(top):
        raise ValueError("two equally wide header records required")
    columns = tuple(zip(top[1:], lower[1:]))
    if any(not a.strip() or not b.strip() for a,b in columns) or len(set(columns)) != len(columns):
        raise ValueError("distinct complete two-level headers required")
    # One index field; no inferred index row or implicit index columns.
    if not top[0].strip() or lower[0] != "":
        raise ValueError("explicit single index header required")
    def records():
        seen=set()
        for row in reader:
            if not row or not row[0].strip() or row[0] in seen:
                raise ValueError("blank or duplicate index")
            if len(row) > len(top) or (not ragged and len(row) != len(top)):
                raise ValueError("unexpected record width")
            if (len(seen)+1)*len(top) > MULTIHEADER_MAX_CELLS:
                raise ValueError("cell budget exceeded")
            seen.add(row[0])
            # The contract explicitly equates trailing absence with a blank cell.
            short=len(top)-len(row)
            yield row[0],tuple(row[1:]+[""]*short),short
        if not seen:
            raise ValueError("at least one data row required")
    return (tuple(top),tuple(lower)),records()


def read_multiheader_csv(raw, *, ragged):
    headers,records=_multiheader_scan(raw,ragged=ragged)
    rows={}
    short=0
    for ident,values,absent in records:
        rows[ident]=values
        short+=absent
    return headers,rows,short


def review_multiheader_csv(source, candidate, source_sha256):
    if not isinstance(source,bytes) or hashlib.sha256(source).hexdigest()!=source_sha256:
        raise ValueError("approved source digest mismatch")
    expected, a, short = read_multiheader_csv(source,ragged=True)
    actual, records = _multiheader_scan(candidate,ragged=False)
    same_header = expected == actual
    same_roster = True
    order=iter(a)
    sentinel=object()
    count=shared=changed=0
    for ident,values,_ in records:
        count+=1
        if next(order,sentinel)!=ident:
            same_roster=False
        if ident in a:
            shared+=1
            if same_header:
                changed+=sum(x!=y for x,y in zip(a[ident],values))
    same_roster=same_roster and count==len(a)
    if not same_header:changed=None
    return {"matched":same_header and same_roster and changed==0,
            "header_matches":same_header,"row_roster_matches":same_roster,
            "source_rows":len(a),"candidate_rows":count,"source_trailing_absences":short,
            "missing_rows":len(a)-shared,"extra_rows":count-shared,"changed_cells":changed}


def multiheader_review_main(argv=None):
    parser = argparse.ArgumentParser(description="Verify literal two-header CSV delivery with independently pinned source")
    parser.add_argument("source",type=Path)
    parser.add_argument("candidate",type=Path)
    parser.add_argument("--source-sha256",required=True)
    args=parser.parse_args(argv)
    try:
        def read(path):
            with path.open("rb") as f:
                return f.read(MULTIHEADER_MAX_BYTES+1)
        result=review_multiheader_csv(read(args.source),read(args.candidate),args.source_sha256)
    except (ValueError,OSError,csv.Error) as exc:
        parser.exit(2,f"Cannot verify: {type(exc).__name__}\n")
    print(json.dumps(result,sort_keys=True,indent=2))
    return 0 if result["matched"] else 1



def pad_multiheader_csv(source, source_sha256):
    if not isinstance(source,bytes) or len(source)>MULTIHEADER_MAX_BYTES or hashlib.sha256(source).hexdigest()!=source_sha256:
        raise ValueError("bounded approved source required")
    headers,records = _multiheader_scan(source,ragged=True)
    # Stream the independently validated source records straight into
    # UTF-8 bytes, without retaining a second full row dictionary or
    # complete Unicode output. CRLF preserves embedded CR/LF quoting.
    with io.BytesIO() as sink:
        with io.TextIOWrapper(sink,encoding="utf-8",newline="") as stream:
            writer=csv.writer(stream,lineterminator="\r\n")
            writer.writerows(headers)
            for key,values,_ in records:
                writer.writerow((key,*values))
            stream.flush()
            output=sink.getvalue()
    if len(output)>MULTIHEADER_MAX_BYTES:
        raise ValueError("padded output exceeds byte budget")
    receipt=review_multiheader_csv(source,output,source_sha256)
    if not receipt["matched"]:
        raise ValueError("independent literal review failed")
    return output,receipt


def multiheader_pad_main(argv=None):
    p=argparse.ArgumentParser(description="Pad a pinned two-header CSV into a new, exclusive rectangular file")
    p.add_argument("source",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--source-sha256",required=True)
    a=p.parse_args(argv)
    try:
        with a.source.open("rb") as f:
            source=f.read(MULTIHEADER_MAX_BYTES+1)
        output,receipt=pad_multiheader_csv(source,a.source_sha256)
        # No in-place modification, overwrite or automatic retry.
        with a.output.open("xb") as f:
            if f.write(output)!=len(output):
                raise OSError("short write")
        with a.output.open("rb") as f:
            delivered=f.read(MULTIHEADER_MAX_BYTES+1)
        if delivered!=output:
            raise OSError("delivered bytes differ")
    except (ValueError,OSError,csv.Error) as exc:
        p.exit(2,f"Cannot prepare: {type(exc).__name__}\n")
    print(json.dumps(dict(receipt,output_sha256=hashlib.sha256(delivered).hexdigest()),sort_keys=True,indent=2))




INDEX_MAX_BYTES=8*1024*1024
INDEX_MAX_ROWS=100000
INDEX_MAX_COLUMNS=256


def index_csv_schema(plan):
    if type(plan) is not dict or set(plan)!={"index_name","columns","null_values"}:
        raise ValueError("explicit CSV plan required")
    index=plan["index_name"]
    cols=plan["columns"]
    nulls=plan["null_values"]
    if (type(index) is not str or not index or type(cols) is not list or not 1<=len(cols)<=INDEX_MAX_COLUMNS
        or any(type(c) is not str or not c for c in cols) or len(set(cols))!=len(cols) or index in cols
        or type(nulls) is not dict or not set(nulls)<=set(cols)):
        raise ValueError("unsupported index and column plan")
    for markers in nulls.values():
        if type(markers) is not list or any(type(m) is not str for m in markers) or len(set(markers))!=len(markers):
            raise ValueError("literal per-column null markers required")
    return index,cols,nulls


def _index_csv_iter(raw,plan,pin):
    if len(raw)>INDEX_MAX_BYTES or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("approved source digest or size")
    index,cols,_=index_csv_schema(plan)
    text=raw.decode("utf-8-sig")
    if "\x00" in text:raise ValueError("NUL is outside scope")
    reader=csv.reader(io.StringIO(text,newline=""),strict=True)
    header=next(reader,None)
    if header!=cols:
        raise ValueError("approved data header does not match")
    def records():
        seen=set()
        for ordinal,row in enumerate(reader):
            if ordinal>=INDEX_MAX_ROWS or (ordinal+1)*(len(cols)+1)>500_000 or len(row)!=len(cols)+1 or not row[0] or row[0] in seen:
                raise ValueError("row width, identity or budget")
            seen.add(row[0])
            yield row
    return index,cols,records()


def index_csv_records(raw,plan,pin):
    index,cols,rows=_index_csv_iter(raw,plan,pin)
    return index,cols,list(rows)


def index_csv_expected(raw,plan,pin):
    _,cols,rows=index_csv_records(raw,plan,pin)
    markers={c:set(plan["null_values"].get(c,[])) for c in cols}
    return {"columns":cols,"index":[r[0] for r in rows],
            "values":[[None if v in markers[c] else v for c,v in zip(cols,r[1:])] for r in rows]}


def normalize_index_csv_header(raw,plan,pin):
    """Normalize and independently compare the complete literal row order.

    Local Python 3.12, 80,000 mixed Unicode and multiline rows with
    five data columns: byte-identical 1,900,654-byte output compared
    with db5c113. Traced extra peak 64,290,777 -> 19,078,430 bytes;
    three-run median 0.366 -> 0.392 s (extra source parse). Inputs
    already allocated; not total RSS or a general CSV speed claim.
    """
    index,cols,rows=_index_csv_iter(raw,plan,pin)
    # Stream validated records into UTF-8, retaining neither a full row
    # roster nor a Unicode copy of the complete normalized output.
    with io.BytesIO() as sink:
        with io.TextIOWrapper(sink,encoding="utf-8",newline="") as stream:
            writer=csv.writer(stream,lineterminator="\r\n")
            writer.writerow([index,*cols]);writer.writerows(rows)
            stream.flush()
            normalized=sink.getvalue()
    if len(normalized)>INDEX_MAX_BYTES:
        raise ValueError("normalized byte budget")
    # Re-read the pinned original and the generated bytes independently.
    # A separate parser verifies the complete ordered literal row roster,
    # including quoted CR/LF, without materializing either table.
    _,_,expected=_index_csv_iter(raw,plan,pin)
    with io.TextIOWrapper(io.BytesIO(normalized),encoding="utf-8",newline="") as stream:
        actual=csv.reader(stream,strict=True)
        if next(actual,None)!=[index,*cols]:
            raise ValueError("normalized record mismatch")
        for row in expected:
            if next(actual,None)!=row:
                raise ValueError("normalized record mismatch")
        if next(actual,None) is not None:
            raise ValueError("normalized record mismatch")
    return normalized


def review_index_csv(raw,plan,pin,observed):
    """Compare the ordered literal table without staging all source rows.

    Local Python 3.12 comparison to f2ad220: 80,000 source rows,
    five literal columns (480,000 including the index), one incorrect
    final received row. Full receipts agree. Extra traced peak during
    review fell from 37,776,561 to 16,228,211 bytes; three-run medians
    were 0.413 s and 0.268 s. Inputs were already allocated: this is
    not total process RSS or a claim about file parsing in general.
    """
    _,expected_cols,records=_index_csv_iter(raw,plan,pin)
    if type(observed) is not dict or set(observed)!={"columns","index","values"}:
        raise ValueError("observed literal table required")
    cols,ids,rows=(observed[k] for k in ("columns","index","values"))
    if (type(cols) is not list or any(type(v) is not str for v in cols) or
        type(ids) is not list or any(v is not None and type(v) is not str for v in ids) or
        type(rows) is not list or len(rows)>INDEX_MAX_ROWS or
        any(type(r) is not list or any(v is not None and type(v) is not str for v in r) for r in rows)):
        raise ValueError("observed columns, IDs and cells must be literal text/null")
    markers=[set(plan["null_values"].get(c,[])) for c in expected_cols]
    count=id_diffs=cell_diffs=0
    # Compare source records once, preserving physical roster order and the
    # literal null policy. Never stop source validation after a mismatch.
    for i,row in enumerate(records):
        count=i+1
        id_diffs+=i>=len(ids) or ids[i]!=row[0]
        values=[None if v in m else v for m,v in zip(markers,row[1:])]
        cell_diffs+=i>=len(rows) or rows[i]!=values
    id_diffs+=max(0,len(ids)-count)
    cell_diffs+=max(0,len(rows)-count)
    col_match=cols==expected_cols
    return {"matched":col_match and not id_diffs and not cell_diffs,
            "columns_matched":col_match,"index_matched":not id_diffs,"values_matched":not cell_diffs,
            "index_differences":id_diffs,"different_value_rows":cell_diffs,
            "expected_rows":count,"observed_rows":len(rows),"approved_sha256":pin}


def index_csv_parse_json(raw):
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate JSON key")
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=unique)


def index_csv_read(path):
    with path.open("rb") as f:
        raw=f.read(INDEX_MAX_BYTES+1)
    if len(raw)>INDEX_MAX_BYTES:raise ValueError("input byte budget")
    return raw


def index_csv_review_main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("plan",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-source-sha256",required=True)
    p.add_argument("--require-plan-sha256",required=True)
    args=p.parse_args(argv)
    try:
        raw_plan=index_csv_read(args.plan)
        if hashlib.sha256(raw_plan).hexdigest()!=args.require_plan_sha256:
            raise ValueError("approved plan digest")
        raw_observed=index_csv_read(args.observed)
        result=review_index_csv(index_csv_read(args.source),index_csv_parse_json(raw_plan),args.require_source_sha256,index_csv_parse_json(raw_observed))
        result["plan_sha256"]=args.require_plan_sha256
        result["observed_sha256"]=hashlib.sha256(raw_observed).hexdigest()
    except (ValueError,TypeError,OSError,UnicodeError,csv.Error,RecursionError):
        p.exit(2,"CSV index evidence unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])



def index_csv_normalize_main(argv=None):
    p=argparse.ArgumentParser(description="Normalize the pinned leading CSV index header into a new exclusive file")
    p.add_argument("source",type=Path);p.add_argument("plan",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--require-source-sha256",required=True)
    p.add_argument("--require-plan-sha256",required=True)
    a=p.parse_args(argv)
    try:
        source=index_csv_read(a.source);raw_plan=index_csv_read(a.plan)
        if hashlib.sha256(raw_plan).hexdigest()!=a.require_plan_sha256:
            raise ValueError("approved plan digest")
        plan=index_csv_parse_json(raw_plan)
        output=normalize_index_csv_header(source,plan,a.require_source_sha256)
        row_count=len(index_csv_records(source,plan,a.require_source_sha256)[2])
        with a.output.open("xb") as f:
            if f.write(output)!=len(output):raise OSError("short write")
        if index_csv_read(a.output)!=output:raise OSError("delivered bytes differ")
    except (ValueError,TypeError,OSError,csv.Error,RecursionError):
        p.exit(2,"CSV index normalization unavailable\n")
    print(json.dumps({"matched":True,"source_sha256":a.require_source_sha256,
                      "plan_sha256":a.require_plan_sha256,
                      "output_sha256":hashlib.sha256(output).hexdigest(),"rows":row_count},sort_keys=True))
    return 0


TIFF_MAX_PAGES=1024
TIFF_MAX_ENTRIES=4096

def inspect_tiff_container(stream, size):
    def read_at(offset, length):
        if offset < 0 or length < 0 or offset+length > size:
            raise ValueError("TIFF extent outside file")
        stream.seek(offset)
        raw=stream.read(length)
        if len(raw)!=length:raise ValueError("short TIFF read")
        return raw
    header=read_at(0,8)
    if header[:2] not in (b"II",b"MM"):raise ValueError("byte order")
    endian="<" if header[:2]==b"II" else ">"
    def unpack(fmt,offset):
        return struct.unpack(endian+fmt, read_at(offset,struct.calcsize(endian+fmt)))
    version=struct.unpack_from(endian+"H",header,2)[0]
    if version==42:
        kind,countfmt,offsetfmt,size_count,size_entry,size_offset,min_offset="classic","H","I",2,12,4,8
        pos=unpack("I",4)[0]
    elif version==43:
        if unpack("HH",4)!=(8,0):raise ValueError("BigTIFF offset header")
        kind,countfmt,offsetfmt,size_count,size_entry,size_offset,min_offset="bigtiff","Q","Q",8,20,8,16
        pos=unpack("Q",8)[0]
    else:raise ValueError("TIFF version")
    pages=[];seen=set()
    if not pos:raise ValueError("empty TIFF IFD chain")
    while pos:
        if pos < min_offset or pos%2 or pos in seen or len(seen)>=TIFF_MAX_PAGES:
            raise ValueError("IFD chain bounds")
        seen.add(pos)
        count=unpack(countfmt,pos)[0]
        if not 1<=count<=TIFF_MAX_ENTRIES:raise ValueError("IFD entry count")
        end=pos+size_count+count*size_entry
        following=unpack(offsetfmt,end)[0]
        compression=None
        for i in range(count):
            start=pos+size_count+i*size_entry
            tag,typ=unpack("HH",start)
            if tag!=259:continue
            if compression is not None or typ!=3 or unpack(offsetfmt,start+4)[0]!=1:
                raise ValueError("ambiguous compression tag")
            compression=unpack("H",start+4+size_offset)[0]
            if compression<1:raise ValueError("invalid compression code")
        if compression is None:raise ValueError("explicit compression required")
        pages.append(compression)
        pos=following
    return {"container":kind,"page_compression":pages}

def review_tiff_container(stream,size,container,compressions):
    if container not in ("classic","bigtiff") or not 1<=len(compressions)<=TIFF_MAX_PAGES or any(
        type(x) is not int or not 1<=x<=65535 for x in compressions):
        raise ValueError("explicit container and ordered compression codes required")
    observed=inspect_tiff_container(stream,size)
    return {"matched":observed=={"container":container,"page_compression":compressions},
            "expected_container":container,"expected_page_compression":compressions,
            "observed":observed,"pixel_integrity_checked":False}

def tiff_container_main(argv):
    p=argparse.ArgumentParser(description="Inspect TIFF container and main-page compression without decoding pixels.",allow_abbrev=False)
    p.add_argument("path",type=Path)
    p.add_argument("--container",choices=("classic","bigtiff"),required=True)
    p.add_argument("--compression",type=int,action="append",required=True,
                   help="repeat exact TIFF compression tag code for each ordered main page")
    a=p.parse_args(argv)
    try:
        with a.path.open("rb") as f:
            before=os.fstat(f.fileno())
            if not stat.S_ISREG(before.st_mode):raise ValueError("regular file required")
            report=review_tiff_container(f,before.st_size,a.container,a.compression)
            after=os.fstat(f.fileno())
            if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
                raise ValueError("source changed during check")
    except (ValueError,OSError,struct.error,OverflowError):
        p.exit(2,"TIFF container evidence unavailable\n")
    print(json.dumps(report,sort_keys=True));return int(not report["matched"])



XLSX_FILTER_MAX=8*1024*1024
XLSX_FILTER_S="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
XLSX_FILTER_R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
XLSX_FILTER_P="http://schemas.openxmlformats.org/package/2006/relationships"

def xlsx_filter_column(number):
    if type(number) is not int or not 1<=number<=16384:raise ValueError("Excel column bound")
    chars=[]
    while number:
        number,rest=divmod(number-1,26);chars.append(chr(65+rest))
    return "".join(reversed(chars))

def xlsx_filter_expected(plan):
    if (type(plan) is not dict or set(plan)!={"sheet","start_row","start_col","data_rows","columns"}
            or type(plan["sheet"]) is not str or not plan["sheet"] or len(plan["sheet"])>31):
        raise ValueError("explicit flat export plan required")
    r,c,n,m=(plan[k] for k in ("start_row","start_col","data_rows","columns"))
    if (any(type(v) is not int for v in (r,c,n,m)) or r<0 or c<0 or n<1 or m<1
            or r+n+1>1048576 or c+m>16384):
        raise ValueError("flat header and nonempty data within Excel bounds required")
    return f"{xlsx_filter_column(c+1)}{r+1}:{xlsx_filter_column(c+m)}{r+n+1}"

def xlsx_filter_valid_range(ref):
    import re
    if not isinstance(ref,str):return False
    match=re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]{0,6}):([A-Z]{1,3})([1-9][0-9]{0,6})",ref)
    if not match:return False
    def number(chars):
        n=0
        for char in chars:n=n*26+ord(char)-64
        return n
    a,b,c,d=match.groups();x1,y1,x2,y2=number(a),int(b),number(c),int(d)
    return 1<=x1<=x2<=16384 and 1<=y1<=y2<=1048576 and (x1,y1)!=(x2,y2)

def xlsx_filter_review(path,plan_bytes,pin):
    import re
    import xml.etree.ElementTree as ET
    from zipfile import ZipFile
    if type(plan_bytes) is not bytes or not 0<len(plan_bytes)<=16384 or hashlib.sha256(plan_bytes).hexdigest()!=pin:
        raise ValueError("approved export plan pin")
    plan=json.loads(plan_bytes.decode("utf8"),object_pairs_hook=unique_object,parse_constant=bad_constant)
    wanted=xlsx_filter_expected(plan)
    def tag(ns,name):return "{"+ns+"}"+name
    with Path(path).open("rb") as stream:
        before=os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size>XLSX_FILTER_MAX:
            raise ValueError("bounded XLSX required")
        with ZipFile(stream) as archive:
            infos=archive.infolist();names=[i.filename for i in infos]
            if len(infos)>1000 or len(set(names))!=len(names) or sum(i.file_size for i in infos)>64*1024*1024:
                raise ValueError("ambiguous or oversized workbook")
            def parse(name):
                info=archive.getinfo(name)
                if info.file_size>XLSX_FILTER_MAX:raise ValueError("selected XML exceeds budget")
                content=archive.read(info).decode("utf-8-sig")
                if "<!DOCTYPE" in content.upper() or "<!ENTITY" in content.upper():
                    raise ValueError("unsupported XML declarations")
                return ET.fromstring(content)
            S,R,P=XLSX_FILTER_S,XLSX_FILTER_R,XLSX_FILTER_P
            book=parse("xl/workbook.xml")
            if book.tag!=tag(S,"workbook"):raise ValueError("unsupported workbook")
            sheets=[el for el in book.findall(f"{tag(S,'sheets')}/{tag(S,'sheet')}") if el.get("name")==plan["sheet"]]
            if len(sheets)!=1:raise ValueError("ambiguous worksheet")
            rid=sheets[0].get(tag(R,"id"));rels=parse("xl/_rels/workbook.xml.rels")
            if rels.tag!=tag(P,"Relationships") or not rid:raise ValueError("worksheet relationships")
            matches=[el for el in rels.findall(tag(P,"Relationship")) if el.get("Id")==rid]
            if len(matches)!=1 or matches[0].get("Type")!=R+"/worksheet" or matches[0].get("TargetMode","Internal")!="Internal":
                raise ValueError("unsupported worksheet relationship")
            target=matches[0].get("Target","")
            if target.startswith("/xl/"):name=target[1:]
            elif target.startswith("worksheets/"):name="xl/"+target
            else:raise ValueError("unsupported worksheet target")
            if not re.fullmatch(r"xl/worksheets/[A-Za-z0-9_-]+\.xml",name):
                raise ValueError("unsupported worksheet path")
            page=parse(name)
            if page.tag!=tag(S,"worksheet"):raise ValueError("unsupported worksheet")
            elements=page.findall(tag(S,"autoFilter"))
            if len(elements)>1:raise ValueError("ambiguous AutoFilter")
            observed=elements[0].get("ref") if elements else None
        after=os.fstat(stream.fileno())
        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
            raise ValueError("source changed during review")
    status="missing" if not elements else "invalid" if not xlsx_filter_valid_range(observed) else "matched" if observed==wanted else "different"
    return {"matched":status=="matched","range_status":status,"expected_range":wanted,
            "observed_range":observed if isinstance(observed,str) and len(observed)<=32 else None,
            "scope":"flat_header_index_free_export_range"}

def xlsx_filter_bounds_main(argv=None):
    import xml.etree.ElementTree as ET
    from zipfile import BadZipFile
    p=argparse.ArgumentParser(description="Verify an independently approved flat XLSX AutoFilter rectangle.",allow_abbrev=False)
    p.add_argument("xlsx",type=Path);p.add_argument("plan",type=Path)
    p.add_argument("--require-plan-sha256",required=True);a=p.parse_args(argv)
    try:
        with a.plan.open("rb") as f:raw=f.read(16385)
        result=xlsx_filter_review(a.xlsx,raw,a.require_plan_sha256)
    except (ValueError,OSError,KeyError,TypeError,RuntimeError,BadZipFile,ET.ParseError,RecursionError):
        p.exit(2,"filter range evidence unavailable\n")
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])


PPTX_CHART_C="{http://schemas.openxmlformats.org/drawingml/2006/chart}"
PPTX_CHART_AXES={PPTX_CHART_C+x for x in ("catAx","valAx","dateAx","serAx")}
def pptx_chart_axis_number(node):
    import re
    val=node.get("val","").strip(" \r\n\t")
    if len(val)>32 or not re.fullmatch(r"[+-]?[0-9]+",val):return None
    return int(val)

def pptx_chart_axis_review_xml(root):
    if root.tag!=PPTX_CHART_C+"chartSpace":raise ValueError("chart space")
    areas=root.findall(PPTX_CHART_C+"chart/"+PPTX_CHART_C+"plotArea")
    if len(areas)!=1:raise ValueError("unique plot area")
    p=areas[0]
    declarations=[];cross=[];plots=[];missing=0
    for e in p:
        if e.tag in PPTX_CHART_AXES:
            ids=e.findall(PPTX_CHART_C+"axId");refs=e.findall(PPTX_CHART_C+"crossAx")
            if len(ids)!=1 or len(refs)!=1:missing+=1;continue
            declarations.append(pptx_chart_axis_number(ids[0]));cross.append(pptx_chart_axis_number(refs[0]))
        elif e.tag.startswith(PPTX_CHART_C) and e.tag.endswith("Chart"):
            plots.append([pptx_chart_axis_number(n) for n in e.findall(PPTX_CHART_C+"axId")])
    if not plots or len(plots)>32 or len(declarations)>64 or sum(map(len,plots))>256:raise ValueError("bounded charts")
    vals=declarations+cross+[v for row in plots for v in row]
    invalid=sum(v is None or not 0<=v<=0xffffffff for v in vals)
    known=set(declarations)-{None}
    duplicate=len(known)!=len([v for v in declarations if v is not None])
    unknown=sum(v not in known for v in cross+[n for row in plots for n in row])
    self_cross=sum(a is not None and a==b for a,b in zip(declarations,cross))
    repeated_plot=sum(len(row)!=len(set(row)) for row in plots)
    unreferenced=len(known-{v for row in plots for v in row})
    applicable=bool(vals or missing)
    return {"matches":applicable and not(invalid or missing or duplicate or unknown or self_cross or repeated_plot or unreferenced),"applicable":applicable,
            "axis_declarations":len(declarations),"axis_identifier_nodes":len(vals),"invalid_unsigned_ids":invalid,
            "malformed_axis_declarations":missing,"duplicate_axis_declaration":duplicate,"unknown_references":unknown,
            "self_crossings":self_cross,"repeated_plot_axis_ids":repeated_plot,"unreferenced_axes":unreferenced,
            "scope":"selected chart axis ID unsigned 32-bit value and direct reference graph; not full OOXML validation"}
def pptx_chart_axis_review(path,chart_part,pin):
    import re
    import xml.etree.ElementTree as ET
    from zipfile import ZipFile
    with Path(path).open("rb") as f:raw=f.read(32*1024*1024+1)
    if len(raw)>32*1024*1024:raise ValueError("package byte budget")
    if hashlib.sha256(raw).hexdigest()!=pin or not re.fullmatch(r"ppt/charts/[A-Za-z0-9_-]+\.xml",chart_part):raise ValueError("approved package and selected chart part")
    with ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if len(infos)>10000 or sum(i.file_size for i in infos)>128*1024*1024 or len({i.filename for i in infos})!=len(infos):raise ValueError("package roster")
        info=z.getinfo(chart_part)
        if info.file_size>8*1024*1024:raise ValueError("chart XML budget")
        xml=z.read(info).decode("utf-8-sig")
        if "<!DOCTYPE" in xml.upper() or "<!ENTITY" in xml.upper():raise ValueError("unsupported XML declarations")
        root=ET.fromstring(xml)
    return pptx_chart_axis_review_xml(root)
def pptx_chart_axis_main(argv=None):
    import xml.etree.ElementTree as ET
    from zipfile import BadZipFile
    p=argparse.ArgumentParser(description="Verify an explicitly approved PPTX chart axis graph",allow_abbrev=False);p.add_argument("pptx",type=Path);p.add_argument("--part",required=True);p.add_argument("--require-sha256",required=True);a=p.parse_args(argv)
    try:r=pptx_chart_axis_review(a.pptx,a.part,a.require_sha256)
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,ET.ParseError,BadZipFile):p.exit(2,"chart axis evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return 2 if not r["applicable"] else int(not r["matches"])

def pptx_chart_roster_review(path,pin):
    """Check directly slide-bound chart parts, not only a caller selected part."""
    import re
    import xml.etree.ElementTree as ET
    from zipfile import ZipFile
    pns="{http://schemas.openxmlformats.org/presentationml/2006/main}"
    rns="{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    relns="{http://schemas.openxmlformats.org/package/2006/relationships}"
    relation_type=rns[1:-1]+"/"
    with Path(path).open("rb") as f:raw=f.read(32*1024*1024+1)
    if len(raw)>32*1024*1024 or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("approved package")
    with ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if (len(infos)>10000 or sum(i.file_size for i in infos)>128*1024*1024
                or len({n.casefold() for n in names})!=len(names)):
            raise ValueError("package roster")
        members=set(names)
        def xml(name):
            info=z.getinfo(name)
            if info.file_size>8*1024*1024:raise ValueError("XML budget")
            s=z.read(info).decode("utf-8-sig")
            if "<!DOCTYPE" in s.upper() or "<!ENTITY" in s.upper():raise ValueError("unsupported XML declarations")
            return ET.fromstring(s)
        def relationships(name):
            if name not in members:return {}
            node=xml(name)
            if node.tag!=relns+"Relationships":raise ValueError("relationship root")
            out={}
            for r in node:
                rid=r.get("Id")
                if r.tag!=relns+"Relationship" or not rid or rid in out:
                    raise ValueError("ambiguous relationship")
                out[rid]=r
            return out
        def resolve(r,kind):
            if r is None or r.get("Type")!=relation_type+kind or r.get("TargetMode","Internal")!="Internal":
                raise ValueError("expected direct internal relationship")
            t=r.get("Target","")
            folder="slides" if kind=="slide" else "charts"
            if t.startswith("/ppt/"+folder+"/"):target=t[1:]
            elif kind=="slide" and t.startswith("slides/"):target="ppt/"+t
            elif kind=="chart" and t.startswith("../charts/"):target="ppt/"+t[3:]
            else:raise ValueError("unsupported chart or slide path")
            if not re.fullmatch(r"ppt/"+folder+r"/[A-Za-z0-9_-]+\.xml",target) or target not in members:
                raise ValueError("missing or unsupported target")
            return target
        presentation=xml("ppt/presentation.xml")
        rels=relationships("ppt/_rels/presentation.xml.rels")
        listings=presentation.findall(pns+"sldIdLst")
        if presentation.tag!=pns+"presentation" or len(listings)!=1 or len(listings[0])>1000:
            raise ValueError("bounded slide sequence")
        slides=set();slide_parts=set();bindings=[];reviews={};unused=[]
        for slide in listings[0]:
            sid=slide.get("id","")
            if (slide.tag!=pns+"sldId" or not re.fullmatch("[1-9][0-9]{0,9}",sid)
                    or not 256<=int(sid)<=2147483647 or sid in slides):
                raise ValueError("slide identity")
            slides.add(sid)
            sp=resolve(rels.get(slide.get(rns+"id")),"slide")
            if sp in slide_parts:raise ValueError("duplicate slide part")
            slide_parts.add(sp)
            root=xml(sp)
            if root.tag!=pns+"sld":raise ValueError("slide XML root")
            sr=relationships("ppt/slides/_rels/"+sp.rsplit("/",1)[1]+".rels")
            used=set()
            for i,node in enumerate(root.iter(PPTX_CHART_C+"chart")):
                if len(bindings)>=10000:raise ValueError("chart binding budget")
                rid=node.get(rns+"id")
                cp=resolve(sr.get(rid),"chart");used.add(rid)
                bindings.append(dict(slide_id=sid,slide_part=sp,ordinal=i,chart_part=cp,relationship_id=rid))
                if cp not in reviews:
                    if len(reviews)>=1000:raise ValueError("chart part budget")
                    reviews[cp]=pptx_chart_axis_review_xml(xml(cp))
            unused.extend(dict(slide_id=sid,relationship_id=rid) for rid,r in sr.items()
                          if r.get("Type")==relation_type+"chart" and rid not in used)
        inventory={n for n in members if re.fullmatch(r"ppt/charts/[A-Za-z0-9_-]+\.xml",n)
                   and xml(n).tag==PPTX_CHART_C+"chartSpace"}
        orphan=sorted(inventory-reviews.keys())
        invalid=sorted(n for n,r in reviews.items() if r["applicable"] and not r["matches"])
        return dict(matches=bool(bindings) and not (orphan or unused or invalid),applicable=bool(bindings or inventory),
                    bindings=bindings,chart_reviews=reviews,orphan_chart_parts=orphan,
                    unused_chart_relationships=unused,invalid_attached_chart_parts=invalid,
                    scope="direct presentation slide chart bindings and ordinary axis IDs; orphan/unused IDs rejected by strict roster policy; not master/layout or full OOXML validation")


def pptx_chart_roster_main(argv=None):
    import xml.etree.ElementTree as ET
    from zipfile import BadZipFile
    p=argparse.ArgumentParser(description="Verify the directly attached PPTX chart roster",allow_abbrev=False)
    p.add_argument("pptx",type=Path);p.add_argument("--require-sha256",required=True);a=p.parse_args(argv)
    try:r=pptx_chart_roster_review(a.pptx,a.require_sha256)
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,ET.ParseError,BadZipFile,RecursionError):
        p.exit(2,"chart roster evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return 2 if not r["applicable"] else int(not r["matches"])


def main(argv=None):
    args = sys.argv[1:] if argv is None else list(argv)
    if args == ["--version"]:
        print(__version__)
        return 0
    if args and args[0] == "--validate-contract":
        return validate_contract_main(args[1:])
    if args and args[0] == "--compile-contract":
        return contract_main(args[1:])
    if args and args[0] == "--select-retry-contract":
        return retry_contract_main(args[1:])
    if args and args[0] == "--verify-recovery":
        return verify_recovery_main(args[1:])
    if args and args[0] == "--verify-multiheader-csv":
        return multiheader_review_main(args[1:])
    if args and args[0] == "--pad-multiheader-csv":
        return multiheader_pad_main(args[1:])
    if args and args[0] == "--verify-index-csv":
        return index_csv_review_main(args[1:])
    if args and args[0] == "--normalize-index-csv":
        return index_csv_normalize_main(args[1:])
    if args and args[0] == "--verify-xlsx-filter-bounds":
        return xlsx_filter_bounds_main(args[1:])
    if args and args[0] == "--verify-pptx-chart-roster":
        return pptx_chart_roster_main(args[1:])
    if args and args[0] == "--verify-pptx-chart-axes":
        return pptx_chart_axis_main(args[1:])
    if args and args[0] == "--verify-tiff-container":
        return tiff_container_main(args[1:])
    if args and args[0] == "--verify-stage":
        return verify_stage_main(args[1:])
    if args in (["--demo"], ["--demo-recovery"]):
        try:
            result = recovery_demo() if args == ["--demo-recovery"] else demo()
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            print(json.dumps({"demo_ok": False, "error": str(exc)}, ensure_ascii=True))
            return 2
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 0 if result["demo_ok"] else 1
    parser = argparse.ArgumentParser(
        description=__doc__, allow_abbrev=False,
        epilog="Try --demo, --demo-recovery, --validate-contract CONTRACT, --verify-stage, --compile-contract TABLE --out CONTRACT, --select-retry-contract, or --verify-recovery; for two-header CSV use --verify-multiheader-csv or --pad-multiheader-csv; for a leading index use --verify-index-csv or --normalize-index-csv; for TIFF containers use --verify-tiff-container; for XLSX filter bounds use --verify-xlsx-filter-bounds.",
    )
    parser.add_argument("--contract", required=True, type=Path)
    parser.add_argument("--require-contract-sha256",
                        help="require exact independently approved contract bytes before launch")
    parser.add_argument("--stage", required=True, type=Path,
                        help="new output directory; its parent must exist")
    parser.add_argument("--strict-directory-names", action="store_true",
                        help="reject different spellings of canonically caseless parent directories")
    parser.add_argument("--exact-stage", action="store_true",
                        help="require the complete regular-file inventory, refusing extra files and links")
    parser.add_argument("--require-distinct-files", action="store_true",
                        help="require different reported filesystem identities for declared artifacts")
    parser.add_argument("--csv-field-limit", type=csv_field_budget,
                        help="explicit native CSV field limit in Unicode characters (1–4194304)")
    parser.add_argument("--timeout-seconds", type=float,
                        help="optional direct producer deadline, at most 86400 seconds")
    if args in (["--help"], ["-h"]):
        parser.parse_args(args)
    if "--" not in args:
        parser.error("separate the producer command with --")
    split = args.index("--")
    options = parser.parse_args(args[:split])
    try:
        if options.require_contract_sha256 is not None:
            inputs, pinned = load_pinned_contract(options.contract, options.require_contract_sha256,
                                                  strict_directory_names=options.strict_directory_names)
        else:
            inputs = load_contract(options.contract,
                                   strict_directory_names=options.strict_directory_names)
            pinned = None
        with cli_csv_field_limit(options.csv_field_limit):
            result = run_contract(inputs, options.stage, args[split + 1:],
                                  timeout_seconds=options.timeout_seconds,
                                  exact_stage=options.exact_stage,
                                  require_distinct_files=options.require_distinct_files)
        if options.csv_field_limit is not None:
            result["csv_field_limit"] = options.csv_field_limit
        if pinned is not None:
            result["contract_sha256"] = pinned
    except (OSError, ValueError, RecursionError) as exc:
        print(json.dumps({"version": 1, "ok": False, "preflight_error": str(exc)},
                         ensure_ascii=True))
        return 2
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
