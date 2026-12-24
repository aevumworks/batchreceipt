# Choose the delivery check that matches your problem

BatchReceipt checks an existing batch command's declared outputs.
The optional examples below check specific output meanings after
delivery. They are narrow tools, not a universal file validator or
another workflow engine.

## Start with no dependencies

From the repository root, choose a new output directory:

```sh
python batchreceipt.py --contract example.json --stage demo-out -- python fixture.py "{out}" partial
```

The fictional producer exits 0 but omits one requested report. The
receipt exits 1 and names only the missing input, while retaining
the successful file. See [contract kinds and CLI usage](../README.md)
for nonempty, JSON, JSON Lines and CSV output checks.

## Choose your task

| You need to know… | Start here | Optional dependencies |
| --- | --- | --- |
| Were all requested files delivered, with expected basic structure? | [Core contract](../README.md) | None |
| How does build freshness differ from artifact identity? | [GNU Make grouped-target replay](MAKE-GROUPED-REPLAY.md) | GNU Make 4.3+ (POSIX) |
| Does parseable JSON satisfy an explicitly supplied inline schema? | [JSON schema receipt](JSON-SCHEMA-RECEIPT.md) | jsonschema |
| Did each asynchronous Batch request have one result or recorded error? | [Batch ID reconciliation](BATCH-ID-RECEIPT.md) | None; local JSONL files |
| Did a font-export batch leave empty reservations? | [FontTools replay](fonttools_partial_batch.py) | FontTools |
| Did same-name recordings overwrite one another? | [MLX Whisper adapter](mlx_receipt.py) | MLX Whisper and a local model for actual transcription |
| Did the export reach the recorded pagination terminal and preserve ordered IDs? | [Pagination receipt](PAGINATION-RECEIPT.md) | Standard library |
| Did ordered PDF pages survive a merge? | [PDF merge receipt](PDF-MERGE-RECEIPT.md) | PDFium, Pillow |
| Did JPEG-to-PNG conversion preserve the oriented decoded RGB pixels? | [JPEG–PNG receipt](JPEG-PNG-RECEIPT.md) | Pillow; ImageMagick for the replay |
| Does a known line have the expected length under the declared DXF units? | [DXF line and batch review](DXF-LINE-RECEIPT.md) | ezdxf |
| Does a muxed subtitle track match approved cue text and timing? | [Subtitle receipt](subtitle_receipt.cjs) | Node.js, FFmpeg |
| Did exact CSV identifiers survive import/export? | [CSV ID receipt](id_receipt.py) | None |
| Did each original row survive exactly once after joining? | [Row-grain receipt](row_grain_receipt.py) | None |
| Are identifiers still literal text after CSV to XLSX? | [CSV–XLSX ID receipt](CSV-XLSX-ID-RECEIPT.md) | openpyxl |
| Did stored spreadsheet text survive Markdown export? | [XLSX text receipt](XLSX-TEXT-RECEIPT.md) | openpyxl, see guide |
| Do selected stored SUM formula caches equal their independent expected values? | [Formula receipt](formula_receipt.py) | openpyxl |
| Did selected calendar dates survive a change of XLSX date system? | [Stored XLSX date receipt](XLSX-DATE-VALUE-RECEIPT.md) | openpyxl |
| Did month membership change under different date interpretations? | [Date receipt](date_receipt.py) | None |
| Did month membership change under different explicit time zones? | [Timestamp month receipt](timestamp_month_receipt.py) | IANA time-zone data (tzdata where unavailable) |
| Did the explicitly required test actually pass rather than skip? | [Required-test receipt](REQUIRED-TEST-RECEIPT.md) | Your trusted unittest suite |

The detailed usage, evidence and limits for the standalone scripts
without their own guides are in the [root README](../README.md).
Optional libraries are not required by BatchReceipt's core.

## Two useful end-to-end paths

For a drawing-export workflow, [run the fictional DXF batch](DXF-LINE-RECEIPT.md):

```sh
python -m pip install ezdxf==1.4.5
python examples/dxf_batch_replay.py
```

The example generates its own four files and intentionally omits a
fifth. Structural checking detects the missing file; the independent
line-length check also flags the inappropriate unit metadata and
the unknown units. It never repairs or retries automatically, and
does not certify drawing dimensions.

For archived tabular reports, first establish independent row identity
and date meaning, then compare using the CSV identifier, row-grain
and date receipts above. Those checks answer separate questions: an
unchanged count can still conceal swapped IDs or membership. Use the
XLSX date check if an independently known cell calendar date matters,
not as a positional comparator for reordered worksheets.

## Reproduce before applying to real data

```sh
python -m unittest -v
python -m unittest discover -s examples -v
python benchmark.py
```

These tests report their own optional-dependency skips. A green suite
does not prove a skipped integration was executed. Review the
example's exact scope and dependency requirements before relying on
it. Keep actual private artifacts and report identifiers local.
