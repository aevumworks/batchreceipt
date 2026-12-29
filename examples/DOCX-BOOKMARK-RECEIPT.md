# Word table merging may leave a link pointing at nothing

[python-docx issue #1665](https://github.com/python-openxml/python-docx/issues/1665)
reports lost cell-level bookmarks. An independent fictional fixture on
python-docx 1.2.0 confirms the relevant delivery boundary: horizontal
merge keeps every literal text node and the main-document hyperlink
declaration, but deletes the referenced cell-level bookmark start/end.
A paragraph-level bookmark survives the same merge. The earlier
hyperlink-binding receipt accepts both because the anchor text is unchanged.

This new receipt compares main-document named bookmark ranges (literal
concatenated w:t text digest) and ordered direct internal w:hyperlink
labels, anchors and resolved range digests. It rejects a broken approved
anchor, ambiguous bookmark names/IDs and unpaired markers. The user-facing
result never emits the original text or bookmark names. It does not
follow URLs, alter files, resolve field codes, visit rendered destinations,
or certify document fidelity. Identical text ranges at different locations
are intentionally not distinguished, nor are columns, layout, whitespace
outside w:t, tracked visibility, or other story parts. Trusted settled
inputs only; the same package and XML size bounds as the hyperlink receipt
apply, plus bounded marker/range work.

```sh
python -S -m examples.docx_bookmark_receipt approved.docx merged.docx --require-approved-sha256 <approved-sha256>
python -m pip install python-docx==1.2.0
python -B -m unittest examples.test_docx_bookmark_receipt -v
```

Exit 0 means selected declarations and text ranges match, 1 means mismatch,
2 means unsupported/malformed evidence. This is an independent receiver
check, not an upstream patch.
