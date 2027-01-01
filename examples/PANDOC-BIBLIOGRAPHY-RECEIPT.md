# DOCX bibliography separator identity

A reference list can contain every correct citation label and title while
still introducing a redundant space before an alignment tab.
Motivation: [Pandoc #12303](https://github.com/jgm/pandoc/issues/12303).

Local synthetic CSL styles with `second-field-align` flush and margin,
labels `[n]` and `n.`, and 1, 3 or 12 references per case produce 12 actual
DOCX files per Pandoc build (3.9 and official checksum-pinned 3.15). Every
one of the 64 entries per build contains an extra space before the tab.
The corresponding plain-text native outputs all preserve one intended
space, so removing separators indiscriminately from source data would be
incorrect. There were 24 actual DOCX exports and 24 plain-text controls,
128 redundant-space bibliography entries. No real bibliography, external
resources, Word viewer or pixel alignment measurement was used.

## Verify the actual document structure

Independently approve an ordered list of literal labels and bodies:

```json
[{"label":"[1]","body":"Local fixture title 01"}]
```

```sh
python -S -B -m examples.pandoc_bibliography_receipt plan.json delivered.docx --plan-sha256 APPROVED_SHA256
```

The bounded, read-only receipt reads `word/document.xml` directly, extracts
paragraphs with explicit `Bibliography` style, and compares the projected
text in order. Both literal tab text and an explicit `w:tab` node count as
one tab; a redundant preceding space is reported separately from other
content changes. Exit 0 exact, 1 different, 2 unavailable. This is a
specific text-separator contract, not a full DOCX schema, style, citation
metadata or visual-layout check. It does not modify the file.

```sh
python -S -B -m unittest examples.test_pandoc_bibliography_receipt
python -S -B -m examples.pandoc_bibliography_native /path/to/pandoc
```

The native replay uses `--sandbox` on temporary invented CSL, BibTeX and
Markdown input. The captured local observations are byte-pinned.

The replay also invokes the actual file CLI three times per DOCX:
native rejected (exit 1), a synthetic positive control with only the
redundant space runs removed accepted (exit 0), and an incorrect plan
digest unavailable (exit 2). All 72 file CLI controls pass and the
receipt leaves both input documents' bytes unchanged.
