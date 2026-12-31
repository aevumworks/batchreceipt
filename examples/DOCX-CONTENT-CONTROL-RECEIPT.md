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
