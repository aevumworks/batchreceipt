"""Require explicitly named Python unittest cases to finish successfully."""
import argparse
from collections import Counter
import json
import sys
import unittest


class ReceiptResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.started_ids = Counter()
        self.passed_ids = Counter()
        self.skipped_ids = Counter()

    def startTest(self, test):
        self.started_ids[test.id()] += 1
        super().startTest(test)

    def addSuccess(self, test):
        self.passed_ids[test.id()] += 1
        super().addSuccess(test)

    def addSkip(self, test, reason):
        self.skipped_ids[test.id()] += 1
        super().addSkip(test, reason)


def receipt(result, required):
    if not required or len(required) != len(set(required)) or any(not x.strip() for x in required):
        raise ValueError("declare at least one distinct nonblank required test ID")
    cases = {}
    for test_id in required:
        started = result.started_ids[test_id]
        passed = result.passed_ids[test_id]
        skipped = result.skipped_ids[test_id]
        if started == 1 and passed == 1 and not skipped:
            state = "passed"
        elif started > 1:
            state = "repeated"
        elif skipped:
            state = "skipped"
        elif not started:
            state = "missing"
        else:
            state = "not_passed"
        cases[test_id] = state
    all_passed = result.wasSuccessful() and all(v == "passed" for v in cases.values())
    return {"matched": all_passed, "suite_success": result.wasSuccessful(),
            "tests_run": result.testsRun, "required": cases}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True, help="trusted unittest discovery directory")
    parser.add_argument("--pattern", default="test*.py")
    parser.add_argument("--require", action="append", required=True, help="exact unittest test.id(); repeat as needed")
    args = parser.parse_args(argv)
    if len(args.require) != len(set(args.require)) or any(not x.strip() for x in args.require):
        parser.error("required test IDs must be distinct and nonblank")
    try:
        suite = unittest.defaultTestLoader.discover(args.directory, pattern=args.pattern)
        result = unittest.TextTestRunner(stream=sys.stderr, resultclass=ReceiptResult, verbosity=2).run(suite)
        report = receipt(result, args.require)
    except (ImportError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0 if report["matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
