# Paragraph text alone does not establish its style binding

[python-docx #1719](https://github.com/python-openxml/python-docx/issues/1719) discusses missing style names and the distinction between latent built-ins and materialized styles. This check compares **explicit document declarations**, not Word's rendered appearance, and does not assert that a missing definition is inherently invalid.

Choose the direct main-body paragraph ordinals (zero-based among direct paragraphs) in an independently approved DOCX and retain its SHA-256. The receipt compares the paragraph text digest, exact explicit style ID (or declared paragraph default when absent), the explicit `basedOn` chain, and canonical selected style-definition XML digests. A missing definition and a wrong style type are distinct terminal states, not guessed fallback styles. Scope is ordinary conventional `word/styles.xml` relationship, simple direct text runs, bounded styles and noncyclic chains. It does not evaluate visual rendering, direct formatting, themes, numbering, latent style resolution, or unrelated styles.

```sh
python -S -B -m examples.docx_style_binding_receipt approved.docx delivered.docx --approved-sha256 APPROVED_SHA256 --paragraph 0 --paragraph 2
python -S -B -m unittest examples.test_docx_style_binding_receipt
```

Exit 0 exact selected declarations match, 1 discrepancy, 2 unavailable. The report identifies text, binding and definition-chain changes separately and describes the selected IDs/digests without exporting the paragraph text. Source files are never modified.

Actual python-docx 1.1.2 and 1.2.0 generated 16 comparisons apiece: explicit binding change, base chain change, selected definition edit, removal, same-text ordinal swap, default definition edit and latent-ID materialization, plus unrelated definition controls. All 14 targeted changes were detected in each version, while both unrelated controls passed; selected text never changed. The latent style example intentionally compares a declaration with no materialized definition against one with a materialized definition, not a claim about Word rendering.

```sh
python -m pip install python-docx==1.2.0
python -B -m examples.docx_style_binding_native
```

[1.1.2 capture](docx-style-binding-112.json), [1.2.0 capture](docx-style-binding-120.json).
