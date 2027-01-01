# Ordinary DOTX template package → DOCX document

Renaming a .dotx file does not change its internal Office package kind.
Python-docx expects the document main-part content type, not the template
main-part type. The ordinary macro-free package adapter performs one
explicit content-type change and verifies every other uncompressed member
byte against the independently approved input.

```sh
python -S -B -m examples.docx_template_kind convert template.dotx fresh.docx --source-sha256 APPROVED_TEMPLATE_SHA256
python -S -B -m examples.docx_template_kind review template.dotx fresh.docx --source-sha256 APPROVED_TEMPLATE_SHA256
```

It creates a new exclusive output file; the source and any existing output
are untouched. Reopening verifies the exact selected transformation.
The source SHA-256 must be approved separately. Exit 0 = exact expected
package; 1 = difference; 2 = invalid/unavailable/unsupported evidence.
After an I/O failure an incomplete new output must not be used.

The supported subset is ordinary ZIP-based Word packages with a single
standard main document part, no external relationships, macro declarations,
VBA projects, embedded objects, ActiveX or signatures. This is deliberately
not an Office sanitizer or a full Word 'New from template' implementation:
it does not execute macros, evaluate fields, remove template links,
instantiate variables, guarantee rendering or preserve ZIP-container bytes.
Do not use untrusted document content.

## Actual native evidence

Six invented text/header/table variants were tested on python-docx 1.1.2 and
1.2.0. All 12 templates and all 12 renamed-only copies were refused by the
native library. All 12 converted packages opened, matched selected text
and table counts, preserved the source digest, and passed the independent
package-member byte receipt. We have not tested Microsoft Word rendering.
The conversion is reproducible for this declared subset.

```sh
python -S -B -m unittest examples.test_docx_template_kind
python -B -m examples.docx_template_kind_native
```
