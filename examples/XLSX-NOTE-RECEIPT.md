# Equal cells do not prove that review notes survived

A normal data-only workbook export may preserve every cell value
but remove the human review notes attached to cells. In a native
pandas 2.2.3 to openpyxl 3.1.5 export, all selected cell values
match while both legacy notes disappear. Other native workbook
controls preserve the values and note count but change a note's
author, text or location. These are different delivery contracts,
not a claim that pandas should preserve arbitrary workbook metadata.

```sh
python -B -m examples.xlsx_note_receipt approved.xlsx delivered.xlsx \
  --sheet Report --range A1:C4 --require-approved-sha256 APPROVED_HASH
```

Requires openpyxl 3.1.5. Use an independently approved SHA-256 of
the actual source workbook. The command compares stored plain legacy
note text and author by explicit cell address, returning hashes,
counts and changed cell addresses, not note content or authors.
Exit 0: notes match; 1: missing, added or changed note; 2: unavailable,
unsupported inputs or mismatched pin. Requires at least one approved
legacy note in the selected range. No edits, no workbook formulas
executed, no external link retrieval. Scoped to trusted ordinary
workbooks, 8 MiB file and 64 MiB expanded limits, 20,000 selected
cells. Threaded comments are refused, and rich styling, shape
geometry, display and note visibility are not established.

```sh
PYTHONPATH=examples python -B -m unittest test_xlsx_note_receipt -v
```

The mandatory native CI test checks an actual openpyxl roundtrip,
plain author/text/position changes, actual pandas value-preserving
export, wrong source pin, missing sheet, empty approved range and
unsupported threaded-comment input. The original bytes remain intact.
