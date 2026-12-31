# PDF embedded attachment delivery

A PDF page can look unchanged even if an embedded file update failed.
[PyMuPDF issue #5398](https://github.com/pymupdf/PyMuPDF/issues/5398)
reports errors when new attachment content is passed.

Nine actual tiny synthetic PDF writes with PyMuPDF 1.26.6, read back
independently by pypdf 6.21.4:

- Nonempty bytes, bytearray, BytesIO and empty BytesIO updates raised
  AttributeError and preserved the old payload.
- Empty bytes and empty bytearray updates returned normally, but the
  old payload remained.
- Metadata-only update returned normally and did not change payload
  (expected for that operation; it is a negative delivery control).
- Two freshly generated PDFs with the explicitly desired nonempty or
  empty content passed. Every file also retained a second named
  attachment unchanged.

The checker compares actual saved named payload content with the
independently approved roster (logical embedded-file names, not
filename aliases). Exact sizes and SHA-256 values are checked;
missing/extra entries and changed bytes are separate. An approval
can explicitly require an empty file (SHA-256 of zero bytes).

```sh
python -m pip install pypdf==6.21.4
python -B -m examples.pdf_attachment_delivery delivered.pdf plan.json --require-plan-sha256 APPROVED_PLAN_SHA256
# Actual native replay uses both PDF libraries:
python -m pip install pymupdf==1.26.6 pypdf==6.21.4
python -B -m unittest examples.test_pdf_attachment_delivery
```

The plan is a JSON object mapping each expected embedded-file name
to `{"bytes": N, "sha256": "approved hex digest"}`. Approval is
independent from the observed PDF. Exit 0 matches, 1 differs, 2
unavailable. Local trusted inputs only; no writes, extracting to
disk, execution, security scanning, redaction verification or full
PDF validation. Page geometry and attachment metadata are outside
this scope.
