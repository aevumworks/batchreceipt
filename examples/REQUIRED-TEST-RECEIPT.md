# Require named Python unittest cases to actually pass

A green test suite can contain skipped tests, expected failures, or no
discovered tests. If one integration case is essential to a delivery,
the suite's exit code alone is insufficient evidence.

The optional example runs an explicitly selected **trusted** local
unittest discovery directory and pattern, requires one or more exact
test IDs, and writes a JSON receipt on stdout (test diagnostics on stderr):

```sh
python examples/required_test_receipt.py --directory examples \
  --pattern test_pdf_merge_receipt.py \
  --require test_pdf_merge_receipt.ActualMergeTests.test_pdfunite_outputs_with_equal_count_but_wrong_order_or_duplicate
```

Each required ID must start exactly once and produce an actual success
callback. A skipped case, expected failure, failed test, missing case,
or repeated ID cannot satisfy that requirement. A skipped suite or
class setup may result in a missing method ID rather than a method skip.
Any unrelated ordinary suite failure also causes rejection. Exit 0
requires both the ordinary suite to succeed and every declared test
to pass; exit 1 indicates that the delivery requirement was not met;
exit 2 indicates invalid invocation/discovery. This is for Python
unittest, not pytest or arbitrary CI logs. It does not assess whether
a passing test makes meaningful assertions, prove test coverage, or
sandbox test code. Only run tests you trust.

## Reproduction using BatchReceipt's own PDF integration

At BatchReceipt commit `cca905c1a32b658ce4d9c20207ce27b7321c7091`,
the [workflow logs](https://github.com/aevumworks/batchreceipt/actions/runs/51621448515)
showed 5 successful jobs and one cancelled job. The actual pdfunite
integration was skipped in all five successful jobs due to unavailable
optional tools. The pure sequence test passed.

A fresh clone was run in CPython 3.12.16 with pdfunite 25.03.0,
pypdfium2 5.13.0, Pillow 13.0.0 and ReportLab 4.4.10 already installed.
Running with Python's `-S` flag withheld the site packages as a
deliberate negative control; it did not emulate any specific CI runner.

| Run | Ordinary suite status | Required integration | Receipt exit |
| --- | --- | --- | ---: |
| Site packages withheld with `-S` | success, 1 skipped | skipped | 1 |
| All optional dependencies available | success, 2 passed | passed | 0 |
| Pattern with no discovered tests | success, 0 tests | missing | 1 |

The CI workflow is unchanged by this example. To reproduce the real
merge test itself, see [PDF merge receipt](PDF-MERGE-RECEIPT.md).

```sh
python -m unittest discover -s examples -p test_required_test_receipt.py -v
```


## pytest native outcome receipt

For trusted pytest suites, the optional [pytest companion](required_pytest_receipt.py)
records the native setup, call and teardown events for each required node
ID. From your test repository root (pytest already installed), use the
absolute path to the example script:

```sh
python /path/to/batchreceipt/examples/required_pytest_receipt.py --require tests/test_api.py::test_delivery --out receipt.json tests
```

The report is a new JSON file, independent of test stdout. Exit 0 requires
the native suite to exit 0 and each distinct declared node ID to start
exactly once, with an ordinary pass in all three phases and no xfail/xpass
marker. A non-strict XPASS may be useful test progress, but it does not
satisfy this intentionally stricter acceptance policy. If the pytest
configuration enables `--runxfail`, the receipt rejects the run
because the markers are disabled. Exit 1 means acceptance not met; exit
2 covers invalid invocation or unavailable receipt writing.

Measured in isolated processes with pytest 8.4.2 and 9.0.2 (Python 3.12),
with optional plugin autoload disabled, using invented tests:

| Fixture | Native pytest exit | Ordinary-pass receipt |
| --- | ---: | ---: |
| All phases pass | 0 | 0 |
| Skip / expected failure | 0 | 1 |
| Non-strict XPASS | 0 | 1 |
| Strict XPASS / setup error / teardown error | 1 | 1 |
| Required ID absent despite unrelated pass | 0 | 1 |
| Collect-only | 0 | 1 |
| Run with xfail markers disabled | 0 | 1 |

In both versions, actual JUnit XML from a normal pass and non-strict
XPASS had tests=1, failures=0, errors=0, skipped=0 and no result child
element on the testcase. Their native events differ: XPASS has an
xfail marker on the passing call. This is a policy distinction, not
a pytest bug. Two identical explicit selectors were deduplicated to
one observed run, which satisfies the declared exactly-once execution
policy; multiple actual start events do not.

The command takes test paths or node selectors, not arbitrary CLI
options. It is an in-process observer of trusted pytest execution,
not a sandbox or attestation against hostile tests/plugins. It does
not prove test quality, assertion coverage, or environment isolation.
Use the node IDs reported by your actual test configuration, and
do not publish private test identifiers without reviewing them.

```sh
python -m unittest discover -s examples -p test_required_pytest_receipt.py -v
```

The native integration is optional locally; the Linux Python 3.12
CI job installs pinned pytest and requires the named integration
test to actually execute.

### A green required pytest node can still have an erased assertion

Native pytest 8.4.2 / Python 3.12.16 fixture: the same two false
assertions, one directly inside the test and one in an ordinary imported
helper (not registered for assertion rewriting), produce:

| Runtime | Pytest assertion mode | Direct false assertion | Helper false assertion |
| --- | --- | --- | --- |
| Normal Python | rewrite | fail | fail |
| Python `-O` | rewrite | fail | pass |
| Python `-O` | plain | pass | pass (helper) |

The previous receipt accepted the false-green ordinary phase sequence in
the optimized cases. Rewriting only a test module does not establish
that assertions in its imported helpers ran. The companion now checks
`sys.flags.optimize` before importing pytest or collecting any tests;
optimized runtimes create an unavailable report (exit 2, no test starts).
It records the runtime flag and the actual configured assertion mode on
normal runs. The guard itself is not an assert and also detects
`PYTHONOPTIMIZE=1`. This policy intentionally refuses all optimized
runs, even when a directly rewritten assertion would still fail. It is
a scoped safeguard for trusted suites, not a proof that assertions,
imports, plugins, or malicious test code cannot be altered.

### A stable pytest node ID does not prove the test case stayed the same

A native pytest 8.4.2 fixture has identical source bytes and literal node
ID `test_fixture.py::test_contract[boundary]`. The intentionally defective
function accepts every value. With the declared negative case (payload
`-1`, expected false), the test fails. A configuration change selects a
positive case (payload `17`, expected true) under exactly the same ID;
pytest and the previous identity/phase-only receipt both pass.

The optional parameter-contract receipt requires the exact declared
`callspec.params` digest at collection, setup and call observation.
Create an independently authored, human-reviewable JSON test matrix
(for instance `intended-params.json`):

```json
{
  "test_fixture.py::test_contract[boundary]": {
    "payload": "-1",
    "expected": false
  }
}
```

Compile it without importing pytest or running candidate tests:

```sh
python -S -B examples/compile_pytest_params.py intended-params.json --out approved-params.json
```

The compiler prints only the node count and exact SHA-256 of the new
digest contract. Retain that digest independently from the test job.
It refuses duplicate JSON keys (including nested keys), unsupported
values, empty or oversized matrices and existing output paths. The JSON
route supports literal null, boolean, safe integer, string and list
parameters; tuple-valued declarations must use the Python
`parameter_digest` helper (JSON arrays are lists). Do not compile a
contract from the candidate run or treat digest-only output as encryption
of the inputs.

```sh
python /path/to/batchreceipt/examples/required_pytest_receipt.py --require "test_fixture.py::test_contract[boundary]" --param-contract approved-params.json --require-param-contract-sha256 "$APPROVED_SHA256" --out receipt.json test_fixture.py
```

The optional pin is the independently retained SHA-256 of the complete
contract bytes. The ordinary test result and parameter status are separate;
an otherwise-green substituted positive case is rejected under the
negative contract, while a separately approved positive control matches.
Only bounded literal null, boolean, safe integer, string, list and tuple
declarations are admitted. Type tags distinguish true from 1 and list
from tuple; parameter name order is canonicalized. A missing, repeated,
unsupported or changed observation cannot match. No raw parameter values
are output or object repr called. All required IDs must appear in the
contract exactly once; no extra IDs are admitted.

This is a declaration receipt for trusted pytest configurations, not
resolved indirect fixture values, complete runtime input provenance,
an anti-tampering sandbox or a guarantee that a plugin cannot mutate a
parameter between observer hooks. The suite is still run normally; a
parameter mismatch is a gate verdict, not an execution sandbox.

### Selected resolved literal arguments at ordinary Python dispatch

A trusted plugin can change materialized function arguments without
changing the literal `callspec.params` declaration at any phase.
The optional `--check-resolved-params` requires the same independently
approved parameter digest at the ordinary `pytest_pyfunc_call` observation
as well. It is designed for selected direct literal arguments, not for
indirect fixtures that intentionally materialize a different value.

In six actual pytest cases, a plugin substituted the positive case for
the approved negative case while preserving every declaration digest.
Legacy receipt passed because the test passed; the opt-in check rejected
the identical observed declaration and green test. The correct negative
case passed; a defective implementation failed. An uppercase-transforming
indirect fixture passes the declaration-only mode and fails exact
resolved-value equality by design.

The additional observation is separate from declarations and test phases.
Missing, repeated or unsupported observations cannot pass. This is a
hook-boundary check for trusted ordinary Python tests, not proof of
internal function execution, arbitrary fixture identity, plugin ordering,
or tamper resistance; a later hook could still change an argument.

## Receiving an existing JUnit XML report

A JUnit XML report is useful for delivery inventory, but it cannot always
establish that an ordinary required test passed. Actual pytest 8.4.2 on
two invented tests (ordinary pass and non-strict unexpected pass) exited
zero and serialized both cases without failure/error/skip elements. The
existing native phase observer classified the second as
`expected_failure_or_xpass`, and refused to certify the full two-case
roster. A second native run produced seven XML testcase records for six logical test IDs: a combined call failure and teardown error appeared twice. The receiver reports that selected identity as repeated, not two separate tests or a pass. Actual skipped, XFAIL, strict XPASS and setup-error controls were non-passing declarations. No change to pytest's reporting semantics is proposed.

For a received local trusted UTF-8 JUnit report, independently choose
literal XML classname/name pairs (not assumed pytest node-ID mappings):

```json
[
  {"classname":"test_fixture","name":"test_pass"},
  {"classname":"test_fixture","name":"test_xpass"}
]
```

```sh
python -S -B -m examples.junit_roster_receipt approved.json report.xml --require-contract-sha256 APPROVED_DIGEST
```

The new dependency-free receiver distinguishes a single XML-declared
pass, missing identity, repeated occurrence, and reported non-pass.
It checks selected testcase declarations rather than the summary counters.
Exit 0 means every required entry was reported passed in the XML, not
that its exact test phases ran correctly. Exit 1 means incomplete or
non-passing selected declarations; 2 means unsupported/malformed input
or wrong approved digest. The report explicitly records
`ordinary_execution_proven: false`. It does not run tests, modify
inputs, authenticate XML, or certify the whole suite. Flat
testsuite/testsuites XML only, at most 8 MiB, no DTD or nested suites.
Use the native phase receipt above, from a trusted ordinary Python
runtime, when an actual non-XFAIL pass is required.

```sh
python -B -m unittest discover -s examples -p test_junit_roster_receipt.py -v
```
