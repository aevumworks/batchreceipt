# Recover a misplaced ODT list start without editing the source

Use this **only** when the [read-only ODT receipt](ODT-LIST-START-RECEIPT.md)
identifies start-value attributes on the list container and the independently
approved starts are known. The tool moves an approved literal attribute to
its first list item; it won't choose a number from context or modify a
different start/count discrepancy.

```sh
python -S -B examples/odt_list_start_repair.py approved.json source.odt repaired.odt \
  --approved-sha256 APPROVED_PLAN_DIGEST --source-sha256 SOURCE_DIGEST
```

The plan is the ordered array of positive `start` and `items` counts.
The source and plan must match the supplied independent hashes.
The tool checks the existing narrow ODF 1.3 decimal-list profile, confirms
the misplaced declaration matches the plan, then uses Expat XML byte offsets
and exact UTF-8 Pandoc tag spellings to move only that attribute.
It independently reopens the proposed ZIP and requires the existing
receipt to accept it before creating the exclusive output. Other ZIP member
content bytes remain unchanged (not compression bytes or the ZIP container
hash); already-correct documents are copied byte-for-byte.

Exit 0 yields the new file's SHA-256 and changed-list count; exit 2 means
unavailable or refused evidence, existing destination, or an I/O failure.
A failed physical write may leave a partial new file; never use that as a
verified delivery. The source is not rewritten. No overwrite, no signed
or encrypted packages, no nested or continuing lists, no mid-list restarts
or conflicting first-item declarations, no generalized ODF repair or
rendering/layout guarantee. Archive and XML reads are bounded.

## Actual end-to-end results

[Native file records](odt-list-start-repair-observed.json): 12 ODT exports
from two real Pandoc versions, each passed through the repair CLI.
Seven misplaced attributes in five 3.15 documents were corrected.
Seven already-correct inputs were byte-identical copies. All 12 output
files passed the separate list receipt and official OASIS ODF 1.3
content.xml Relax NG validation; unrelated XML bytes and other member bytes
matched. All original files were unchanged. These tests do not measure
LibreOffice display behavior.

```sh
python -B -m unittest examples.test_odt_list_start_repair -v
python examples/odt_list_start_repair_native.py /path/to/pandoc-3.1 /path/to/pandoc-3.15 /path/to/OpenDocument-v1.3-schema.rng
```

The native replay needs lxml, the actual Pandoc executables and the same
fixed official ODF schema linked in the original receipt; the repair CLI
itself is standard-library-only.
