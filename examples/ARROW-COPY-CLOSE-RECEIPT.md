# File-copy return status versus committed bytes

A data pipeline that copies a dataset must prove the required files arrived
with the original bytes, not merely that the copy call returned normally.
This is relevant to writers that finalize buffered output when closed.

## Reproduce locally

From a development-source checkout, using Python 3.10+ and a trusted Python
environment with PyArrow installed:

```sh
python -m pip install pyarrow==25.0.1
python -B -m examples.arrow_copy_close_receipt
python -B -m unittest examples.test_arrow_copy_close_receipt
```

The replay runs real PyArrow `fs.copy_files` calls between a local filesystem
and a local `PyFileSystem` handler. It only creates temporary fictional
files. The handler buffers each destination and either commits on close
or raises an injected `OSError` before writing any new bytes. There are
no remote endpoints, accounts, cloud services or real data. The
[upstream report #56524](https://github.com/apache/arrow/issues/56524)
motivated the experiment; the fixture independently isolates the close
boundary rather than testing any particular cloud provider.

## Observed on PyArrow 25.0.1

| Dimension | Cases | Copy returned normally | Exact delivery |
| --- | ---: | ---: | ---: |
| Single-file transfer | 8 | 8 | 4 |
| Directory transfer | 12 | 12 | 4 |
| Total | 20 | 20 | 8 |

Each condition includes threaded/unthreaded execution and either an empty
destination or same-length stale files. Directory cases also inject a
failure for just the middle file. The four mixed cases deliver the other
two files exactly and retain or omit only the failed file. Existing
BatchReceipt identified all 12 unsuccessful deliveries and the correct
input IDs in every case, including only `1.txt` in all four mixed cases.
No new receipt algorithm is needed.

[Archived observations](arrow-copy-close/capture-25.0.1.json) include
the source and destination bytes, close events, producer outcome, receipt
exit status, and selected input IDs. SHA-256:
`485011d2c7f4e607c853c1b2f90a319b57d76af2992402cf5c48972577f0cd39`.

## Apply to an existing copy job

Before copying, create a contract containing independently approved
relative destination file names and the expected SHA-256 of each file.
One declaration per input ID allows a failed file to be identified without
marking successful files as missing. See the
[existing known-byte identity contract](../REFERENCE.md#optional-known-byte-identity-development-source).
Pin the contract's own digest before the copy runs.

After the copy, separately inspect the received files using the existing
read-only verifier (replace the digest placeholder with the approved
contract's exact SHA-256):

```sh
python -I -S batchreceipt.py --verify-stage --contract approved.json --stage received --require-contract-sha256 APPROVED_SHA256
```

Return 0 means the declared contract passed; 1 means a delivery mismatch.
A missing file or stale file with the correct size can both fail the
contract. A receipt cannot prove persistence guarantees beyond the bytes
it reads, cannot authorize retries, and does not prove that all versions
or genuine cloud storage backends behave like this synthetic handler.
Newer Arrow versions may surface the close failure; the independent
delivery check remains useful. The archived experiment is for development
source, not a new release.
