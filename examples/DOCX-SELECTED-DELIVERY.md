# Check four selected Word document declarations in one command

A document with identical literal text can still change the actual hyperlink
target, lose the target of an internal bookmark, flatten an editable
content control, or replace a tracked revision's payload. Use the combined
read-only gate for a like-for-like delivery that must retain these selected
declarations. It reuses four independently tested receipts:

- [Hyperlink declarations](DOCX-HYPERLINK-RECEIPT.md), selected ordered main-document locations and relationship bindings.
- [Bookmark navigation](DOCX-BOOKMARK-RECEIPT.md), named ranges and resolved internal links.
- [Content controls](DOCX-CONTENT-CONTROL-RECEIPT.md), supported inline text controls.
- [Revision history](DOCX-REVISION-RECEIPT.md), selected ordered revision markers in conventional story parts.

```sh
python -S -B -m examples.docx_selected_delivery approved.docx delivered.docx --require-approved-sha256 APPROVED_SHA256
```

The command returns only one status per gate: match, difference, or
unavailable. Exit 0 means all selected gates match, 1 means a difference,
2 means evidence unavailable (takes precedence over differences).
The input files remain unchanged; no URL is visited, no document content
or author, link labels or target is printed. This is not general document
fidelity, layout, rendered equivalence, edit approval, revision sanitization,
or verification of all OOXML features. Intentional changes to declaration
location may require a different independently approved reference.

Actual python-docx 1.1.2 and 1.2.0 each created six fictional DOCX deliveries:
one matching file, four isolated differing semantics with identical literal
main-document text nodes, and one ambiguous duplicated control plus a
different revision. Each native version accepted the first, rejected the
four single-gate differences, and returned unavailable for the duplicate
even though the revision difference was detected. The four distinct
causes are surfaced without conflating literal text identity.

```sh
python -B -m unittest examples.test_docx_selected_delivery
```

The optional native writer test requires python-docx; the actual combined
receiver runs without it.

## Apply all four gates to a delivery folder

Use the existing shared batch roster machinery, with a distinct schema
for these four selected declarations:

```json
{"schema":"batchreceipt.docx-selected-delivery-batch.v1","jobs":[{"id":"report-A","approved":"A.docx","approved_sha256":"APPROVED_SOURCE_SHA256","file":"delivered-A.docx"}]}
```

```sh
python -S -B -m examples.docx_selected_batch_review --approved approved-dir --stage delivered-dir --plan plan.json --require-plan-sha256 APPROVED_PLAN_SHA256
```

All approved source hashes and semantic self-comparisons must pass before
any candidate is reviewed. The batch result preserves each job's four
gate statuses when available, including a visible difference in one
gate alongside an unavailable other gate. A missing/empty file is a
difference, and unavailable evidence outranks a difference for the
whole selected batch. Limits are shared with the existing single-gate
batch tools: 128 jobs, 128 MiB total source/candidate data, ordinary
settled local files and separate directories, only declared files.

Both native python-docx versions wrote six invented candidate documents:
matching, four isolated selected declaration differences and duplicate
control evidence. Actual batch CLI controls returned 0 for the correct
delivery, 1 for mixed differences/missing/empty, and 2 when one job also
had unavailable evidence. Invalid approved source was refused before
reviewing any candidate. Every input remained byte-identical to its
pre-review state. Existing content-control and bookmark batch fixtures
still pass unchanged.
