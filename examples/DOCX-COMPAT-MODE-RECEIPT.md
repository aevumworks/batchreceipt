# Word compatibility mode is a separate delivery declaration

[python-docx #1634](https://github.com/python-openxml/python-docx/issues/1634)
reports that a newly created default document declares Word compatibility
mode 14 rather than 15. In actual python-docx 1.1.2 and 1.2.0, five
independent invented document variants were created and resaved. Each
version produced the following actual stored settings:

| Source variant | Initial file | Resaved file |
| --- | --- | --- |
| Default | 14 | 14 |
| Explicit 14 | 14 | 14 |
| Explicit 15 | 15 | 15 |
| No settings relationship | absent | absent |
| No settings, then accessing settings API | 14 | 14 |

The explicit-15 control preserves that declaration. The fallback
settings API materializes 14 in these versions. These are actual
DOCX ZIP/XML observations, not a Word UI, rendering, feature or
layout compatibility test. Do not change a document's compatibility
mode without an independently approved requirement.

```sh
python -S -B -m examples.docx_compat_mode_receipt delivery.docx --required-mode 15
python -S -B -m unittest examples.test_docx_compat_mode_receipt
```

The read-only receipt requires the ordinary main document and internal
settings relationship, checks one explicit compatibilityMode declaration
with the Word namespace/URI and requested 14/15 value. Missing, orphaned
or duplicate declarations cannot silently pass. Exit 0 matches, 1 differs
or settings relationship absent, 2 invalid/unavailable. It neither
rewrites the document nor assumes any implication for visual layout.

Native replay: `python -B -m examples.docx_compat_mode_native`.
[1.1.2](docx-compat-112.json) · [1.2.0](docx-compat-120.json).

## Batch handoff

When approved source documents already declare the required mode,
`examples.docx_compat_mode_batch` checks each delivered document against
its corresponding pinned source, rather than selecting one default
mode for the entire batch. Follow the existing [DOCX batch roster
format](DOCX-BOOKMARK-RECEIPT.md) with schema
`batchreceipt.docx-compat-mode-batch.v1`. An approved source must have
one supported explicit declaration. A mismatched source hash invalidates
the plan. Missing/different delivery is exit 1; unavailable is exit 2.
Other document content and rendered layout are outside this receipt.

```sh
python -S -B -m examples.docx_compat_mode_batch --approved approved --stage delivery --plan plan.json --require-plan-sha256 SHA256
python -S -B -m unittest examples.test_docx_compat_mode_batch
python -B -m examples.docx_compat_mode_batch_native
```

The native replay uses invented, independently created mode-14 and
mode-15 DOCX files, exchanges their delivery declarations, removes a
delivery, introduces an unreadable file and changes one pinned source.
Both modes must match per file; equal file counts do not imply success.
