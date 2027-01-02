# Choose the delivery check that matches your problem

[DOCX same-row merge retention](DOCX-MERGE-PARAGRAPH-RECEIPT.md) demonstrates a staged adapter that retains meaningful inline paragraph XML.

[Immich media delivery receipt](IMMICH-MEDIA-DELIVERY.md) checks actual media and sidecar bytes plus the supplied catalog association, with legacy-path warnings.
[Immich sidecar catalog receipt](IMMICH-SIDECAR-RECEIPT.md) distinguishes existing linked paths from the preferred on-disk file using real filesystem checks and simulated catalog records.
[PDF heading stage](PDF-HEADING-STAGE.md) extracts all explicitly approved pages into a new verified JSON file without overwriting existing output.
[PDF heading line receipt](PDF-HEADING-RECEIPT.md) checks approved line boundaries even when plain extraction returns merged words.
[ODT list start repair](ODT-LIST-START-REPAIR.md) moves only an independently approved misplaced start to its first item, verifies the new file, and preserves the source.

[ODT list start receipt](ODT-LIST-START-RECEIPT.md) compares approved starts against actual independent decimal list declarations and identifies an invalid attribute placement.

BatchReceipt checks an existing batch command's declared outputs.
The optional examples below check specific output meanings after
delivery. They are narrow tools, not a universal file validator or
another workflow engine.

[Restic daily retention review](RESTIC-DAILY-REVIEW.md) checks independent backup day coverage against a real dry-run, without deleting snapshots.
[Restore file receipt](RESTORE-FILE-RECEIPT.md) verifies approved bytes, timestamps and hard-link relationships after a backup restore.
[Restore reconciliation](RESTORE-RECONCILE.md) constructs a verified new tree from independently approved local and staged snapshot files without modifying either source.

[Linkwarden migration preflight](LINKWARDEN-MIGRATION-PREFLIGHT.md) identifies bookmark pin occurrence changes, URL normalization and documented hierarchy loss before importing a backup.

[Bookmark backup metadata and original evidence](BOOKMARK-BACKUP-REVIEW.md) checks approved list membership, exact metadata occurrences and separately retained original bytes.

## Check the complete delivery chain

[Native Arrow copy-close replay](ARROW-COPY-CLOSE-RECEIPT.md) checks actual delivered bytes after a simulated local close failure, including stale files and partial batch delivery.

[Artifact and transport acceptance](DELIVERY-CHAIN.md) combines BatchReceipt and PackReceipt against separately approved contracts; six actual CLI controls distinguish sender failure from changed transport.

## Check photo archive metadata
[XMP face roster receipt](XMP-FACE-ROSTER-RECEIPT.md) distinguishes absent declarations from an explicit empty face list, with real ExifTool comparisons.

[TIFF rational receipt](TIFF-RATIONAL-RECEIPT.md) checks exact selected resolution and exposure values, including zero-denominator declarations despite intact image pixels.

[Photo preview batch receipt](PHOTO-PREVIEW-BATCH-RECEIPT.md) checks explicitly paired original/preview snapshots for wrong filename format and a collapsed-black preview.

[Image share format receipt](IMAGE-SHARE-FORMAT-RECEIPT.md) checks actual local image format versus filename extension, including mislabeled WebP mobile previews.

[Photo capture-time receipt](PHOTO-CAPTURE-TIME-RECEIPT.md) checks the original timestamp, offset and fractional precision separately from pixel equality.

[Explicit photo/XMP pair receipt](PHOTO-XMP-PAIR-RECEIPT.md) catches sidecar swaps across folders with identical basenames, using actual no-install JPEG examples.

[Complete place representative roster](PLACE-ROSTER-RECEIPT.md) checks same-city thumbnail collisions against complete country/state/city tuples in a selected photo roster, with separate unresolved locations.

[Movie extras visibility roster](MOVIE-EXTRA-ROSTER.md) checks selected multi-part movie exports for hidden, swapped or omitted bonus-item IDs.

[PNG XMP receipt](PNG-XMP-RECEIPT.md) checks literal tag multiplicity and localized captions independently of decoded pixels.

[Episode name preflight](EPISODE-NAME-PREFLIGHT.md) reviews explicit media path rosters before import, including ambiguous punctuation and candidate collisions.
[Episode bundle preflight](EPISODE-BUNDLE-PREFLIGHT.md) reviews a local library directory and preserves subtitle/audio names in the proposed bundle.

## Check audiobook chapter delivery

[M4B chapter receipt](M4B-CHAPTER-RECEIPT.md) uses exact rational timing and ordered titles; six native deliveries show that equal decoded audio does not prove correct navigation.

[Complete M4B delivery contract](M4B-DELIVERY-RECEIPT.md) combines audio, chapters and cover under one independently pinned approval.

[Extracted audiobook cover receipt](M4B-EXTRACTED-COVER-RECEIPT.md) checks a correct embedded cover separately from the file selected by downstream extraction.

[M4B cover receipt](M4B-COVER-RECEIPT.md) compares the independently approved PNG with the attached cover’s decoded dimensions and RGBA; eight native deliveries demonstrate why correct audio is not sufficient.

## Check a selected animation or TIFF frame edit

[Frame-edit receipt](FRAME-EDIT-RECEIPT.md) compares the entire decoded PNG against an independently approved rectangle edit of a pinned original frame; actual PNG exports expose lost edits after metadata reads.

[Preview signal receipt](PREVIEW-SIGNAL-RECEIPT.md) screens approved opaque photos for entirely near-black thumbnails; native TIFF controls distinguish positive previews from black replacements.

## Check an explicit PNG description clear

[PNG description state receipt](PNG-DESCRIPTION-RECEIPT.md) distinguishes empty, absent and retained captions while independently checking decoded RGB identity.

## Check archived document navigation
[Plain paragraph boundary receipt](PANDOC-PARAGRAPH-RECEIPT.md) separates exact paragraph grouping from flattened text in three native Pandoc builds.

[Static HTML fragment receipt](HTML-FRAGMENT-RECEIPT.md) checks actual internal link destinations and unique IDs; twelve captured Pandoc outputs are replayable without installing Pandoc.
[EPUB library preflight](EPUB-LIBRARY-PREFLIGHT.md) screens multiple explicitly named books for both navigation conditions in one offline command, bound to a file snapshot.

[EPUB spine fallback preflight](EPUB-SPINE-FALLBACK.md) resolves the declared XHTML-only chapter alternatives and reports missing selections; native conversions show why exit zero is not enough.

[EPUB anchor nesting receipt](EPUB-ANCHOR-NESTING.md) checks all literal XHTML members for nested anchors; 48 native EPUB conversions capture the source-placement difference.

## Check bilingual PDF table cell text

[PDF attachment delivery](PDF-ATTACHMENT-DELIVERY.md) checks exact named embedded payloads independently of update status or document appearance.

[PDF Dublin Core metadata receipt](PDF-XMP-DC-RECEIPT.md) distinguishes legacy attributes and canonical XMP declarations after a metadata update or clear.

[Literal PDF whitespace receipt](PDF-SPACE-WIDTH-RECEIPT.md) compares approved text to a pinned page and extraction option; native two-version replay measures spaces lost or inserted.

[Ordered PDF cell receipt](PDF-CELL-TEXT-RECEIPT.md) compares text and table shape with an independent approved matrix; native observations expose reversed Arabic words even with correct IDs and amounts.

## Check images on a copied Excel worksheet

[Picture identity and explicit anchor receipt](XLSX-PICTURE-ANCHOR-RECEIPT.md) checks embedded PNG bytes, anchor coordinates and extents without installing a workbook reader. Native fixtures show why unchanged cell contents and picture count cannot prove that an image was copied correctly.

## Start with no dependencies

From the repository root, choose a new output directory:

```sh
python batchreceipt.py --contract example.json --stage demo-out -- python fixture.py "{out}" partial
```

The fictional producer exits 0 but omits one requested report. The
receipt exits 1 and names only the missing input, while retaining
the successful file. See [contract kinds and CLI usage](../README.md)
for nonempty, JSON, JSON Lines and CSV output checks.


## Check a video delivery without installing BatchReceipt

[Three requested FFmpeg video segments, only two delivered](FFMPEG-SEGMENT-DELIVERY.md)
uses the published portable beta.2, a UTF-8 spreadsheet contract and a
synthetic six-second video. Stream copy exits zero but yields two clips;
forced keyframes produce three in this fixture. Independent FFprobe
checks distinguish the actual clip durations from mere file presence.

## Check JPEG orientation independently of raw pixels

[An exact JPEG orientation receipt](JPEG-ORIENTATION-RECEIPT.md) distinguishes raw decoded RGB from EXIF-oriented RGB. Actual eight-orientation fixtures retain the same compressed image but change decoded display order; a real JPEG-to-PNG batch demonstrates why all 8 files can arrive while seven are incorrectly oriented.

## Keep failures visible when saving the receipt in CI

In Bash, a plain `batchreceipt ... | tee receipt.json` can report the
exit status of `tee` rather than BatchReceipt. Saving a good-looking JSON
file is not sufficient. Enable `pipefail` and preserve the pipeline's
status before doing any further logging or publishing:

```bash
set -o pipefail
if python batchreceipt.py --contract example.json --stage demo-out -- python fixture.py "{out}" partial | tee receipt.json; then
  echo "Accepted"
else
  status=$?
  echo "Delivery or receipt write failed" >&2
  exit "$status"
fi
```

Run from the repository root, with a fresh stage and report path. The
partial fixture deliberately fails; replace `partial` with `all` for
the positive control. Alternatively, redirect stdout directly to the
report and check the command's exit status before continuing.

Measured with Bash 5.2.37 and Python 3.12.16, using the real BatchReceipt
CLI and its existing synthetic producer:

| Fixture | Producer exit | Plain `tee` | `pipefail` + `tee` | Direct redirection |
| --- | ---: | ---: | ---: | ---: |
| Missing output (`partial`) | 0 | 0 | 1 | 1 |
| Complete (`all`) | 0 | 0 | 0 | 0 |
| All outputs, producer failed (`failed`) | 7 | 0 | 1 | 1 |

The last failed batch has no retry candidates: a failed producer is
still a failed delivery even if every declared artifact exists. A
Linux negative control with `tee /dev/full` also returned nonzero
under `pipefail`, despite a successful producer. Do not treat an
unwritten or partial report as acceptance. These shell examples are
Bash-specific; other shells need their own status handling.

## A successful last result is not a complete batch

For independent status records, `jq -e` exits according to the **last**
result, not all the results. Even `jq -e -s 'all(.[]; ... )'` cannot
establish membership in an independently declared request set; it also
returns true for an empty array. For a Batch API JSONL export, compare
outputs against the original request IDs and the required response state.

Run the [optional native jq replay](jq_batch_acceptance_replay.py) with
jq on PATH, from the repository root:

```sh
python examples/jq_batch_acceptance_replay.py
```

Actual jq 1.7 and our existing local `batch_id_receipt` CLI evaluated
eight invented responses. No API calls or model outputs are involved.
The first two checks test HTTP 200 and explicit null error; the receipt
compares the two declared IDs and requires a completed Responses body.

| Input fixture | Last result | All observed | Declared receipt |
| --- | ---: | ---: | ---: |
| Both completed | 0 | 0 | 0 |
| First HTTP failure | 0 | 1 | 1 |
| Last HTTP failure | 1 | 1 | 1 |
| Empty | 4 | 0 | 1 |
| Missing request | 0 | 0 | 1 |
| Repeated ID | 0 | 0 | 1 |
| Unexpected ID | 0 | 0 | 1 |
| HTTP 200 but incomplete body | 0 | 0 | 1 |

The numbers are actual process exit codes, not accuracy estimates.
A stronger jq filter could explicitly compare IDs and body states as
well; the example demonstrates a missing acceptance contract, not a jq
bug. Use `python -m examples.batch_id_receipt requests.jsonl --output
responses.jsonl --require-responses-completed` on local files if every
request is for /v1/responses. The receipt is not proof of semantic answer
quality; reports include IDs and should remain private if IDs are sensitive.
The optional test executes jq when installed; it skips cleanly otherwise.

## Preserve the acceptance exit in PowerShell scripts

A PowerShell script can finish successfully as a process even after a
native command returned nonzero. This is distinct from Bash's pipeline
status behavior above. Run the [optional PowerShell smoke script](save_receipt.ps1)
with PowerShell 7.4+, a trusted Python executable and the downloaded
beta.2 portable app. Choose fresh stage/report paths:

```powershell
pwsh -NoProfile -File ./examples/save_receipt.ps1 -Python python -App ./batchreceipt-0.1.0-beta.2.pyz -Stage ./demo-out -Report ./receipt.json -Mode partial
```

This intentionally exits 1. The script uses `Tee-Object` to show and save
the receipt, explicitly saves the native program's `$LASTEXITCODE`
immediately, and exits with that value. It also stops on receipt-file
writing errors; a successful producer is not proof the receipt was saved.
The script is for the existing synthetic fixture and refuses a previously
existing report path. It does not claim atomic output or a new production
runner.

Observed with an independently downloaded, checksum-verified beta.2 .pyz
and PowerShell 7.5.4 **on Linux**. The implicit variant logged the status
then finished without an explicit exit; the other variants explicitly
returned the saved native exit.

| Fixture | BatchReceipt native exit | Implicit script process exit | Explicit Tee | Explicit redirection |
| --- | ---: | ---: | ---: | ---: |
| Missing output | 1 | 0 | 1 | 1 |
| Complete | 0 | 0 | 0 | 0 |
| All outputs, producer failed | 1 | 0 | 1 | 1 |

The actual smoke script also rejected a nonexistent receipt parent
directory with a nonzero exit; all three successful writes matched their
stdout JSON. See Microsoft's
[automatic variables documentation](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_automatic_variables)
for the distinction between `$?` and `$LASTEXITCODE`.
This is not a PowerShell defect. A process-status-sensitive caller must
propagate the intended status. No Windows host run is asserted from the
Linux result; the optional integration test runs on hosts with compatible
PowerShell available, including a fresh portable build.

```sh
python -m unittest discover -s examples -p test_save_receipt_powershell.py -v
```

## Choose your task

| You need to know… | Start here | Optional dependencies |
| --- | --- | --- |
| Were all requested files delivered, with expected basic structure? | [Core contract](../README.md) | None |
| Which options exist in the released beta versus source? | [Portable CLI capability replay](PREVIEW-CAPABILITIES.md) | None; trusted local zipapps |
| Does a Git checkout build the same portable application? | [Portable checkout reproducibility](PORTABLE-CHECKOUT-REPRODUCIBILITY.md) | Git; local synthetic CLI demos |
| How does build freshness differ from artifact identity? | [GNU Make grouped-target replay](MAKE-GROUPED-REPLAY.md) | GNU Make 4.3+ (POSIX) |
| Does parseable JSON satisfy an inline schema and, when requested, supported format assertions? | [JSON schema receipt](JSON-SCHEMA-RECEIPT.md) | jsonschema |
| Did each asynchronous Batch request have one result or recorded error? | [Batch ID reconciliation](BATCH-ID-RECEIPT.md) | None; local JSONL files |
| Did a font-export batch leave empty reservations? | [FontTools replay](fonttools_partial_batch.py) | FontTools |
| Did two images with the same basename silently collide? | [ImageMagick batch replay](IMAGEMAGICK-BATCH-REPLAY.md) | ImageMagick 7 |
| Can an ordinary DOTX template become a DOCX without changing other package members? | [Word template package conversion](DOCX-TEMPLATE-KIND.md) | Standard library; python-docx for native replay |
| Did paragraph style bindings and their declared inheritance survive? | [DOCX style binding receipt](DOCX-STYLE-BINDING-RECEIPT.md) | Standard library; python-docx for native replay |
| Did a Word revision history survive the delivery? | [Selected DOCX revision receipt](DOCX-REVISION-RECEIPT.md) | Python only; native writer replay uses python-docx |
| Why can a Word document batch retain memory after finishing each item? | [Isolated document retention study](DOCX-BATCH-RETENTION.md) | Native python-docx 1.2.0 |
| Are Word review comments still attached to their original text? | [Classic DOCX comment receipt](DOCX-COMMENT-RECEIPT.md) | Python only; native writer replay uses python-docx 1.2.0 |
| Did merged Word cells preserve internal link targets? | [DOCX bookmark receipt](DOCX-BOOKMARK-RECEIPT.md) | Standard library; python-docx for native replay |
| Did a Word merge retain editable inline text controls? | [DOCX content-control receipt](DOCX-CONTENT-CONTROL-RECEIPT.md) | Standard library; python-docx for native replay |
| Did Word sections retain their header/footer inheritance and content? | [DOCX section header/footer receipt](DOCX-SECTION-MARGINALIA-RECEIPT.md) | Standard library; python-docx for native replay |
| Did Word table row layout declarations survive? | [Word table row layout receipt](DOCX-TABLE-LAYOUT-RECEIPT.md) | Python only; native writer replay uses python-docx |
| Did the full-width table grid honor explicit page margins? | [Word table grid width receipt](DOCX-TABLE-WIDTH-RECEIPT.md) | Standard library; python-docx for replay |
| Did DOCX-to-HTML deliver its intended image assets? | [Pandoc media replay](PANDOC-MEDIA-REPLAY.md) | Pandoc, python-docx, Pillow |
| Did same-name recordings overwrite one another? | [MLX Whisper adapter](mlx_receipt.py) | MLX Whisper and a local model for actual transcription |
| Did a successful Whisper batch deliver every declared output format? | [Whisper all-formats receipt](WHISPER-ALL-FORMATS-RECEIPT.md) | Your existing local Whisper CLI and model |
| Did the export reach the recorded pagination terminal and preserve ordered IDs? | [Pagination receipt](PAGINATION-RECEIPT.md) | Standard library |
| Did a raw model-catalog export end before names were projected? | [Model catalog receipt](MODEL-CATALOG-RECEIPT.md) | Standard library |
| Did an ordered merge retain the recipient-reported print geometry even if visual output matches? | [PDF print box receipt](PDF-PRINT-BOX-RECEIPT.md) | pypdf; Poppler/PDFium for the native replay |
| Did ordered PDF pages survive a merge? | [PDF merge receipt](PDF-MERGE-RECEIPT.md) | PDFium, Pillow |
| Did newly created PDF vertices retain the approved decimals? | [PDF vertex plan receipt](PDF-VERTEX-PLAN-RECEIPT.md) | pypdf |
| Did the searchable text layer survive in visually matching PDF pages? | [Searchable PDF text replay](PDF-SEARCHABLE-TEXT-REPLAY.md) | PDFium; see replay dependencies |
| Does the recipient reader expose the corrected tagged OCR text? | [Public ActualText reader replay](PDF-SEARCHABLE-TEXT-REPLAY.md#a-public-tagged-ocr-example-requires-recipient-specific-text-evidence) | Pinned PDF Association source, named native readers |
| Did DOCX paragraph copying preserve actual hyperlink destinations? | [DOCX hyperlink binding](DOCX-HYPERLINK-RECEIPT.md) | Standard library; python-docx for native replay |
| Did a multilingual DOCX paragraph preserve explicit proofing-language runs? | [DOCX language span receipt](DOCX-LANGUAGE-SPAN-RECEIPT.md) | Standard library; python-docx for native replay |
| Did Word list instances remain distinct despite identical text? | [DOCX list receipt](DOCX-LIST-RECEIPT.md) | Standard library; python-docx for native replay |
| Can identical-looking redacted PDFs retain known marker text or historical bytes? | [Known marker receipt](PDF-MARKER-RECEIPT.md) | PyMuPDF, pypdf; Poppler for native replay |
| Does the selected reader return approved text and exclude known stale text? | [Literal PDF text contract](PDF-SEARCHABLE-TEXT-REPLAY.md#check-an-explicit-recipient-text-contract) | One selected PDFium, MuPDF, pypdf or Poppler reader |
| Does a tagged PDF retain the approved Poppler structure-text sequence? | [PDF tagged reading order](PDF-TAG-ORDER-REPLAY.md) | Poppler pdfinfo; see replay dependencies |
| Does the final poster encode the independently approved QR payload? | [QR payload receipt](QR-PAYLOAD-RECEIPT.md) | Pillow, ZXing-C++ |
| Did each TIFF page preserve selected capture metadata? | [TIFF page metadata receipt](TIFF-PAGE-METADATA-RECEIPT.md) | Standard library; Pillow for the replay |
| Did the compressed TIFF actually use the required 64-bit container and per-page compression? | [TIFF container receipt](TIFF-CONTAINER-RECEIPT.md) | Standard library; Pillow and tifffile for the replay |
| Did JPEG-to-PNG conversion preserve the oriented decoded RGB pixels? | [JPEG–PNG receipt](JPEG-PNG-RECEIPT.md) | Pillow; ImageMagick for the replay |
| Did a truecolor PNG retain its embedded ICC profile or explicit sRGB-converted samples? | [PNG profile receipt](PNG-PROFILE-RECEIPT.md) | Pillow/LittleCMS; optional ImageMagick |
| Does a transparent PNG preserve alpha or match on declared backgrounds? | [PNG alpha receipt](PNG-ALPHA-RECEIPT.md) | Pillow |
| Does a known solid-color transparent composite have invalid mask values or dark halos? | [Solid composite receipt](SOLID-COMPOSITE-RECEIPT.md) | None; MoviePy/OpenCV for native replay |
| Does a known line have the expected length under the declared DXF units? | [DXF line and batch review](DXF-LINE-RECEIPT.md) | ezdxf |
| Is a single block-inserted line in the approved digital modelspace coordinates? | [DXF INSERT line receipt](DXF-INSERT-LINE-RECEIPT.md) | ezdxf |
| Did a vertex-identical polyline retain the approved arcs and closure? | [DXF polyline receipt](DXF-POLYLINE-RECEIPT.md) | ezdxf |
| Does a muxed subtitle track match approved cue text and timing? | [Subtitle receipt](subtitle_receipt.cjs) | Node.js, FFmpeg |
| Did exact CSV identifiers survive import/export? | [CSV ID receipt](id_receipt.py) | None |
| Did selected CSV text fields retain embedded line endings and values by stable row key? | [CSV text receipt](CSV-TEXT-RECEIPT.md) | None |
| Did a two-level CSV reader retain every literal cell after short records? | [Multiheader CSV receipt and padding](CSV-MULTIHEADER-RECEIPT.md) | None; pandas for native replay |
| Did an inferred leading index or global null rule erase literal IDs and cells? | [Explicit CSV index and null-scope receipt](CSV-INDEX-NULL-RECEIPT.md) | None; pandas for native replay |
| Did a loadable checkpoint retain every tensor name, shape and dtype? | [Safetensors schema receipt](SAFETENSORS-SCHEMA-RECEIPT.md) | safetensors + NumPy |
| Did Parquet serialization preserve exact timestamp resolution? | [Parquet timestamp replay](PARQUET-TIMESTAMP-REPLAY.md) | PyArrow |
| Did each original row survive exactly once after joining? | [Row-grain receipt](row_grain_receipt.py) | None |
| Are identifiers still literal text after CSV to XLSX? | [CSV–XLSX ID receipt](CSV-XLSX-ID-RECEIPT.md) | openpyxl |
| Did Excel export the intended worksheet revision and row-value associations? | [Worksheet selection and handoff](XLSX-SHEET-SELECTION-REPLAY.md) | pandas, openpyxl, XlsxWriter for replay |
| Did stored spreadsheet text survive Markdown export? | [XLSX text receipt](XLSX-TEXT-RECEIPT.md) | openpyxl, see guide |
| Did stored spreadsheet error cells become blanks during export? | [XLSX error receipt](XLSX-ERROR-RECEIPT.md) | openpyxl |
| Do selected stored SUM formula caches equal their independent expected values? | [Formula receipt](formula_receipt.py) | openpyxl |
| Did selected calendar dates survive a change of XLSX date system? | [Stored XLSX date receipt](XLSX-DATE-VALUE-RECEIPT.md) | openpyxl |
| Did declared formulas retain expected stored integer results? | [Formula cache receipt](XLSX-FORMULA-CACHE-RECEIPT.md) | openpyxl |
| Do array formulas retain their supported dynamic-array cell metadata? | [Array mode receipt](XLSX-ARRAY-MODE-RECEIPT.md) | Python standard library; native replay optional |
| Did month membership change under different date interpretations? | [Date receipt](date_receipt.py) | None |
| Did month membership change under different explicit time zones? | [Timestamp month receipt](timestamp_month_receipt.py) | IANA time-zone data (tzdata where unavailable) |
| Did the required CI matrix and applicable named steps all pass? | [CI matrix receipt](JOB-MATRIX-RECEIPT.md) | Local job records |
| Did the required test pass with the independently approved parameters? | [Required-test receipt](REQUIRED-TEST-RECEIPT.md) | Your trusted unittest or pytest suite |

The detailed usage, evidence and limits for the standalone scripts
without their own guides are in the [root README](../README.md).
Optional libraries are not required by BatchReceipt's core.

## Check whether text identifiers survived a parser upgrade

An older CSV parser can discard characters even when a column is
explicitly requested as text. [This local replay](pandas_nul_replay.py)
uses eight fictional stable rows, six with an embedded U+0000 in the
identifier (including one quoted multiline Unicode field), then invokes
the existing CSV ID receipt on the exported file.

In isolated Python 3.12.16 environments with PyArrow 25.0.1 available:

| pandas | C engine flagged rows | Python engine flagged rows | PyArrow engine flagged rows |
| --- | ---: | ---: | ---: |
| 2.2.3 | 6 | 0 | 0 |
| 3.1.2 | 0 | 0 | 0 |

All six exports preserved the eight-row count; only the exact content
comparison exposed the older C-engine loss. Re-run with the pandas
version you use:

```sh
python examples/pandas_nul_replay.py
```

The source is synthetic, not an assertion that embedded NUL is a valid
business identifier. Decide whether your actual contract permits it
before importing. This demonstrates one version-specific failure and an
independent check, not that all CSV conversions or engines behave
identically. See the related resolved upstream report
[pandas #66524](https://github.com/pandas-dev/pandas/issues/66524)
about numeric and boolean inference. The replay does not alter or
upload actual files.

## Combine producer and delivery checks

A batch can succeed with a missing output before it is packaged. A
perfect copy of that incomplete package still does not fulfill the
original request. Run the two-stage example with a source checkout of
[PackReceipt](https://github.com/aevumworks/packreceipt), ReportLab and
Poppler's `pdftoppm`:

```sh
python examples/two_stage_pdf_handoff.py --packreceipt-root /path/to/packreceipt
```

Observed with Poppler 26.05.0, ReportLab 4.4.10 and PackReceipt source
commit [abc3380](https://github.com/aevumworks/packreceipt/commit/abc3380add49c032bdceaf0dd79db804e5fd468d).
The generated three-page synthetic PDF requires one PNG per page.

| Case | Producer exit | BatchReceipt | PackReceipt |
| --- | ---: | --- | --- |
| Render only pages 1–2 | 0 | Exit 1, retry page 3 | Do not snapshot |
| Render all three then transfer all | 0 | Exit 0 | Exit 0 |
| Render all three then omit one during transfer | 0 | Exit 0 | Exit 1 |
| Deliberately snapshot the failed two-page batch | 0 | Exit 1 | Self-consistent two-file copy verifies |

Every constructed ZIP passes its own CRC and every transferred file
matches the corresponding source bytes. The last row is a negative
control, not a recommended workflow. First require an independent
output contract and a passing BatchReceipt result, then scan the
accepted stage using PackReceipt, and verify the received folder
against that saved receipt. The example only checks declared file
presence/nonempty bytes and relative paths, not visual drawing
correctness or source authenticity. All files are
fictional and the replay is local.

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

- **Exact decimal delivery:** [Parquet decimal values and schema](PARQUET-DECIMAL-RECEIPT.md) detects numeric loss despite an identical decimal128 column, and distinguishes a changed fixed scale from numeric loss.

- **Nullable text delivery:** [Parquet null and literal empty text](PARQUET-TEXT-RECEIPT.md) checks row-keyed values independently of CSV reader null/quoting policy.

- **End-to-end typed data delivery:** [Parquet three-layer replay](PARQUET-DELIVERY-REPLAY.md) combines actual nonempty artifact receipts, decimal/null acceptance, and PackReceipt transfer checks.

- **Explicit row scope:** [XLSX stored row-hidden flags and CSV membership](XLSX-ROW-SCOPE-RECEIPT.md) distinguishes an all-record export from an independently approved not-hidden selection.
- **Merged group layout:** [XLSX merge receipt](XLSX-MERGE-RECEIPT.md) checks independently approved merge declarations when pandas parses all cell values identically.
- **Input constraints:** [XLSX validation receipt](XLSX-VALIDATION-RECEIPT.md) detects vanished or changed ordinary input-rule declarations even when pandas round-trip preserves the data frame.
- **Printed report scope:** [XLSX print declaration receipt](XLSX-PRINT-SCOPE-RECEIPT.md) checks explicit print area and repeated title declarations independently of identical worksheet values.
- **Stored worksheet filters:** [XLSX AutoFilter receipt](XLSX-FILTER-RECEIPT.md) checks the declared range and ordinary value lists independently of data values.
- **Wide spreadsheet export boundaries:** [XLSX filter bounds](XLSX-FILTER-BOUNDS.md) verifies the expected flat-export rectangle, independently of the writer’s reported range.
- [XLSX navigation receipt](XLSX-NAVIGATION-RECEIPT.md): named tables can stay equal while sheet order, active tab or visibility changes.
- **Check selected table declarations:** [XLSX table binding receipt](XLSX-TABLE-BINDING-RECEIPT.md) distinguishes renamed, truncated or missing tables, column-name changes and totals-row roles even when cell values remain equal.
- **Check selected named reference scope:** [XLSX name binding receipt](XLSX-NAMED-REFERENCE-RECEIPT.md) distinguishes global references and worksheet-local overrides even when formula text, saved cache and all worksheet XML bytes match. The local/import-export result is not a formula calculation.
- **Conditional warnings despite equal values:** [Native XLSX rule replay](XLSX-CONDITIONAL-RULE-REPLAY.md) isolates stop flags and numeric priority without claiming renderer equivalence.
- **Mixed text emphasis:** [XLSX rich emphasis receipt](XLSX-RICH-EMPHASIS-RECEIPT.md) compares selected literal text and explicitly declared bold/italic run spans, independent of shared versus inline storage.
- **Chart display declarations:** [XLSX chart display receipt](XLSX-CHART-DISPLAY-RECEIPT.md) distinguishes hidden-data and blank-display policy even when chart bindings and cell values agree.
- **Numeric presentation declarations:** [XLSX number format receipt](XLSX-NUMBER-FORMAT-RECEIPT.md) resolves selected direct/base format codes and rejects percentage, scaling or visibility changes independently of identical data.
- **Batch effective name target:** [Opt-in selected name binding](XLSX-BATCH-REVIEW.md#opt-in-to-the-effective-binding-of-an-ordinary-defined-name) distinguishes actual target/scope changes from unrelated or shadowed declarations.
- **Resubmission review:** [Compare two batch workbook receipts](XLSX-RESUBMISSION-RECEIPT.md) to distinguish repaired reports from previously accepted files that changed while still passing selected checks.
- **Workbook calculation policy:** [XLSX calculation-policy receipt](XLSX-CALCULATION-POLICY-RECEIPT.md) distinguishes saved calculation mode and refresh declarations even when formula text, cached values and worksheet bytes match; it does not recalculate formulas.
- **One receipt for workbook declarations:** [Combined XLSX declaration review](XLSX-DECLARATION-RECEIPT.md) runs selected merge, validation, print, filter, named-reference, table-binding, navigation and calculation-policy checks against fixed byte snapshots, retaining mismatches and unavailable checks separately.

- **CI and shell handoff:** [Preserve the actual acceptance status while saving JSON](SHELL-EXIT-RECEIPT.md) reproduces the Bash pipeline failure and gives a safe local wrapper.

- **Review notes:** [XLSX legacy note receipt](XLSX-NOTE-RECEIPT.md) catches lost or changed plain notes independently of cell values.
- **Hyperlink destinations:** [XLSX stored links versus cell values](XLSX-LINK-RECEIPT.md) catches lost or changed document destinations even when ordinary spreadsheet values agree.

- **Known-byte partial retry:** [1,024-input retry and fresh full-stage replay](KNOWN-DIGEST-RETRY-REPLAY.md) checks recovery of equal-size swaps and an omitted artifact without overwriting earlier attempts.

- [PPTX chart axis receipt](PPTX-CHART-AXIS-RECEIPT.md): verify unsigned axis IDs, direct graph references, and the whole direct slide chart roster.

- [PPTX slide sequence receipt](PPTX-SLIDE-SEQUENCE-RECEIPT.md): check ordered slide IDs and slideshow visibility even when individual slide parts are byte-identical.

For literal stored formula declarations, including future-function prefixes, see [XLSX future formula receipt](XLSX-FUTURE-FORMULA-RECEIPT.md).

- [Pinned batch XLSX acceptance](XLSX-BATCH-REVIEW.md): a configurable per-job cell contract plus one approved edit/print template, on fixed local snapshots.
- [XLSX edit-policy receipt](XLSX-EDIT-POLICY-RECEIPT.md): password-free sheet protection and selected cell lock/hidden declarations, independent of identical values and formulas.
- [XLSX chart binding receipt](XLSX-CHART-BINDING-RECEIPT.md): selected single chart’s category/value reference declarations and series order, separate from worksheet values.

- [XLSX chart cache receipt](XLSX-CHART-CACHE-RECEIPT.md): independently pinned selected chart references and stored numeric/text points, separate from recalculated results.

- [Literal CSV-to-XLSX row-major writer and verification](CSV-LITERAL-XLSX.md)

- **Selected labels through image transforms:** [EXIF transform labels](EXIF-TRANSFORM-LABELS.md) tests explicitly approved metadata before copy, resize and orientation normalization.

- [MUX stream identity](MUX-STREAM-IDENTITY.md): independently verify selected video and audio stream content.

[PPTX freeform vertices](PPTX-FREEFORM-RECEIPT.md) checks ordered slide-space coordinates against an independent plan.

[Pandoc list-tree receipt](PANDOC-LIST-TREE-RECEIPT.md) verifies nested ordered starts and styles across a Markdown handoff.

- **RSS subscription migration:** [OPML subscription receipt](OPML-SUBSCRIPTION-RECEIPT.md) compares folder memberships and selected refresh/mute declarations, with native parser evidence.

- [DOCX bibliography separator receipt](PANDOC-BIBLIOGRAPHY-RECEIPT.md): check literal label/body tab alignment against approved source.

[Picture description delivery](PANDOC-PICTURE-ALT-RECEIPT.md) distinguishes exact picture alternative descriptions from media locators and omitted pictures in actual DOCX/PPTX conversions.

[Mixed Office delivery review](OFFICE-DELIVERY-REVIEW.md) runs picture and bibliography contracts together on actual pinned DOCX and PPTX files without installing Pandoc.

[Offline Office kit](OFFICE-DELIVERY-REVIEW.md#one-file-offline-application) builds a single reproducible Python zipapp with the real mixed Office example bundled.

[Word compatibility declaration receipt](DOCX-COMPAT-MODE-RECEIPT.md): explicit mode, absent settings and fallback materialization.

[PNG UserComment receipt](PNG-USER-COMMENT-RECEIPT.md): distinguish comments from descriptions on screenshot metadata.

- [Selected DOCX delivery gate](DOCX-SELECTED-DELIVERY.md): verify hyperlink, bookmark, control and revision declarations together.

- [Fixed Office kit input preflight](OFFICE-KIT-INPUT-PREFLIGHT.md): identify changed declared inputs before building.

- [HDR PNG cICP/cLLI acceptance](PNG-HDR-RECEIPT.md): exact static light-level fields and decoded RGB16 pixels across native file round trips.

- [Restore explicitly approved PNG cLLI metadata](PNG-HDR-RESTORE.md): new-output-only byte-preserving recovery after exact sample and color checks.

[PPTX embedded video receipt](PPTX-VIDEO-RECEIPT.md) verifies actual clip, poster and declared volume bindings rather than only media inventory.

[Name-transform preflight](NAME-TRANSFORM-PREFLIGHT.md) detects file and directory identity collapses before a copy, with actual local rclone controls.

[Matroska track role receipt](MUX-TRACK-ROLES.md) compares language, title, default and forced flags bound to decoded content, independent of track order.

[Role-preserving staged remux](MUX-ROLE-STAGE.md) publishes a new local Matroska file only after decoded-role and requested-order acceptance.

- [SQLite WAL backup replay](SQLITE-WAL-BACKUP.md): 24 native local copies demonstrate that integrity and row count cannot establish the expected committed contents.
- [SQLite snapshot backup experiment](SQLITE-SNAPSHOT-BACKUP.md): 72 native incremental backups distinguish approved read snapshots from later commits.
