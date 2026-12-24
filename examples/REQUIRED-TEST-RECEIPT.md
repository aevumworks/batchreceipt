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
