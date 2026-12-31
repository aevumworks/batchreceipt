# Preserve selected inline Word content controls

Motivated by [python-docx #1663](https://github.com/python-openxml/python-docx/issues/1663).
The visible text of a document does not establish that a reusable editable
control is still present. A Word table merge can lose a paragraph with
only a nested text control, even though merging returns normally.

We create fictional horizontal and vertical tables, with one control in
either cell, and three paragraph shapes (only nested text, direct run, or
earlier paragraph). Each native merge is compared with its independently
approved pre-merge control roster; a separate control run adds direct
whitespace before the merge. On each of python-docx 1.1.2 and 1.2.0, 5 of
12 native merges lose the control; all 12 direct-whitespace controls
retain the selected fields. Whitespace is a changed document and the
control experiment is not a general repair or approval to change files.

The standard-library receipt uses exact literal control ID, tag, alias and
text, and reports counts without disclosing those values. It compares
the selected control roster, not paragraph layout, rendering, control
position, formatting, binding to external custom XML, nested controls,
headers, footers or other control types. Use independently approved
trusted files only. Missing controls, remapped IDs, changed labels or
changed text are differences; unsupported or ambiguous declarations are
unavailable. An ordinary run with identical visible text is not a match
when the selected control is absent.

```sh
python -S -B -m examples.docx_content_control_receipt approved.docx delivered.docx --require-approved-sha256 APPROVED_DIGEST
python -S -B -m unittest examples.test_docx_content_control_receipt
```

Exit 0 matches, 1 differs, 2 evidence unavailable. The native fixture is
regenerated using `python -B -m examples.docx_content_control_replay`.

## Apply to a whole delivery folder

Try `python -S -B -m examples.try_docx_content_control_batch`. Three real
offline CLI invocations review two independently approved templates and
their delivered files. Matching text without its control, a wrong template,
a missing file and an empty file are detected; duplicate IDs make evidence
unavailable even when another job is already different. Inputs are unchanged.

For settled own files, use a separate approved/source directory and destination
directory, a pinned JSON roster, and independently retained approval hashes:

```json
{"schema":"batchreceipt.docx-content-control-batch.v1","jobs":[{"id":"form-A","approved":"A.docx","approved_sha256":"<approved-file-digest>","file":"delivered-A.docx"}]}
```

```sh
python -S -B -m examples.docx_content_control_batch_review --approved approved-dir --stage delivered-dir --plan plan.json --require-plan-sha256 APPROVED_PLAN_DIGEST
```

All source file hashes and supported control declarations are checked before
any output review. This checks only listed outputs, not unlisted files.
Limits: 128 jobs, 128 MiB total source and candidate bytes; ordinary settled
local input paths only. A missing or empty file is a difference; unavailable
evidence takes precedence. The same batch runner backs the existing bookmark
receipt; its schema and output remain unchanged.

A separate native batch replay also writes the 24 real merge outputs per
version to individual files, then checks each job against its own approved
source. Each version agrees with the earlier 19 matches / 5 differences;
no original or delivered file is changed.
