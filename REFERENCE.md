# BatchReceipt

[![Cross-platform tests](https://github.com/aevumworks/batchreceipt/actions/workflows/test.yml/badge.svg)](https://github.com/aevumworks/batchreceipt/actions/workflows/test.yml)

[Choose a use case and a working example](examples/README.md).

**Large TIFF delivery QA (development source):** run `python -S -B -m examples.try_tiff_container` to distinguish two real compressed writer outputs without optional dependencies. [Guide](examples/TIFF-CONTAINER-RECEIPT.md#try-captured-real-writer-outputs-without-installing-anything).

**Verified literal CSV-to-XLSX (development source):** [Row-major writer](examples/CSV-LITERAL-XLSX.md) writes and independently checks every exact literal field, avoiding silent omissions in the measured constant-memory export case.

**Word internal navigation QA (development source):** run `python -S -B -m examples.try_docx_bookmark_batch` from the extracted source ZIP. Verify intact, lost, relocated and missing document deliveries with no Office, writer or third-party packages. [Guide](examples/DOCX-BOOKMARK-RECEIPT.md#try-a-complete-batch-without-office-or-dependencies).

**Workbook batch QA (development source):** [download the source ZIP](https://github.com/aevumworks/batchreceipt/archive/refs/heads/main.zip), extract it, install only the workbook reader with `python -m pip install openpyxl==3.1.5`, and run `python -B -m examples.try_xlsx_batch`. Included fictional workbooks demonstrate correct, changed, and missing delivery; no Office, workbook writer, account, API, or producer execution. [Use your own independently approved CSV and template](examples/XLSX-BATCH-REVIEW.md). For a two-delivery QA trial, run `python -B -m examples.try_xlsx_resubmission` ([details](examples/XLSX-RESUBMISSION-RECEIPT.md)).


**Batch API result recovery (development source):** [download the source ZIP](https://github.com/aevumworks/batchreceipt/archive/refs/heads/main.zip), extract it, and run `python -S -B -m examples.try_batch_recovery` from the extracted directory. One local, fictional trial checks incomplete downloads, exact request-row candidates, and independently verified recovery without making any model/API calls. [Guide](examples/BATCH-ID-RECEIPT.md).

**Exit zero is not a delivery receipt.** BatchReceipt checks which outputs one existing batch command actually delivered for each input, without making you move jobs into another workflow engine.

If two recordings would write to the same destination, it rejects the contract before running the producer. When a batch writes only two out of three reports, it emits the failed input ID and the exact missing path, not just "job failed".

## Try the beta.2 preview (no installation)

**Python 3.10+**, no runtime packages, account, model API, or repository
checkout. Download [the 16.6 KiB standalone application](https://github.com/aevumworks/batchreceipt/releases/download/v0.1.0-beta.2/batchreceipt-0.1.0-beta.2.pyz)
into a new folder and run:

```sh
python batchreceipt-0.1.0-beta.2.pyz --demo
```

Use `python3` if that is your Python command, or `py -3` on Windows.
Current source builds identify themselves as development version
`0.1.0b3.dev0` (use `python batchreceipt.py --version`,
`batchreceipt --version`, or `python batchreceipt-source.pyz --version` for
a newly built zipapp). The published beta.2 wheel remains version
`0.1.0b2`; its files and checksums are unchanged. A dev build is not
a new release or a PyPI publication. Record the source commit or built
artifact SHA-256 as well if exact reproducibility matters.

The [beta.2 release page](https://github.com/aevumworks/batchreceipt/releases/tag/v0.1.0-beta.2)
also provides an installable wheel, SHA-256 checksums and the
[verified release CI run](https://github.com/aevumworks/batchreceipt/actions/runs/51785071456).
This is a pre-release on GitHub, not a PyPI publication.

[Which commands are in beta.2 versus development?](examples/PREVIEW-CAPABILITIES.md)
The fixed beta.2 zipapp does not support `--version`; use its published
SHA-256. Newer acceptance flags and digest contracts require the source
build. The linked compatibility table was tested on both real zipapps.

The demo runs three local synthetic producers, all exiting zero.
Look for `demo_ok: true`: a complete delivery passes, a missing file
and a present JSON file with the wrong identity both identify input
`b` for retry. The demo cleans up only its own temporary files. Use a clean new folder and
a trusted Python environment; the published beta.2 does not include the
source demo child-process import-path isolation described below.

中文版：下载上面的便携版，直接运行 `--demo`。三个模拟任务都返回
退出码 0，但回执能区分完整交付、漏文件和错误身份，后两种都指出
需要重跑的输入 `b`。不用安装依赖，也不读取你的资料。

### Run the original example from a source checkout

```sh
python3 batchreceipt.py --contract example.json --stage demo-out -- python3 fixture.py "{out}" partial
```

This reports `a` delivered, `b.json` missing, and
`retry_candidates: ["b"]`. BatchReceipt exits 1 even though the producer
exits 0. The successful artifact remains in `demo-out`. Use a **new**
directory name for every run.

### Install the command from a source checkout (optional)

```sh
python -m pip install .
batchreceipt --help
```

The package installs one core module and two console commands;
there are no runtime dependencies. Examples and fixtures remain in the
repository. The script-based invocation above still works without installing
anything. A build from a checkout reflects that checkout; the fixed beta.2 wheel
is available from the release linked above. CI exercises the installed console command
from an unrelated temporary directory.

### Portable, dependency-free zip application

From the source checkout, build a standalone file using Python only:

```sh
python scripts/build_zipapp.py --out batchreceipt.pyz
python batchreceipt.pyz --demo
```

You can move the built file to a different directory and run it with
Python 3.10+, without reinstalling the package or copying fixtures.
Use `python batchreceipt.pyz --compile-contract plan.csv --out contract.json`
for the CSV compiler, and the same normal acceptance arguments.
The builder includes the MIT license, selects only the two code files,
uses fixed ZIP member metadata and does not overwrite existing output.
Two source copies with identical bytes and different mtimes build an
identical application on the tested runtime. A locally built file reflects the source checkout; the fixed beta.2
zipapp is available above.

### Try whole-input recovery without your files (development source)

Build the source zipapp above, then run:

```sh
python batchreceipt.pyz --demo-recovery
```

Three fixed fictional producers all exit 0. The first omits one of
input `b`'s two artifacts. Selection keeps both paths but does not run
or authorize a rerun. A separate partial fictional rerun delivers only
the other artifact: logical recovery still fails because it cannot
borrow the old JSON. A complete fictional rerun passes without mixing
stages. Look for `demo_ok: true`, verification exits 1 and 0, and
`original_unchanged: true`. Only private temporary demo files are
created and cleaned up; no real input, network request, automatic
retry, merge, or existing directory change. The fixed beta.2 binary
does not have this development command.
For the development zipapp, `python -I -S batchreceipt.pyz --demo-recovery`
also isolates the top-level Python interpreter from local import paths
and site initialization. Both source demo commands now start their fixed
synthetic child processes with `-I -S` as well. This avoids incidental
imports from the current directory or PYTHONPATH in the tested Python
runtime; it is not an execution sandbox. Normal caller-supplied producer
commands are unchanged. For the unchanged beta.2 demo, use a clean new
folder and trusted Python environment.


### Try the installed command without a repository checkout

After installing the release wheel or building from a source checkout, run:

```sh
batchreceipt --demo
```

This runs three tiny synthetic producer processes, all exiting 0.
The complete delivery matches, a missing file requires retrying input
`b`, and a present JSON file with the wrong identity also requires
retrying `b`. Look for `demo_ok: true`, the per-case `ok` fields and
`retry_candidates`. The demo exits 0 when all three expected observations
are reproduced. It creates and cleans up only temporary fictional files,
does not need any of your files, and uses no network or model API.
A normal acceptance run still exits 1 on incomplete delivery.

### Start with a spreadsheet instead of hand-written JSON

The installed companion command and the portable beta.2 zipapp can
compile an explicit UTF-8 CSV (an optional BOM is accepted).
Create a table with exactly these three columns:

```csv
input_id,path,kind
001,reports/001.json,json
002,reports/002.json,json
001,reports/001.txt,nonempty
```

```sh
batchreceipt-contract plan.csv --out contract.json
# Or, without installing the wheel:
python batchreceipt-0.1.0-beta.2.pyz --compile-contract plan.csv --out contract.json
```

This preserves textual IDs such as `001` and groups repeated IDs into one
input with several declared artifacts. All existing preflight validation
runs before the new JSON is created, including portable relative path and
output collisions. Add `--strict-directory-names` for the optional
directory policy. Existing contract files are never overwritten. Choose
the actual intended output paths yourself; this command does not inspect
your producer, rename files, or infer identity from output names. Export
IDs as literal text in the spreadsheet: the compiler cannot recover
leading zeros already lost by another application. This simple table does not specify optional JSON identity keys or CSV/JSONL
row counts. Use the development compiler columns below or add those
constraints to the generated JSON. Then run the regular command with
the new contract as described below.

## Point it at your CLI

Supply explicit output paths (relative to the new stage) and replace your tool's output directory with `{out}`. Commands run as explicit argument vectors, not through an implicit shell. For example, an existing Whisper batch may be run using its ordinary `--output_dir "{out}"` argument. The contract must name the actual paths the tool would use: BatchReceipt does not guess the tool's naming scheme. This is especially useful for batches assembled dynamically by a script.

```json
{
  "version": 1,
  "inputs": [
    {"id": "recording-A", "artifacts": [
      {"path": "recording-A.srt", "kind": "nonempty"}
    ]},
    {"id": "recording-B", "artifacts": [
      {"path": "recording-B.srt", "kind": "file"}
    ]}
  ]
}
```

- `file` (default) requires a regular file and permits empty content. Use it if silence can legitimately produce an empty transcript.
- `nonempty` requires at least one byte. It does not validate an SRT or PDF.
- `json` requires parseable UTF-8 JSON. Add `"identity_key": "input_id"` to require a top-level JSON value equal to the declared input ID. Use this only when the producer (or an independent metadata check in your own workflow) provides that identifier.
- `jsonl` requires one strict UTF-8 JSON value per LF-delimited record (CRLF allowed, final LF optional), with no blank records, BOM, duplicate keys or non-JSON numbers. Optionally declare `"expected_rows": 3` for an exact value count. Use explicit `expected_rows: 0` for an intentionally empty output; otherwise an empty file fails. Without additional declarations this checks structure/count only. Development source optionally checks an exact unordered string-ID roster. [JSONL replay](#check-json-lines-delivery).
- `csv` requires a nonempty, distinct-header UTF-8 CSV (optional BOM) with equal column counts on all parsed records. Optionally declare `"columns": ["id", "note"]` for an exact ordered header and `"expected_rows": 2` for an exact number of data records (not physical lines, excludes the header). Use `expected_rows: 0` for an intentionally header-only export. These are structural checks, not content or identity checks. The development build distinguishes the native Python CSV field-length limit (`csv_field_limit` on CPython) from malformed input. The library respects the caller's `csv.field_size_limit()`; the ordinary CLI uses Python's default limit. To accept a separately approved larger field in trusted data, add `--csv-field-limit 200000` before the producer separator or to `--verify-stage`. The explicit bounded limit (1–4,194,304 Unicode characters, not bytes) is recorded in the receipt; absent the flag no parser setting changes. Rechecking an existing quiet stage needs no producer rerun. This is a larger per-field parser budget, not a total memory bound or a change to CSV semantics. In a native CPython 3.12.16 replay, fields of 131,072 Unicode characters passed, while 131,073 failed, both for ASCII and four-byte UTF-8 characters and with or without a pinned digest. Raising the parser limit in an isolated Python process allowed the exact same files to pass. This is a parser resource boundary, not evidence that the CSV is corrupt or that its producer should be rerun. The released beta.2 instead reports `invalid_csv` for this boundary.
- Portable paths are slash-separated Unicode strings. The current source (not the released beta.2) rejects escaped unpaired surrogates before the producer starts; valid supplementary characters are preserved. A fresh Linux replay confirmed that beta.2 could accept a filename represented by non-UTF-8 bytes through surrogate escape, while the corrected local build refuses the contract before creating a stage. Use valid Unicode filenames with beta.2. The current development source also rejects Windows device-name stems with ASCII spaces immediately before the extension (for example, `nul .txt` or a nested `COM¹ .log`); this matches the conservative [CPython Windows-path rule](https://github.com/python/cpython/blob/3.13/Lib/ntpath.py). A Linux producer could create these names successfully, so a passing preflight was not a portability guarantee. Ordinary internal spaces and non-device stems remain valid. This is a naming check, not an actual Windows filesystem or device-opening test, and the released beta.2 is unchanged. Collision checks are intentionally conservative: they compare names using [Unicode canonical caseless matching](https://unicode.org/versions/Unicode16.0.0/core-spec/chapter-3/) (case folding and canonical normalization), including on Linux. This avoids accepting canonically equivalent output names, but does not emulate every filesystem or rewrite the original names. The listed files are required; extras are left alone by default. The development-only exact inventory option below can reject undeclared files.

For contracts that must preserve directory topology when handed off
between filesystems, optionally add `--strict-directory-names` before
the command separator. Unlike the default full-path collision policy,
this also rejects differently spelled parent directories that are
canonically caseless equivalents, such as `Art/cover.txt` and
`art/logo.txt`. An actual Linux run with those two declared artifacts
succeeded under the default policy and produced two distinct directories.
The optional check now rejects that contract before creating the stage
or starting the producer; two files under the exact same `Art` spelling
still pass. This is a conservative naming policy, not a Windows/macOS
filesystem emulator, and does not check extra undeclared files.
For existing delivery manifests, [PackReceipt's portability review](https://github.com/aevumworks/packreceipt#optional-review-cross-platform-name-aliases-before-delivery)
can check the actual file and directory prefixes after production.

The JSON receipt is on stdout and producer output goes to stderr. Exit **0** requires both a zero producer exit and all declared checks passing; **1** means the producer or a declared check failed; **2** means invocation or preflight failed. Retry candidates identify inadequate declared artifacts, not a guarantee that rerunning those IDs is sufficient (for example, the producer may fail after writing all files). BatchReceipt does not automatically retry or publish anything.

### Select a candidate-input contract without rerunning the producer (development source)

For a completed producer that exited zero but left insufficient artifacts,
preserve the independently approved original contract and its SHA-256.
Save the original receipt from an exact-stage run using that pin. The
selector checks the receipt against the pinned input/artifact roster,
row statuses and complete exact inventory, then writes a **new** JSON
contract containing whole candidate inputs, including already-present
artifacts for those inputs.

```sh
python batchreceipt-source.pyz --select-retry-contract --contract contract.json --receipt receipt.json --require-contract-sha256 <original-approved-sha256> --out selected.json
```

This is selection, **not execution or retry authorization**. The receipt
must have the original contract pin, producer exit 0, no launch error,
no timeout, and a complete exact inventory without unexpected or
unsupported entries. The input and artifact roster and candidate IDs
must reconcile exactly; receipt size is bounded to 8 MiB. Ambiguous
stage identity, unavailable evidence, parser field-budget failures,
nonzero producers, distinct-file-identity receipts, empty selections and
incorrect pins are refused. A supplied receipt is trusted local evidence;
the output records its SHA-256 but does not authenticate its claims.
The selector reads no stage, launches nothing and never overwrites the
original contract, receipt, stage or an existing output file.

The summary includes selected IDs, original and new contract digests,
`producer_executed: false` and `retry_authorized: false`. Review whether
the real producer is safe to rerun and how to supply exactly those input
IDs. A different input list can still have side effects; the compiler
cannot infer producer arguments, idempotence or external delivery. If
you separately choose to run again, use a **new** stage, retain the
relevant original invocation policies and verify the selected contract
digest. The selector and CLI never merge outputs or replace old files.

A native standalone regression produced three input groups with exit 0:
input 001 complete, 002 partly delivered, 003 wrong digest. The selector
preserved both artifacts for 002 and the pinned artifact for 003,
leaving 001 out. A separately invoked, synthetic second producer
delivered the two selected inputs in a new stage; the original stage
and receipt remained unchanged. Seventeen inconsistent receipts and
ambiguous cases were rejected. This source-only command is not in
the fixed beta.2 release.

### Verify a recovered delivery without merging stages (development source)

After a separately approved recovery run, recheck the original and new
quiet output folders against the independent original contract and its
pinned candidate-selection receipt:

```sh
python batchreceipt-source.pyz --verify-recovery --contract contract.json --receipt receipt.json --require-contract-sha256 <original-approved-sha256> --original-stage original-out --recovered-stage second-out
```

The command derives the exact selected whole inputs from the same
receipt rules as `--select-retry-contract`. It verifies unselected inputs
from the original stage and **all** selected input artifacts from the
recovered stage. It never mixes a passing old artifact with an incomplete
new group. Both roots must be separate ordinary directories, neither
inside the other. The original inventory cannot contain unknown or
unsupported entries, and the recovered inventory must match the full
selected contract. A recorded explicit CSV field limit is reapplied;
its absence uses the current native default.

Output contains `artifacts_match`, `source_stage` for each input,
`unmatched_inputs`, both inventory checks and the original contract/receipt
hashes. It never asserts a producer exit or authorization, never writes
a file, and does not merge, transfer or publish outputs. Exit 0 is a
logical artifact match, 1 a mismatch, 2 an unavailable preflight. It
requires the same trusted, complete original receipt as the selector,
not a fabricated or independently authenticated receipt. Stop all
writers: the directory identity recheck is not an atomic multi-stage
snapshot or a sandbox. The command does not prove exactly-once effects,
idempotence, or safe overwrite; it assumes the independently approved
contract describes sufficient output evidence.

In a real local synthetic recovery, one original unaffected input plus
two recovered groups pass. Changing the formerly accepted original
input is detected; removing a selected artifact fails even though that
artifact exists in the old stage; an extra recovery file separately
fails. Neither stage or receipt is modified by the check. These are
source-only capabilities, not the fixed beta.2 release.


For a trusted, single-process producer, optionally set `--timeout-seconds`
before `--` (positive, at most 86400). On expiration the direct child is
terminated and waited for by Python subprocess; BatchReceipt checks what
is present, returns 1 with `producer_timed_out: true`, a null producer exit,
and the usual retry candidates. This is not a process-tree deadline:
detached workers or grandchildren may continue writing, and process creation
can take additional time. Use it only where direct-child termination stops
all writes; otherwise stop the producer's workers and revalidate independently.
No deadline is imposed by default, and timeout never means a successful job
even if every declared artifact is present.


#### Retain the independently selected source bytes before assembly

Append `--include-byte-roster` to the recovery verification command above.
The optional `selected_byte_roster` in a successful receipt records every
accepted artifact's relative path, input ID, chosen source stage, size and
SHA-256 of the bytes read during semantic verification. It includes
unselected input groups only from the original stage and selected input
groups only from recovery, including artifacts that individually passed
in the original run. Hashing consumes the same byte stream as the JSON,
CSV and JSONL parsers, not a later read of a possibly wrong assembled
folder. An artifact-recovery failure (exit 1) emits a null roster, not a partial approval.
The default output is unchanged.

For a trusted quiet delivery, preserve this roster independently before
assembling. Compare the proposed assembly and eventual recipient to
that retained roster, rather than creating expectations from their
current contents. The read-only command neither assembles nor transfers
files. It is not an atomic multi-file snapshot, receipt signature,
automatic retry authorization, or proof of external effects.

### Optional known-byte identity (development source)

If an artifact must equal independently approved, fixed bytes (for
example a copied binary asset), add an `expected_sha256` field to its
JSON artifact declaration. It requires exactly 64 lowercase hex digits.

```json
{"path":"empty.bin","kind":"file","expected_sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}
```

The example explicitly approves an empty file. Kind failures still take
precedence over digest mismatches; SHA-256 updates use bounded blocks.
A digest mismatch reports `wrong_digest`, `sha256_matches: false` and
the corresponding retry candidate. A match reports true; if a preceding
check or file read fails, the digest result is null. Artifacts without
this field retain their prior behavior and output shape. Use
independently approved digests, not values harvested from the delivery
under test.

For digest-pinned CSV, JSON, and JSONL artifacts, development source now
hashes the raw bytes **as they are supplied to the format parser**, from
one open file. Earlier source parsed the file and then opened it again
to measure SHA-256. In a deterministic local regression, an equal-length
JSON file changed from valid `{}` to invalid `xx` after parsing; the old
implementation could report success when given the digest of `xx`.
The new implementation refuses a detectable change and cannot combine a
successful parse of one stream with a matching digest of a separately
opened stream. Native file identity/size/time observations around the read
also reject a changed ordinary file. This does not make a mutable directory
an atomic snapshot; stop writers before verification. The pinned format
checks preserve raw BOM, CRLF and byte identity; unpinned checks keep their
original behavior. No new release is implied.

Development source also accepts an explicit fourth CSV column
named `expected_sha256` after `input_id,path,kind`:

```csv
input_id,path,kind,expected_sha256
001,empty.bin,file,e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
002,report.json,json,
```

An exactly empty cell intentionally omits the digest pin for that
artifact; preserve the full four-column row including the final comma.
Nonempty cells require the same exact lowercase hexadecimal format as JSON.
The compiler never calculates a digest from delivery files. The released
beta.2's compiler accepts only the original three-column header; use the
development source for this fourth-column form.

Native regression swapped two different five-byte binary payloads while
preserving filenames, byte counts and exact stage inventory. The ordinary
receipt passed, the digest contract rejected both artifacts, and the
same contract passed correct payloads. This is an opt-in byte identity
check, not a guarantee about dynamically produced content, provenance
or an atomic scan of concurrently changing files. Keep the stage quiet;
use PackReceipt separately to freeze an accepted package for transfer.
This feature is not in the released beta.2.

### Declare artifact structure in the spreadsheet (development source)

The required first three columns stay `input_id,path,kind`. Add any
unique optional columns in any order after them: `identity_key`,
`expected_rows`, `columns_json`, `expected_sha256`, `expected_null_counts_json`, `csv_record_ending`. This compiles the
same existing JSON contract fields, without hand-editing JSON.

```csv
input_id,path,kind,identity_key,expected_rows,columns_json,expected_sha256
001,a.json,json,id,,,
002,b.csv,csv,,2,"[""id"",""note,说明""]",
003,c.jsonl,jsonl,,0,,
004,d.bin,file,,,,565339bc4d33d72817b583024112eb7f5cdf3e5eef0252d6ec1b9c9a94e12bb3
```

Empty optional cells omit checks; literal zero requires zero records.
`expected_rows` accepts 1–19 ASCII digits (leading zeros are numeric
only here), not whitespace, sign, decimal or exponent notation.
`columns_json` is a JSON array of distinct nonblank exact column names
inside a CSV field, with normal CSV quoting for embedded quotes.
`identity_key` is valid only for JSON artifacts, `expected_rows`
for CSV/JSONL, and `columns_json` for CSV. JSONL roster checks use
`jsonl_identity_key` and `expected_jsonl_ids_json` (a JSON string array).
For an ordered CSV identity roster, use `csv_identity_column` and
`expected_csv_ids_json` (a JSON string array). The nullable dialect option below
uses `expected_null_counts_json`, a JSON object of column names and counts, and optionally
`csv_record_ending` (`crlf` or `lf`). The exact digest option is
unchanged. Invalid rows or duplicate/unknown column names are refused
before writing a contract. An existing output remains untouched.

For a **machine-generated** CSV with an explicitly approved large JSON
array in a field, the development compiler accepts an optional
`--csv-field-limit` (1–4,194,304 decoded Unicode characters per field).
The default remains the native Python parser's current limit. This
does not expand artifact verification's separate parser budget or
change application-specific spreadsheet cell limits. Use direct JSON
contracts if that is easier, never infer the approved roster from the
candidate delivery.

```sh
python batchreceipt-source.pyz --compile-contract roster.csv --out contract.json --csv-field-limit 600001
```

A native 50,000-ID synthetic contract has a 600,001-character
`expected_jsonl_ids_json` field. The default CPython limit refuses it;
the explicit limit compiles the exact approved list without truncation,
and a pinned read-only verification accepts 50,000 reordered IDs but
rejects a same-count stream with one missing and one repeated ID.
No source files, approved bytes or candidate files are changed.
Reproduce with `python -m unittest test_contract_csv_budget -v`.

```sh
python scripts/build_zipapp.py --out batchreceipt-source.pyz
python batchreceipt-source.pyz --compile-contract plan.csv --out contract.json
python batchreceipt-source.pyz --validate-contract contract.json
```

The installed `batchreceipt-contract` command from development source
supports the same fields. This is not included in the older beta.2
preview. A native test compiled one plan in a Unicode directory using
the standalone application, then ran three actual producer processes.
All exited zero and produced all four names: the complete contract
passed, wrong identity/header/row count/digest flagged four IDs, and a
separate short CSV flagged only input `002`. The plan and compiled
contract stayed unchanged.

### Validate a plan before launching a producer (development source)

For an existing JSON contract, run a read-only preflight independently
of an expensive local conversion, model or batch job:

```sh
batchreceipt --validate-contract contract.json
batchreceipt --validate-contract contract.json --strict-directory-names
```

The same contract-validation function as the execution path checks
the JSON schema, duplicate keys, declared IDs, portable output paths,
and collisions. The strict option also checks parent-directory spelling.
Exit 0 means the **contract**, not the delivery, is valid. JSON reports
`phase: "contract_preflight"`, `contract_valid: true`, input and artifact
counts, and counts by check kind. Invalid plans exit 2. No producer
command or stage is accepted, no files are generated or updated, and
the positive summary does not include artifact paths or input IDs.
Error diagnostics can include offending names; keep them local.
This option does not test the producer, disk availability or output
contents. It is not present in the published beta.2 zipapp.

In the current development source, declared artifact paths reject symbolic
links and Windows reparse points (including directory junctions) at every
path component, with or without an expected byte digest. These paths are
reported as `symlink`. The stage root itself is checked without following
links before and after the producer: replacement by a junction is rejected
as `stage_replaced`, even if it points back to the original directory and
its followed identity still agrees. The root check applies to default,
pinned-digest and exact-inventory modes. The development-source regression
includes a real Windows junction in a temporary fixture. The producer still
must be trusted and the stage quiet. This is not a security sandbox or concurrent-write protection.

### Opt-in exact stage inventory (development source)

For a dedicated deliverable directory, use `--exact-stage` before the
command separator. This checks the actual regular-file inventory against
the explicit paths, including hidden files, using exact spelling even on
case-insensitive filesystems. An extra file fails the whole receipt, but
does not invent a retry input ID; an expected path absent from the
inventory is a retry candidate. Linked/reparse and special entries
fail the inventory without being descended through; empty ordinary
directories are ignored. Nothing is deleted or renamed. If enumeration
fails, the receipt fails with `complete: false`, not a falsely empty
list. Keep the directory quiet; this is not an atomic scan or a sandbox.

For example, with a six-second synthetic FFmpeg source and two declared
clips, the producer exit was zero and the two required files passed,
but the actual stage included a third clip. The exact inventory now
rejects the extra file. [Reproducible FFmpeg segment example](examples/FFMPEG-SEGMENT-DELIVERY.md#extra-output-segments).
This option is not present in the released beta.2.

### Opt-in distinct file identities (development source)

Use `--require-distinct-files` before the command separator when each
declared artifact must be a separate filesystem object. Pairwise
device/inode identities are checked, independent of exact inventory and
content equality. Identical bytes in separate files remain valid.
If two names are hard links to the same object, the receipt fails with
their sorted paths in `file_identities.alias_groups`; it does not invent
a retry input ID when each artifact itself passes. Absent or unsupported
identity evidence reports `complete: false` and null alias groups, not
an empty successful result. The option is absent from released beta.2.

Native Linux regression: two nonempty outputs, same bytes, both expected
paths, producer exit 0. Ordinary exact inventory passed when the producer
used `os.link`, but an in-place edit of one output changed the other.
Distinct-file review rejects that case and accepts separately written
files with identical bytes. Run:

```sh
python -m unittest -v test_distinct_files
```

This is a quiet-directory check of identities reported by the host, not
a guarantee of independent copy-on-write storage, no alias outside the
declared paths, future edit semantics, or safety against concurrent
writers. Nothing is edited by the receipt. The test edits a synthetic
fixture only. Combine with `--exact-stage` when extra outputs must also
be rejected.

The stage directory must be new. Identical bytes on successive successful runs are valid; a previous run's output cannot satisfy checks in a reused stage. BatchReceipt does not sandbox the producer; use only commands you trust. It does not judge transcript accuracy, infer provenance from a filename, or prove that JSON identifiers weren't fabricated by the producer.

## Real CLI example: three font exports, one delivered

[Run the FontTools replay](examples/fonttools_partial_batch.py) with Python and FontTools installed (`python3 examples/fonttools_partial_batch.py`). It creates its own toy fonts, runs offline, and uses a temporary directory. The batch asks TTX to export the name tables of two individual fonts and a font collection in between. The collection intentionally omits the required font number.

Observed on FontTools 4.61.1:

| Input | Declared result |
| --- | --- |
| First font | Delivered, 1,315 bytes |
| Font collection | Empty output, needs correction |
| Last font | Empty output, not reached in this run |

TTX already exits 1. BatchReceipt preserves that failure and adds the exact incomplete subset: `collection` and `last`. All three output paths existed, so a check for presence alone would miss the distinction. A nonempty file is not proof that arbitrary TTX is valid.

We also replayed the same batch at upstream commit `23d415fd5ef1` and at the open [FontTools #4513](https://github.com/fonttools/fonttools/pull/4513) head `bc6a76e8ca62`. The proposed cleanup changed the failed collection output from **empty to missing**. The untouched last job still left an empty reservation. Replacing only `ttx.py` in the upstream snapshot with the proposed version reproduced this difference. Both versions returned exit 1 and BatchReceipt named the same two retry candidates. The producer fix and the per-input receipt address different problems.

## Real CLI example: same-name audio files

On a machine with MLX Whisper and a local model, [use the MLX adapter](examples/mlx_receipt.py) to keep recordings from different folders from overwriting each other:

```sh
python3 examples/mlx_receipt.py --stage new-output --model /path/to/local-model \
  --format srt folder-a/meeting.wav folder-b/meeting.wav
```

The two inputs become `input-0001.srt` and `input-0002.srt`. The source mapping is printed to stderr. If only the second output is missing, the JSON receipt names `input-0002` for retry. This is one CLI invocation per input, so the model may load more than once. A nonempty output does not prove transcript accuracy.

We tested the upstream CLI parser and real TXT, SRT, and VTT writes with simulated transcription: three complete deliveries and three runs with the second output missing. No model was loaded for these tests.

## Check JSON Lines delivery

A CLI that reports results as JSON Lines can deliver fewer records than
expected even when the file is nonempty. Use a declared contract such as:

```json
{"version":1,"inputs":[{"id":"export","artifacts":[
  {"path":"results.jsonl","kind":"jsonl","expected_rows":3}
]}]}
```

Only LF delimits records. Splitting using Python's `str.splitlines()`
also recognizes Unicode line separators that can be valid inside JSON
strings. In a real local **jq 1.7** replay, three fictional input records
containing U+0085, U+2028 and U+2029 in string fields were exported with
`jq -c .`; all three parsed correctly one per LF, but
`splitlines()` produced six fragments. The JSONL receipt accepts those
three intact records, rejects malformed or incomplete JSON, and reports
`wrong_row_count` when the valid record count differs from the contract.

A generic JSON stream parser also has a different contract. The
[jq 1.7 manual](https://jqlang.org/manual/v1.7/#invoking-jq) describes
whitespace-separated input values; [JSON Lines](https://jsonlines.org/)
requires LF framing. A separate actual jq 1.7 replay supplied the same
two fictional objects under six physical layouts (each string preserves
the embedded Unicode separators above):

| Delivered layout | jq exit / parsed values | BatchReceipt structure check |
| --- | --- | --- |
| LF | 0 / 2 | accepted |
| CRLF | 0 / 2 | accepted |
| No final LF | 0 / 2 | accepted |
| A blank record between values | 0 / 2 | rejected |
| Two values on one physical line | 0 / 2 | rejected |
| Bare CR separators | 0 / 2 | rejected |

A synthetic producer writes all six files and exits 0. Actual
BatchReceipt returns exit 1 and identifies just the three invalid
layouts as retry candidates; all files remain byte-identical to
the producer's outputs. This is not a jq defect, nor an identity test:
its successful parse answers a different question. Reproduce with
`python -m unittest test_jsonl_artifact -v` (jq optional).

An entire JSON Lines file is not necessarily one JSON document. Use
`kind=json` for single-document exports and `kind=jsonl` for record
streams. The checker does not infer which records should exist.
It does not rewrite the source, execute JSON content, or repair corrupted
records. The actual-jq test is skipped if jq is not installed.

### Require the exact JSONL identity roster

For data exports, model batch outputs or joined tables, a matching count
can conceal missing and duplicated identities. Development source accepts
an independently approved list of exact expected string IDs:

```json
{"version":1,"inputs":[{"id":"export","artifacts":[
  {"path":"results.jsonl","kind":"jsonl","jsonl_identity_key":"custom_id",
   "expected_jsonl_ids":["001","002","003"]}
]}]}
```

Every record must be an object carrying a valid nonblank string under
that exact top-level key. Each approved ID must occur once; ordering is
irrelevant, but leading zeros, case and Unicode spelling remain exact.
A missing, unexpected, repeated or non-string ID yields
`wrong_jsonl_ids`; malformed JSONL still yields `invalid_jsonl`.
The list must contain distinct nonblank strings; `[]` explicitly
requires an empty stream. If `expected_rows` is also present, it must
equal the roster length. The check streams records, uses memory
proportional to the approved roster plus one parsed line, and exposes
only the artifact verdict in the receipt, not the record IDs.

A real local SQLite join with fictional rows produces these results,
both with three valid JSONL records and producer exit 0:

| Delivered IDs | Count-only | Exact roster |
| --- | --- | --- |
| 003, 002, 001 | accepted | accepted |
| 003, 001, 001 | accepted | rejected |

The second join omits 002 and duplicates 001 because its lookup table
has two matching rows for 001 and none for 002. The pinned core CLI
selects only the insufficient artifact's original input contract for
review, without executing a retry. Run the dependency-free native
regression and exhaustive 729-sequence check:
`python -m unittest test_jsonl_roster -v`.
This checks identity only, not answer correctness, content, service
status or automatic retry authorization. For explicit API result/error
envelope checks, see [Batch ID reconciliation](examples/BATCH-ID-RECEIPT.md).

### Verify the ordered CSV row roster

This opt-in CSV contract checks the declared row order. This is useful
for spreadsheet extracts, reports, or downstream position-based processing.
For example, a successful join can replace row 002 with a second row 001,
or reverse the order, while preserving every header and the row count:

```json
{"version":1,"inputs":[{"id":"export","artifacts":[
  {"path":"results.csv","kind":"csv","columns":["id","value"],
   "csv_identity_column":"id","expected_csv_ids":["001","002","003"],
   "expected_rows":3}
]}]}
```

Choose the identity column and ordered roster independently of the producer's
output. IDs must be distinct nonblank literal strings; the column must be
present, and must be included in `columns` if supplied. The ordered array
may be empty to require a header-only CSV. An omitted, duplicated, changed,
or out-of-order ID yields `wrong_csv_ids` (after existing structural,
row-count and null-count checks). Leading zeroes, case, and Unicode spelling
are exact; no numeric or Unicode normalization is performed. The verifier
compares sequence positions while streaming, without storing the delivered
row roster or exposing its values in the receipt. Quoted multiline records,
the explicit nullable dialect, pinned hashes, exact-stage inspection and
retry selection use the same check. A successful receipt describes the
selected column, not the correctness of every other cell.

In a real local SQLite export of three invented records, all three CSVs
passed the count-only check. The approved ordered roster accepted only the
correct export; a duplicated join and a descending sort both failed. The
portable source zipapp returns only the two rejected input contracts from
the existing retry selector (no retry execution). The 216-sequence oracle,
literal Unicode/nullable/digest controls and compiler are covered by:

```sh
python -m unittest test_csv_roster -v
```

This is a development-source feature, not part of the published beta.2.

## Check the ordered pages of a merged PDF

The optional [PDF merge receipt](examples/PDF-MERGE-RECEIPT.md) compares
rendered pages from independently approved inputs with the final merge.
A real pdfunite replay detects reordered or duplicated pages despite
matching total page count. This evidence is specific to one rendering
configuration, not semantic document or signature validation.

## Check a muxed subtitle track

Use [the read-only subtitle receipt example](examples/subtitle_receipt.cjs) with Node.js and FFmpeg to compare one embedded MKV track with the approved UTF-8 SRT:

```sh
node examples/subtitle_receipt.cjs 0 approved.srt final.mkv
```

`0` means the first subtitle track, not stream zero of the whole video. Exit 0 means the cue text and timing match; exit 1 is a mismatch; exit 2 means the comparison could not be made. In the FFmpeg replay, the matching track passed despite different raw SRT bytes, and the checker detected an exchanged episode, a 100 ms offset, and a missing cue. It does not validate translation quality, OCR image subtitles, or check on-screen styling.

## Check whether CSV identifiers survived a batch

Use [the standalone CSV receipt](examples/id_receipt.py) after an import/export or conversion. It compares exact identifier strings by an independent, unchanged, unique row key, not by row position or by identifier set:

```sh
python3 examples/id_receipt.py before.csv after.csv --key row --id id
```

For example, if rows `a,001` and `b,002` become `a,002` and `b,001`, the row count and identifier set both match, but the receipt flags both changed IDs. The comparison preserves leading zeros, whitespace and large integers as text. It also flags missing/new rows, blank identifiers and repeated identifiers. If repeated business identifiers are legitimate (e.g. SKUs), use `--allow-repeated-ids`; stable row keys must still be unique.

Exit 0 means all declared comparisons passed, 1 means at least one row needs review, and 2 means the check could not be made. The example reads UTF-8 CSV (including BOM), emits local JSON containing the compared identifiers, and does not edit or upload either file. Keep that report private if the identifiers are sensitive. If no unchanged independent key exists, this comparison cannot establish row identity.

On Python 3.12 with pandas 2.2.3, a six-row synthetic round trip with default type inference changed five nonblank identifiers (including a large-integer collision); preserving identifiers as strings kept all five exact. The unchanged blank row still needs review in both cases. These results describe this fixture, not every CSV conversion or Excel. Run the 15 tests (the pandas replay is skipped if pandas is not installed):

```sh
python3 -m unittest discover -s examples -p test_id_receipt.py -v
```

### Public-data replay: when county identifiers lose their leading zeros

[Download the official Census LEHD county codebook](https://lehd.ces.census.gov/data/lehd-snapshot-doc/S2024/_static/codebooks/codebook__SSCCC.csv) from the [S2024 codebook](https://lehd.ces.census.gov/data/lehd-snapshot-doc/S2024/appendices/value_labels.html#county-codes), then run this optional example in a Python environment:

```sh
python -m pip install pandas==2.2.3 duckdb==1.4.3
python examples/census_id_replay.py codebook__SSCCC.csv
```

The demo selects 67 named Alabama counties, excludes the unspecified aggregate, and performs local CSV round trips. In the tested snapshot (SHA-256 `60a4fe95686366703d8ccb0bd05c6657f3473b6b95438a0034a8e8a315d04445`):

| Scenario | Identifier type | Rows flagged |
|---|---|---:|
| DuckDB 1.4.3 default | VARCHAR | 0 |
| DuckDB explicit text | VARCHAR | 0 |
| DuckDB forced numeric (negative control) | BIGINT | 67 |
| pandas 2.2.3 default | int64 | 67 |
| pandas explicit text | string | 0 |
| Deliberately swapped two codes | text | 2 |

All output rows still exist; the swap even preserves the entire identifier multiset. BatchReceipt's example detects the *row association* using the unchanged label as a key within this snapshot. Import identifiers as text to prevent damage; the receipt independently checks what survives. This does not establish stable county labels across releases, a production Census failure, or Excel behavior. The replay writes only to a temporary directory and prints the observed results and source hash.

## Check identifiers after CSV → XLSX delivery

The [CSV-to-XLSX identifier receipt](examples/CSV-XLSX-ID-RECEIPT.md)
compares a declared identifier column against its exact original strings
by a stable row key. Numeric cells with a text display format do not
satisfy the literal-text contract. In actual synthetic tests of two XLSX
writers, each changed three of five identifiers when written as numbers,
even with the text format; writing literal strings preserved all five.
The read-only receipt flags numeric or formula cells without disclosing
values in the report.

## Check literal XLSX text in Markdown exports

The [spreadsheet text receipt](examples/XLSX-TEXT-RECEIPT.md) checks
selected stored text cells against a plain Markdown table by stable row
key. It detects changes that survive row-count checks, including loss
of literal decimal-like IDs and NA codes at the parsing or formatting
stage. No selected cell values are copied into the receipt.

## Compare month membership when date formats are ambiguous

[The date receipt example](examples/date_receipt.py) checks which rows actually fall in a month. It is independent of the batch runner and needs only Python 3.10+. It supports ISO `YYYY-MM-DD` and numeric slash dates with either day-first (DMY) or month-first (MDY) ordering; it refuses impossible or unsupported nonblank dates.

```sh
python3 examples/date_receipt.py first.csv --key row --date date --month 2026-02 \
  --after second.csv --after-key key --after-date stamp
```

For two input files whose stable row keys are `a` and `b` and date values are respectively `02/03/2026` and `03/02/2026`, each convention yields **one** February record, but which record depends on the convention. The receipt gives an exact range of 0–2 membership disagreements if the two exports use independently unknown conventions. It gives 0 disagreements when `--same-convention` is justified by the export contract. Use `--convention DMY --after-convention MDY` when those actual conventions are known; the receipt finds both rows disagree. Known shared convention must not be assumed just because two counts are equal.

Without `--after`, the tool audits one table and reports definite/ambiguous target-month memberships. With a second table it reports certain and possible differing row keys, plus exact minimum/maximum differences under the modeled assumptions: one date convention per source, independently unknown blank dates, and unchanged unique common row keys. A row absent from a table is not a row with an unknown date. Exit 0 means month membership is determined (single table) or matches under all modeled interpretations (two tables); 1 means review needed; 2 means comparison cannot be made. This is a local, read-only JSON receipt; keep it private if record keys are sensitive. It cannot infer true dates, prove record identity without a stable key, or handle arbitrarily mixed conventions.

Evidence: pandas 2.2.3 with explicit date formats selected opposite records in the two-row synthetic example, and independent JavaScript/Python implementations agreed on 1,250 generated paired comparisons against a brute-force model. Neither result is an assertion about real archive systems or Excel.

## Reproduce the evidence

```sh
python3 -m unittest -v
python3 benchmark.py
```

The fixed nine-case synthetic matrix includes two valid controls and seven negative controls. Exit-only accepted 6 of the 7 invalid cases; exit plus expected-path existence accepted 4; the declared BatchReceipt policy accepted 0. All three accepted both valid cases. These are chosen test cases, **not** estimated failure rates. A shell script implementing the same checks should agree with BatchReceipt. The test suite also exercises a real FFmpeg 7.x invocation if FFmpeg is installed.

Motivating reports: [Whisper returns success without an output](https://github.com/openai/whisper/pull/2959), [Whisper overwrites equal output names](https://github.com/openai/whisper/pull/2942), and [LibreOffice returns zero without a PDF in one restricted execution environment](https://github.com/anthropics/claude-code/issues/79373). [FFmpeg already offers native empty-output checks](https://ffmpeg.org/ffmpeg.html); use those when appropriate. [Snakemake](https://snakemake.readthedocs.io/en/stable/snakefiles/rules.html) and [Nextflow](https://training.nextflow.io/latest/side_quests/debugging/) provide output checks in a workflow. The narrower goal here is a per-input artifact receipt around an existing command.

MIT licensed.

## Check selected numeric report formats

[Number-format declaration receipt](examples/XLSX-NUMBER-FORMAT-RECEIPT.md): five native workbook controls preserve every worksheet byte and identical pandas values, but three style-only changes remove percentage/scaling or hide numbers. A format-ID-only renumber passes; compare literal declarations, not rendered text.

## Check named-range binding independently of formulas and caches

The [selected XLSX name binding receipt](examples/XLSX-NAMED-REFERENCE-RECEIPT.md) compares scoped local absolute references. Four native workbooks retain byte-identical worksheet XML, formulas and saved caches; a changed global reference and a same-name local override both point to a different cell. A same-target override is a declaration difference, not a calculation error. No workbook is edited or formula evaluated.

## Check selected XLSX formula caches

A spreadsheet export may contain the right formula but the wrong saved
result. For example, XlsxWriter writes a zero formula cache by default and
requests recalculation when opened ([documented behavior](https://xlsxwriter.readthedocs.io/working_with_formulas.html#formula-results)).
A reader that only retrieves cached values sees zero, even when the
formula should return 30.

The optional [formula receipt](examples/formula_receipt.py) independently
checks selected same-sheet rectangular SUM formulas containing only literal
integers:

```sh
python -m pip install openpyxl==3.1.5
python examples/formula_receipt.py totals.xlsx --sheet Totals --cell C1
```

Add further `--cell` flags to check other totals on the same sheet. The
report distinguishes matching, mismatching, missing/empty, nonnumeric
and unsupported caches. Exit 0 means all selected totals matched, 1 means
a check requires review, and 2 means invalid input. The tool is read-only,
loads the workbook into memory, and never repairs or recalculates it.

The supported subset excludes blanks, text, booleans, dates, nested formulas,
other functions, ranges over 10,000 cells, and a total absolute magnitude
above 999,999,999,999,999. It is not an Excel formula engine; do not treat
an unsupported result as a validated value. Keep the JSON receipt private
if values are sensitive.

On generated files with XlsxWriter 3.3.5 and openpyxl 3.1.5, expected 30
was observed as 0 by default, 30 with an explicit correct cache, and 29
with a deliberately wrong cache. Editing an input with openpyxl removed
the formula cache. A true sum of zero passed. These are synthetic
reproductions of library behavior, not a claim of an Excel bug.

```sh
python -m pip install openpyxl==3.1.5 XlsxWriter==3.3.5
python -m unittest discover -s examples -p test_formula_receipt.py -v
```

## Compare monthly membership under two reporting timezones

Report totals may differ because the same instant falls in different
calendar months under two reporting policies. The optional
[timestamp month receipt](examples/timestamp_month_receipt.py) compares
one CSV's records by unique stable key, using two explicit IANA reporting
zones, rather than comparing totals alone.

```sh
python examples/timestamp_month_receipt.py events.csv --key id --timestamp time --month 2024-02 --first-zone UTC --second-zone Asia/Shanghai
```

Input timestamps must contain a full date, time and known explicit offset
or Z, with at most six fractional digits. Naive timestamps, unknown
`-00:00` offsets, invalid dates, empty data and duplicate stable keys are
rejected. This does not guess the original timezone or convert ambiguous
local clock readings into instants. Each result lists the count difference,
both membership-only counts and changed IDs with both local timestamps.
Exit 0 means the memberships agree, 1 means at least one membership differs
(even if counts agree), and 2 means the comparison could not be made.
The CSV is not changed. Keep the output private if records are sensitive.

Python 3.10+ uses the host IANA rules through `zoneinfo`. On Windows or a
host lacking timezone data, install the optional
[tzdata package](https://pypi.org/project/tzdata/2026.6/):
`python -m pip install tzdata==2026.6`. Timezone databases may change;
record your actual timezone-data source/version for consequential reports.

### Public dataset replay

Download the [historical USGS catalog CSV](https://earthquake.usgs.gov/fdsnws/event/1/query?format=csv&starttime=2024-01-31&endtime=2024-03-02&minmagnitude=4.5&orderby=time-asc)
using the [official catalog query](https://earthquake.usgs.gov/fdsnws/event/1/).
Use format=csv, starttime=2024-01-31, endtime=2024-03-02,
minmagnitude=4.5, orderby=time-asc. Save it as events.csv.
The observed snapshot had 540 distinct event IDs and SHA-256
`c4b4f250dbb7890c9857b1cad32530e1d1550b5295f0e207815e09c915541d02`.
Historical catalog records may be revised; results refer to that snapshot.
The timezones are alternative reporting conventions applied to the same
global records, not their geographical local times.

| February 2024 comparison | UTC | Other zone | UTC only | Other only | Changed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Asia/Shanghai | 508 | 507 | 6 | 5 | 11 |
| America/Los_Angeles | 508 | 514 | 1 | 7 | 8 |

The Shanghai report total differs by just one, but 11 IDs differ.
Independent pandas 2.2.3 timezone conversion agreed on the complete ID
sets. This is not a fault in the USGS catalog or an earthquake forecast.
The example exposes how a reporting policy changes membership.

Run the nine tests, including daylight-saving boundary and equal-total
controls, with `python -m unittest discover -s examples -p test_timestamp_month_receipt.py -v`.

## Verify one output row per original row after a join

Equal record counts and monetary totals do not prove that a report retained
each source row. A join can omit one row and duplicate another of equal value.

The optional [row-grain receipt](examples/row_grain_receipt.py) checks a
one-output-row-per-source-row contract against two CSV exports:

```sh
python examples/row_grain_receipt.py original.csv joined.csv --key id
```

Use `--output-key source_id` if the output renamed the source's row ID
column. The original IDs must be unique and nonblank; repeated destination
IDs are reported rather than discarded. The receipt lists missing IDs,
expanded IDs with observed row counts, and unexpected IDs with counts.
The count difference equals extra copies plus unexpected rows minus
missing rows. IDs remain exact text, including leading zeros and whitespace.
Exit 0 = grain preserved, 1 = discrepancies, 2 = invalid comparison.
The audit is read-only. It does not prove the correctness of joined values
or the choice of join keys; it is unsuitable when fan-out is intended.
Keep receipts private if row IDs are sensitive.

A synthetic SQLite replay in the tests joins source rows a (100), b (100),
c (50) against a lookup that matches a twice, b zero times, c once.
The result is still three rows and totals 250, but the receipt reports
missing b and expanded a (2 copies). The same synthetic example under
pandas 2.2.3 produces the same default inner-join result;
`validate="many_to_one"` catches duplicate lookup keys but permits an
inner join to omit an unmatched source row when the lookup keys are unique.
These are normal join semantics, not defects in either library.

```sh
python -m unittest discover -s examples -p test_row_grain_receipt.py -v
```

### Public county data: why removing duplicate matches is not a repair

The [Vintage 2024 US Census county estimates CSV](https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/counties/totals/co-est2024-alldata.csv)
contains 3,144 county-level rows (summary level 050). Its
[official file layout](https://www2.census.gov/programs-surveys/popest/technical-documentation/file-layouts/2020-2024/CO-EST2024-ALLDATA.pdf)
specifies separate state and county FIPS codes. Joining two projections of
this **same** snapshot provides a known identity control: a fact should
match the lookup with its own combined state/county code.

Download the CSV as `census.csv`, then run this read-only, standard-library
replay from the source directory:

```sh
python examples/census_join_replay.py census.csv
```

Observed snapshot SHA-256:
`abcc8720d669e793bbfdcd440eeec37a78db3b452adbe4ccd1eadf7c72b522b9`.
Only county-level rows are included; the population columns below sum the
selected local records, not a separately published national total.

| Join choice | Output rows | Sum of fact population | Source IDs flagged by grain receipt | Wrong lookup identities |
| --- | ---: | ---: | ---: | ---: |
| County name only | 14,524 | 1,375,528,614 | 1,684 | 11,380 |
| County name, keep lowest code per name | 3,144 | 340,110,988 | 0 | 1,262 |
| Combined state/county FIPS code | 3,144 | 340,110,988 | 0 | 0 |

There were 422 repeated county names (for example Washington County had
30 distinct codes). Deduplicating the lookup by name fixes row count and
even preserves the fact population total, but silently assigns 1,262 rows
to the wrong lookup identity. The row-grain receipt correctly checks
multiplicity; it cannot establish semantic correctness. Where possible,
retain and compare an independent lookup identity, not only source row ID.
The pandas 2.2.3 replay reproduced all three outcomes, including a
`validate="many_to_one"` join on the deduplicated lookup. These are
deliberately selected join strategies over genuine public data, not a
Census data error or a claim about an existing production report.

```sh
python -m unittest discover -s examples -p test_census_join_replay.py -v
```

### Combine the two checks when you know the expected lookup identity

Keep a stable original row key and an independently known lookup ID in
the original export. Retain the same source row key together with the
actual lookup ID in the joined export (do not just copy the expected ID
forward). If the output is intended to retain one row per source row:

```sh
python examples/row_grain_receipt.py original.csv joined.csv --key id &&
python examples/id_receipt.py original.csv joined.csv --key id --id lookup_id --allow-repeated-ids
```

Only run the second check if the first succeeds. A grain discrepancy
prevents the identity check from meaningfully comparing unique source
rows. The repeated-ID option allows several distinct source rows to
legitimately refer to the same lookup; it does not relax source row-key
uniqueness. If you do not have an independently known expected lookup ID,
the second check cannot establish which lookup is correct.

We exercised both existing CLI entry points on CSV exports of the
county-data experiment above (source `id` = full GEOID, expected
`lookup_id` = source GEOID; joined `lookup_id` = actual related row's
GEOID). Name-only: grain exit 1 / 1,684 flagged keys; identity alone
exit 2 because source keys repeat in the output. Deduplicated names:
grain exit 0, identity exit 1 / 1,262 changed IDs. Full GEOID join:
both exit 0. Keep real receipts private if identifiers are sensitive.
Both CLI checks are read-only.

### Identical-looking redacted PDFs can retain different disclosure channels

[Known-marker probes and two-renderer replay](examples/PDF-MARKER-RECEIPT.md): actual PyMuPDF and Poppler render three fictional redacted PDFs identically, while two retain the marker in metadata, an attachment or historical bytes. The local read-only command reports exact selected marker counts separately, no marker values. Four further matching-render controls show three decoded annotation/form/bookmark strings missed by raw-byte and page-text probes. A negative probe is not a sanitization certificate.

### Public country codes: a valid ID can look like a missing value

The [UN M49 overview](https://unstats.un.org/unsd/methodology/m49/overview/)
lists Namibia as ISO alpha-2 `NA` (alpha-3 `NAM`). In a 248-row projection
of the English HTML table, pandas 2.2.3 `read_csv(dtype=str)` followed by
CSV export preserved all row counts but replaced this one legitimate code
with an empty value. The existing row-grain check found no differences;
the identity check flagged `NAM` as both changed and blank. Explicit
`keep_default_na=False` preserved all 248 codes.

The same import mistake combines with pandas' documented null-key
matching behavior: in two **synthetic** transactions (one `NA`, one
empty), a left merge with `validate="many_to_one"` mapped both rows to
Namibia. The multiplicity check still passed. Keeping literal reference
codes and explicitly declaring only the empty transaction value missing
(`keep_default_na=False, na_values={"alpha2": [""]}`) mapped the second
row to no country, agreeing with SQLite's left join on a SQL NULL.
These are intended import/join semantics, not defects in the UN data or
pandas. A grain check alone is not proof of lookup correctness; the
identity receipt flags blank IDs for review rather than deciding whether a
blank is legitimate in your business rules.

Save the UN overview HTML locally as `m49.html` and run this optional
replay (requires pandas and lxml; no new BatchReceipt runtime dependency):

```sh
python examples/m49_null_replay.py m49.html
```

Observed HTML SHA-256:
`b9048114f6e7f2abda83bf03d4263c9d7cd1bd7230e3d0461025ee7839a7a1fb`.
The source may change; the helper reads the actual table rather than
redistributing the snapshot. See pandas
[CSV import options](https://pandas.pydata.org/docs/reference/api/pandas.read_csv.html)
and [merge documentation](https://pandas.pydata.org/docs/reference/api/pandas.merge.html).

## Validate the shape of a CSV batch delivery

A producer can return success and write a nonempty CSV while leaving out
records. An ordinary physical line count is also not sufficient when
a quoted field contains a line break. The source-tree `csv` artifact
contract adds an explicit header and expected record-count policy
without changing the existing `file`, `nonempty` or `json` kinds.

```json
{"version":1,"inputs":[
  {"id":"table-a","artifacts":[{"path":"a.csv","kind":"csv",
    "columns":["id","note"],"expected_rows":2}]},
  {"id":"table-b","artifacts":[{"path":"b.csv","kind":"csv",
    "columns":["id","note"],"expected_rows":2}]}
]}
```

The actual test producer uses Python's CSV writer to create two exports:
A contains two records, one with a quoted embedded newline; B contains
only one record. The producer returns 0 and both output files are
nonempty. BatchReceipt passes A and reports only B for retry
(`wrong_row_count`). Other controls check header-only legitimate
outputs, column order, duplicate headers, malformed records and UTF-8.

**Check the raw producer output before normalizing it.** In an actual
pandas 2.2.3 replay, a valid `id,id.1` header and a duplicate `id,id`
header both become the same `id,id.1` DataFrame and byte-identical CSV
when written back. All four artifacts have two data records. The
BatchReceipt CLI accepts the valid raw file and both normalized files,
but flags only the duplicate raw file for retry (`invalid_csv`). This is
normal pandas header disambiguation, not a pandas defect. Once the
original header is discarded, a normalized CSV cannot prove what was
delivered before parsing. [Run the replay](examples/test_csv_header_normalization.py)
with `python -m unittest discover -s examples -p test_csv_header_normalization.py -v`.

Supply the expected count and header from an independent input contract
or approved inventory, not from the very output being checked. Matching
counts cannot prove row association or semantic correctness; use the
separate identifier receipt when appropriate. This accepts the standard
library comma-delimited CSV parser's syntax and size limits; it does
not infer another delimiter, Excel presentation, row identity or
business meaning. The new kind is available in source, not claimed
to be in a previously published release.

For richer table schemas and validation reports, use [Frictionless](https://framework.frictionlessdata.io/docs/guides/validating-data.html). Great Expectations also provides [exact row counts](https://docs.greatexpectations.io/docs/reference/learn/data_quality_use_cases/volume/) and [ordered column checks](https://docs.greatexpectations.io/docs/reference/learn/data_quality_use_cases/schema/). BatchReceipt's CSV policy is deliberately limited: its purpose is to associate a small structural check with each input's declared output and retry candidate, without replacing an existing CLI or data-validation framework.


### Release membership control

The portable builder explicitly includes only `batchreceipt.py`,
`LICENSE` and its generated entrypoint; setuptools likewise declares
the single runtime module. In an independent Linux source build at
`1fd431550c25bff776af34d546ae011ef2bb4105`, ordinary extra files
(a benign generated example marker and an untracked module) changed
neither zipapp nor wheel bytes between two copies, with matching
`SOURCE_DATE_EPOCH` for the wheels. The actual zipapp matched the
downloaded public beta.2 artifact byte-for-byte (16,980 bytes, published
SHA-256 `562cdc809b301d18117318ab93852fb2e5dc09f52203477103790c5a297d3971`).
The two newly built wheels matched each other, not the older published
wheel. Archive inventories confirmed 3 and 7 files respectively,
with neither control marker; isolated portable and installed wheel
demos passed. These are exact membership and first-run observations,
not a universal guarantee of safe contents. The public beta.2
release has not been changed.


### Pin the approved contract itself (development source)

A structurally valid stale plan can name the same files but omit a required
artifact digest. Obtain the exact SHA-256 of the independently approved JSON
plan and retain it separately from the attempted delivery. Use it in both
read-only preflight and the actual run:

```sh
batchreceipt --validate-contract plan.json --require-contract-sha256 APPROVED_SHA256
batchreceipt --contract plan.json --require-contract-sha256 APPROVED_SHA256 --stage fresh -- producer "{out}"
```

Replace `APPROVED_SHA256` with the approved 64 lowercase hexadecimal
characters, and `producer` with the actual command. The opt-in flag
rejects different exact bytes before creating a stage or launching the
producer. A matching pin adds `contract_sha256` to the result, including
a completed failed-delivery receipt, while legacy result shapes are unchanged.
The same bytes are hashed and parsed once; the digest binds the loaded
contract snapshot, not the file's later contents. A formatting-only
change (including CRLF versus LF) requires a new approved digest.
This does not sign the report, bind producer arguments or authorize artifact
contents. Protect the independently approved digest and use the artifact
checks separately. The public beta.2 does not include this option.


### Recheck a received directory without launching a producer (development source)

```sh
batchreceipt --verify-stage --contract approved.json --stage received --require-contract-sha256 APPROVED_SHA256
```

[Workbook calculation-policy receipt](examples/XLSX-CALCULATION-POLICY-RECEIPT.md): three actual XlsxWriter workbooks preserve identical worksheet XML, formulas and saved results but differ in calculation declarations. Explicit pinned workbook and batch checks reject policy drift without recalculating formulas.

For delivered report workbooks, the [pinned batch XLSX review](examples/XLSX-BATCH-REVIEW.md) separately verifies per-job selected cell intent, edit-policy and print declarations against one approved workbook template. It reviews existing files only, without launching a producer. [Compare resubmissions](examples/XLSX-RESUBMISSION-RECEIPT.md) to identify repaired reports and previously accepted snapshots that changed despite matching selected facts. The optional [effective name binding](examples/XLSX-BATCH-REVIEW.md#opt-in-to-the-effective-binding-of-an-ordinary-defined-name) check catches a changed selected formula input declaration even when stored cell values and formula text still match.

This separate read-only mode validates the existing ordinary directory
against the declared artifact constraints and **always** checks the exact
regular-file inventory. Unexpected files, missing files, links and
unsupported entries fail review. Optionally require distinct file
identities. The independently approved plan digest is optional; when
provided it protects the exact loaded contract bytes as in ordinary runs.

The JSON has `phase: "stage_verification"`, `producer_executed: false`
and `artifacts_match` rather than a producer-success `ok` field. Exit 0
means the observed artifact constraints matched, 1 means a mismatch or
unavailable inventory, 2 means invalid invocation, plan or stage.
It refuses producer arguments and does not mkdir, copy, modify or publish
anything. An original producer that exited nonzero remains unsuccessful
even when this later artifact-only review matches. Keep the original
receipt separately. Use a quiet, trusted local directory; these checks
do not establish an atomic snapshot or rule out every concurrent change.
The public beta.2 lacks this mode.

The [selected XLSX table binding receipt](examples/XLSX-TABLE-BINDING-RECEIPT.md)
checks a named table's declared rectangular range, ordered column names,
and header/total row roles via the selected worksheet's own relationship.
Seven native variants preserve the same DataFrame; five change or remove
the table declaration while the ordinary resave and cross-writer equivalent
match. No Excel/structured-reference evaluation or workbook edit.

### Check the delivery sequence of presentation slides (development source)

Try 16 local receipt decisions with `python -S -B -m examples.try_pptx_review`
(no packages or office installation). Fictional declaration fixtures only.

[PPTX chart axis ID receipt](examples/PPTX-CHART-AXIS-RECEIPT.md) checks a selected chart’s unsigned identifiers and reference graph without an Office application.

[Slide sequence receipt](examples/PPTX-SLIDE-SEQUENCE-RECEIPT.md):
all individual slide XML files can match while the assembled slideshow
runs in a different order. Check ordered slide IDs, visibility and
referenced slide XML against a pinned approved PPTX without installing
an office application. This is a narrow read-only revision acceptance
check, not a rendering or semantic comparison. Add `--require-notes`
when speaker notes must also be preserved across the revision.
Add `--require-links` for relationship-backed slide and external navigation.

### Read-only GitHub Actions delivery gate

A source checkout now includes a composite action for the existing
`--verify-stage` command. Given a **quiet** candidate folder, an independently
approved contract, its pinned SHA-256, and a new report path outside the stage,
it checks the exact inventory, each declared artifact and distinct file
identities. It never runs a producer or retries delivery. Code 0 matches,
1 differs, 2 indicates unavailable or invalid evidence.

Use an immutable reviewed commit of this repository for a remote action
reference; the local checkout example below uses `./`. Store the approved
SHA-256 separately from candidate generation, not a hash computed from the
candidate's contract at verification time. Use an existing reports directory.

```yaml
- uses: actions/setup-python@v5
  with:
    python-version: "3.12"
- uses: ./
  with:
    contract: approved/contract.json
    contract-sha256: ${{ vars.APPROVED_CONTRACT_SHA256 }}
    stage: delivery
    report: reports/delivery.json
```

A missing artifact fails the action and the receipt identifies the affected
input as a retry candidate, **not** an authorization to rerun it.
The action requires pre-existing directories, refuses links in the supplied
paths and never overwrites the receipt. This is a read-only check of a quiet
stage, not a sandbox against hostile concurrent filesystem writers. No model
API, package installation or automatic external transfer is required.

[Selected XLSX chart binding receipt](examples/XLSX-CHART-BINDING-RECEIPT.md) detects changed chart ranges, series order, chart family or absence even when worksheet cell data is identical.

The [conditional-warning declaration receipt](examples/XLSX-CONDITIONAL-RULE-REPLAY.md) independently compares ordinary numeric warning rules, priority, stop flags and resolved RGB styles; also available in pinned batch XLSX review. Identical cell data does not establish identical warning logic.

The chart-binding check is also available in the [fixed-snapshot combined XLSX receipt](examples/XLSX-DECLARATION-RECEIPT.md#chart-binding-and-print-scope-on-the-same-approved-bytes); explicit independent SHA-256 pin required.

Try the four-check workbook workflow: `python -B -m examples.try_xlsx_review --with-chart`. Same data, four independent declaration checks, actual pandas data-only export. See [trial results](examples/observed-xlsx-chart-review-trial.json).

[Selected XLSX chart cache receipt](examples/XLSX-CHART-CACHE-RECEIPT.md): five
native workbooks with byte-identical worksheet XML and chart references expose
four stored-cache differences (value, label, order, missing point). The pinned
snapshot receipt independently verifies exact cached points without rendering or
evaluating formulas.

A [same-workbook chart literal-source consistency receipt](examples/XLSX-CHART-CACHE-RECEIPT.md#check-the-same-workbooks-cache-against-literal-source-cells)
independently catches a stale cache even when both compared workbooks carry the
same stale data. It reports source coordinates and refuses formula sources,
not a formula engine or chart renderer.

[Selected DOCX table row layout receipt](examples/DOCX-TABLE-LAYOUT-RECEIPT.md)
checks repeat-header and non-splitting row declarations even when ordered cell
text and page counts are unchanged.


### Check declared nullable CSV delivery (development source)

An ordinary row count cannot distinguish null and empty text. For an
**explicitly declared** quote-all-nonnull dialect, use per-column aggregate
checks. Bare empty fields mean null, quoted empty fields (`""`) mean empty
text; nonnull fields are quoted, doubled quotes are escaped, and records end
with CRLF (including the final record) by default. Set `"csv_record_ending":"lf"`
for a producer that emits LF; mixed endings are refused. Embedded CR/LF within quotes remain
part of a field. The header is quoted, UTF-8 with optional BOM, and at least
two explicit columns are required.

```json
{"version":1,"inputs":[{"id":"001","artifacts":[
  {"path":"out.csv","kind":"csv","columns":["id","note"],
   "expected_rows":2,"expected_null_counts":{"note":1}}
]}]}
```

The data rows `"a",` and `"b",""` have one null, but changing the first to
`"a",""` leaves a structurally valid two-row file with zero nulls.
The new contract rejects it with `wrong_null_count` and selects only
that input in an exact-stage retry contract, without running a producer.
The same check applies to pinned/observed and ordinary artifacts, streams
bounded chunks, and honors the existing decoded-character CSV field limit.
An invalid declared dialect returns `invalid_csv`, not a guessed null count.
A count mismatch does not prove individual row identity; a row-wise swap
preserving counts passes this aggregate check. For exact cell comparison see
[DigitWitness's separate nullable CSV receipt](https://github.com/aevumworks/digitwitness/blob/05e89b43c00eb02a970cf588720b4231f6a91933/nullable_csv_receipt.py).
This does not change unspecified ordinary CSV or the older released beta.2.

The native source and portable zipapp trial writes both two-row files with
one synthetic producer (exit 0), selects only the wrong-count input and
verifies that selection launches nothing:
`python -S -B -m unittest test_nullable_csv_artifact -v`.


#### Native Arrow and pandas delivery example

PyArrow 25.0.1 `write_csv(quoting_style="all_valid")` writes a valid
quote-all-nonnull string table with LF record ends. Use the explicit
`csv_record_ending: lf` contract (the existing CRLF default remains strict).
For the same invented 100 two-column rows, pandas 2.2.3
`to_csv(quoting=csv.QUOTE_ALL, lineterminator="\n")` reports success but
writes nulls as quoted empty strings. An independent Arrow receiver configured
with `quoted_strings_can_be_null=False` preserves all 100 rows in the Arrow
export and 81 in the pandas export; both have 100 rows and the same headers.
The BatchReceipt aggregate null-count contract passes only the Arrow delivery:
10 nulls per selected column versus 0 in the pandas delivery.

Run the native fixture with the two pinned dependencies installed:
`python -B -m examples.nullable_csv_producer_replay`. The sample uses string
columns and does not imply every Arrow or pandas CSV quoting/null policy is
equivalent. It makes the producer, declared dialect and receiver explicit.

### Array formula mode

[Dynamic-array declaration review](examples/XLSX-ARRAY-MODE-RECEIPT.md): all formula texts/ranges survive six native workbook round-trips, but three dynamic workbooks lose their markers.

#### Scan quoted fields in contiguous chunks

The development parser now retains quote-free spans as bounded decoded
text chunks instead of appending each character separately. Escaped
quotes, CRLF/LF declarations, embedded newlines, bare null versus quoted
empty text and the decoded-character field budget keep the same rules.
The streaming parser still consumes a field in order across chunk cuts.

```sh
python -S -B nullable_csv_benchmark.py
```

A direct old/new local run of 4,000 synthetic rows and 6,102,918 decoded
characters (including Chinese text, escaped quotes, embedded line endings
and nulls) returned the same acceptance result. One observed run fell from
1.498 to 0.088 seconds, approximately 17 times faster on Python 3.12.
The benchmark also verifies every decoded field value independently.
The regression exercises every single cut of short literal fields in
both declared newline modes, plus long astral Unicode fields crossing
the parser's read boundary and the exact character budget. Timing is
illustrative, not a performance guarantee, and no package or vendor
CSV conversion is involved.
