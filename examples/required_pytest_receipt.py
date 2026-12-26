"""Record actual ordinary pytest passes for explicitly required node IDs.

Only use with trusted tests and configuration. Requires pytest.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys


PASS = (("setup", "passed", False), ("call", "passed", False),
        ("teardown", "passed", False))


class Observer:
    def __init__(self):
        self.starts = Counter()
        self.phases = defaultdict(list)
        self.runxfail = None

    def pytest_configure(self, config):
        self.runxfail = bool(config.getoption("runxfail"))

    def pytest_runtest_logstart(self, nodeid, location):
        self.starts[nodeid] += 1

    def pytest_runtest_logreport(self, report):
        self.phases[report.nodeid].append(
            (report.when, report.outcome, hasattr(report, "wasxfail")))

    def receipt(self, suite_exit, required):
        if not required or len(set(required)) != len(required) or any(not x.strip() for x in required):
            raise ValueError("require distinct nonblank node IDs")
        cases = {}
        for ident in required:
            starts = self.starts[ident]
            phases = self.phases[ident]
            if starts == 0 and not phases:
                state = "missing"
            elif starts > 1:
                state = "repeated"
            elif starts == 1 and tuple(phases) == PASS:
                state = "passed"
            elif any(x[2] for x in phases):
                state = "expected_failure_or_xpass"
            elif any(x[1] == "skipped" for x in phases):
                state = "skipped"
            else:
                state = "not_passed"
            cases[ident] = {"state": state, "starts": starts, "phases": phases}
        matched = (suite_exit == 0 and self.runxfail is False and
                   all(case["state"] == "passed" for case in cases.values()))
        return {"matched": matched, "pytest_exit": suite_exit,
                "runxfail": self.runxfail, "required": cases}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require", action="append", required=True,
                        help="exact pytest node ID; repeat for additional required tests")
    parser.add_argument("--out", type=Path, required=True, help="new JSON report file")
    parser.add_argument("selectors", nargs="+", help="trusted test paths or pytest node selectors")
    args = parser.parse_args(argv)
    if (len(set(args.require)) != len(args.require) or
            any(not ident.strip() for ident in args.require)):
        parser.error("required IDs must be distinct and nonblank")
    if any(not value or value.startswith("-") for value in args.selectors):
        parser.error("selectors must be paths or node IDs, not pytest options")
    if args.out.exists() or not args.out.parent.is_dir():
        parser.error("report must be a new file in an existing directory")
    try:
        import pytest
    except ImportError:
        parser.exit(2, "pytest is not installed\n")
    observer = Observer()
    code = int(pytest.main(args.selectors, plugins=[observer]))
    result = observer.receipt(code, args.require)
    # Write separately from test stdout. Refuse to overwrite any file.
    try:
        with args.out.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write("\n")
    except OSError as exc:
        print(f"Cannot write receipt: {exc}", file=sys.stderr)
        return 2
    return 0 if result["matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
