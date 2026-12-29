# Word table merging may leave a link pointing at nothing

[python-docx issue #1665](https://github.com/python-openxml/python-docx/issues/1665)
reports lost cell-level bookmarks. An independent fictional fixture on
python-docx 1.2.0 confirms the relevant delivery boundary: horizontal
merge keeps every literal text node and the main-document hyperlink
declaration, but deletes the referenced cell-level bookmark start/end.
A paragraph-level bookmark survives the same merge. The earlier
hyperlink-binding receipt accepts both because the anchor text is unchanged.

This new receipt compares main-document named bookmark ranges (literal
concatenated w:t text digest) and ordered direct internal w:hyperlink
labels, anchors and resolved range digests. It rejects a broken approved
anchor, ambiguous bookmark names/IDs and unpaired markers. The user-facing
result never emits the original text or bookmark names. It does not
follow URLs, alter files, resolve field codes, visit rendered destinations,
or certify document fidelity. Identical text ranges at different locations
are intentionally not distinguished except for entry into or exit from a
vertical continuation cell; columns, layout, whitespace
outside w:t, tracked visibility, or other story parts. Trusted settled
inputs only; the same package and XML size bounds as the hyperlink receipt
apply, plus bounded marker/range work.

```sh
python -S -m examples.docx_bookmark_receipt approved.docx merged.docx --require-approved-sha256 <approved-sha256>
python -m pip install python-docx==1.2.0
python -B -m unittest examples.test_docx_bookmark_receipt -v
```

Exit 0 means selected declarations and text ranges match, 1 means mismatch,
2 means unsupported/malformed evidence. This is an independent receiver
check, not an upstream patch.

## Vertical merge calibration

The native 1.2.0 test also merges two rows, using populated and empty
bookmark targets both at cell level and within a paragraph. In the populated
cell-level case the bookmark name and markers survive, but the text moves
to the restart cell and its bookmark now wraps no literal text. In the
empty cell-level case text-range and link bindings still match, yet both
markers remain within the continuation cell. The receipt now independently
compares the continuation-cell status of each start/end marker. A normal
cell and a restart cell are not distinguished, so the two inline controls
still pass. This is OOXML structural evidence, not a claim about Word
rendering or exact navigation geometry.

## Try a complete batch without Office or dependencies

```sh
python -S -B -m examples.try_docx_bookmark_batch
```

The trial creates minimal synthetic DOCX packages in a temporary directory,
with one intact, one missing bookmark, one moved continuation marker, and
one missing delivery. It uses the actual read-only batch reviewer and
checks unchanged input hashes. The separate native tests reproduce
python-docx merge behavior; the trial does not run a document producer or
pretend to validate rendering.

For your own settled delivery, prepare independent approved files and
a pinned JSON roster:

```json
{"schema":"batchreceipt.docx-bookmark-batch.v1","jobs":[{"id":"report-a","approved":"approved.docx","approved_sha256":"<64 lowercase hex characters>","file":"report-a.docx"}]}
```

```sh
python -S -m examples.docx_bookmark_batch_review --approved approved-dir --stage delivered-dir --plan plan.json --require-plan-sha256 <independently-approved-plan-sha256>
```

All approved source hashes and supported bookmark declarations are verified
before any candidate is reviewed. Each result identifies the requested
file and counts; missing and empty deliveries return 1, malformed or
unavailable evidence returns 2 (taking priority), and all matching
selected declarations return 0. Roster only, not a check of unlisted
files. Scope: trusted settled ordinary local paths, at most 128 jobs
and 128 MiB total source/candidate bytes. No file changes or external links
are followed. No assertion about actual document rendering.
