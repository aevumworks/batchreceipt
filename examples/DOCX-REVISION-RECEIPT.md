# Word revisions are not the same as ordinary paragraph text

Three invented files written by python-docx 1.2.0: a clean paragraph,
the same paragraph with a tracked deletion containing DRAFT-A, and
one containing DRAFT-B. The library's ordinary paragraph text is
"Approved statement" for all three. Actual LibreOfficeDev
26.8.0.0.alpha0 default Writer PDF export of these fixtures succeeded
and the native PDF text reader observed the additional deleted text
in the two revision-bearing outputs. This was the observed export
configuration, not a claim that all viewers/export options display
tracked deletions.

```sh
python -S -B -m examples.docx_revision_receipt approved.docx delivered.docx --require-approved-sha256 APPROVED_SHA256
python -m pip install python-docx==1.2.0
python -B -m unittest discover -s examples -p test_docx_revision_receipt.py -v
```

The dependency-free narrow gate checks ordered selected revision marker
identities in the standard main body, header/footer, footnote and
endnote parts. It compares exact parsed XML element digests internally,
but emits only selected counts and the number of changed story parts,
never revision payloads or authors. The independent reference hash is
required. Clean versus revision-bearing files differ; different deleted
payloads also differ with equal revision counts. A native header deletion
is a separate detected control. This is a fixture/selected-declaration
receipt: it does not discover all arbitrary OOXML parts or extension
markers, evaluate comments, styles, macros, hidden text, embedded objects,
metadata or external relationships, accept/reject changes, or sanitize.
A matching receipt is **not** certification that the document is free
of sensitive content. Exit 0 matches, 1 differs, 2 unavailable. The
trusted source and delivery are never modified. The optional native
writer test is required by hosted CI; the particular LibreOffice
conversion was tested locally, not required in CI.
