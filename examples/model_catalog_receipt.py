"""Check raw Gemini API CLI models-list page output before projecting names."""
import argparse
import json
from pathlib import Path


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object member")
        result[key] = value
    return result


def _constant(_):
    raise ValueError("nonstandard JSON numeric constant")


def audit(lines, producer_exit):
    errors, names, seen_names, seen_tokens = [], [], set(), set()
    pages = 0
    terminal = False
    if producer_exit != 0:
        errors.append({"reason": "producer_nonzero"})
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        page = json.loads(line, object_pairs_hook=_object, parse_constant=_constant)
        if not isinstance(page, dict) or not isinstance(page.get("models"), list):
            raise ValueError(f"line {number}: expected an unprojected models page object")
        token = page.get("nextPageToken", "")
        if not isinstance(token, str):
            raise ValueError(f"line {number}: expected string continuation")
        if terminal:
            errors.append({"reason": "page_after_terminal", "line": number})
        pages += 1
        if token:
            if token in seen_tokens:
                errors.append({"reason": "repeated_continuation", "line": number})
            seen_tokens.add(token)
        else:
            terminal = True
        for model in page["models"]:
            name = model.get("name") if isinstance(model, dict) else None
            if not isinstance(name, str) or not name.strip():
                raise ValueError(f"line {number}: missing nonblank model name")
            if name in seen_names:
                errors.append({"reason": "duplicate_name", "line": number})
            seen_names.add(name)
            names.append(name)
    if not pages:
        errors.append({"reason": "no_pages"})
    elif not terminal:
        errors.append({"reason": "no_observed_terminal"})
    report = dict(matches=not errors, producer_exit=producer_exit, pages=pages,
                  model_count=len(names), distinct_names=len(seen_names), errors=errors)
    return report, names if not errors else None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pages", type=Path)
    p.add_argument("--producer-exit", type=int, required=True)
    p.add_argument("--names", action="store_true", help="Emit names only after all checks pass")
    args = p.parse_args()
    try:
        with args.pages.open(encoding="utf-8", newline="") as stream:
            report, names = audit(stream, args.producer_exit)
    except (OSError, ValueError) as exc:
        p.exit(2, f"Cannot validate catalog: {exc}\n")
    if args.names and report["matches"]:
        print(json.dumps(names, ensure_ascii=True))
    elif args.names:
        import sys
        print(json.dumps(report, indent=2), file=sys.stderr)
    else:
        print(json.dumps(report, indent=2))
    return int(not report["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
