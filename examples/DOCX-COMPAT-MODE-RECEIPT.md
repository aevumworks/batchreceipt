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
