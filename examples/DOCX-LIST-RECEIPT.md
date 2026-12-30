# Equal Word paragraph text does not prove equal list membership

A document-delivery check that looks only at literal paragraph text cannot
tell whether a copied list continues a previous list, restarts, or loses
its numbering declaration. Numbering IDs are local to the package: comparing
their integers across documents also rejects valid equivalent renumbering.

Review selected direct main-body paragraphs from an independently approved
DOCX, using Python 3.10+ and no installed packages:

```sh
python -S -B -m examples.docx_list_receipt approved.docx delivered.docx --paragraph 0 --paragraph 1 --paragraph 2 --paragraph 3 --require-approved-sha256 APPROVED_SHA256
```

The receipt compares literal direct-run text, the partition of selected
paragraphs by explicit list instance (normalized by first selected
occurrence), and each resolved level's format, start and label template.
It reports changed paragraph positions and field names, not text. Exit 0
means the selected declarations agree, 1 means they differ, and 2 means
the selected evidence is unavailable or outside scope.

## Native reproduction

The replay makes actual DOCX files using python-docx 1.2.0. The approved
file has four paragraphs split into two separate explicit decimal list
instances. All seven files contain identical literal paragraph text when
read back using python-docx.

| Variant | Receipt |
| --- | --- |
| Same declarations | match |
| Equivalent list IDs changed | match |
| Two list instances merged | mismatch |
| First list split into distinct instances | mismatch |
| Second list bound to a bullet definition | mismatch |
| Definition starts at 3 instead of 1 | mismatch |
| Plain text reconstruction drops list declarations | mismatch |

These are controlled writer fixtures; not a claim that a particular
library's default paragraph-copy routine produces every variant.

```sh
python -m pip install python-docx==1.2.0
python -B -m examples.docx_list_replay
python -B -m unittest examples.test_docx_list_receipt
```

[Recorded observations](docx-list-observed.json) are compared against fresh
native writer output in CI. The checker itself uses only the standard library.

## Boundaries

The checker supports selected direct-body paragraphs with literal runs and
explicit level-0 list IDs pointing to a single-level conventional internal
numbering part; it rejects overrides, style-linked definitions, multilevel
lists, and unresolved or ambiguous declarations. It does not compute
effective inherited numbering, exact rendered labels, indentation, fonts,
or numbering changes caused by unselected paragraphs. No rendering or
accessibility certification is implied. Review all related paragraphs
when list grouping matters.
