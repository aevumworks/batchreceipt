# Keep the acceptance status when collecting a JSON receipt

A batch tool's exit code is only one part of acceptance, and a shell
pipeline can lose the acceptance status a second time.

On Bash, the seemingly useful `batchreceipt ... | tee receipt.json`
can report exit zero even when BatchReceipt exits 1. The last pipeline
producer's status is not automatically the whole pipeline's status.
`set -o pipefail` is an alternative when using Bash pipelines.

For a trusted local producer with a dedicated new report directory,
this [example wrapper](save_receipt.sh) uses no pipeline:

```sh
bash examples/save_receipt.sh receipt-run-1 python batchreceipt.py --contract example.json --stage output-run-1 -- python fixture.py "{out}" partial
```

It creates a new report directory before dispatch, saves the native
stdout to `receipt.json`, displays the saved report, and returns the
native command's exit code. The original producer's stderr is still
visible. If saving or displaying the receipt fails, the wrapper does
not return success. An invocation error may produce no valid JSON;
inspect the distinct exit status and stderr. It refuses an existing
report directory before launching the producer and never deletes it.
Use fresh directories dedicated to the invocation, not shared
locations or untrusted shell arguments.

An actual portable-app replay on Linux used Bash and Python. A
naive `tee` pipeline returned 0 on the real partial fixture although
the saved receipt said `ok: false`. The wrapper produced:

| Fixture | Producer exit | Wrapper exit | Retry candidates |
| --- | ---: | ---: | --- |
| Complete | 0 | 0 | none |
| Partial | 0 | 1 | b |
| All artifacts present, producer failure | 7 | 1 | none |

The replay also proves that attempting to reuse the report directory
leaves the existing JSON unchanged and never creates the new stage.
In CI, collect the receipt as a diagnostic artifact even for a failed
acceptance step, not as evidence that the job succeeded. Keep private
receipt names and contents within authorized access; the wrapper does
not upload anything.

```sh
python -m unittest -v examples.test_save_receipt_shell
```

The optional regression uses actual Bash and a newly built zipapp.
It does not run a hosted CI workflow, contact a service, or automate
retries. For Windows PowerShell, use the separately tested
`examples/save_receipt.ps1` pattern.
