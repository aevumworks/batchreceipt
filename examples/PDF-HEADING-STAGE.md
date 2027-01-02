# Accept a page-roster before publishing PDF text

PDF extraction often returns success while joining distinct lines or
inserting blank lines. The [native line study](PDF-HEADING-RECEIPT.md)
tests two pypdf releases. This tool turns the result into an opt-in
file-delivery gate for source PDFs with independently approved page/line
rosters. It does not infer reading order or promise a general OCR solution.

A four-page synthetic source contains distinct heading and body labels.
Both pypdf 6.21.4 and 7.4.2 produced identical accepted JSON bytes with
explicit compact layout. Plain and default layout failed at different
pages; reversed page roster, swapped approved lines, wrong source digest,
and an existing destination were refused. Source and previous output
were preserved.

[Source PDF](pdf-heading-demo/source.pdf), [approved plan](pdf-heading-demo/approved.json),
[accepted JSON](pdf-heading-demo/delivered.json).

```sh
python -m pip install pypdf==7.4.2
python -m examples.pdf_heading_stage examples/pdf-heading-demo/source.pdf examples/pdf-heading-demo/approved.json new.json --plan-sha256 PLAN_SHA
```

Replace PLAN_SHA with the independently approved plan's SHA-256, shown
below for the demo. The entire source is hashed, the physical page roster
must be complete and ordered, and line comparison precedes publication.
The output contains source/plan digests and each page's lines.
An exclusive hardlink from a verified temporary file publishes the output
only on filesystems supporting hardlinks. Existing destinations are never
replaced. This is not a crash-durability or untrusted-PDF sandbox guarantee;
operate on trusted, modest documents and do not infer visual accuracy.

Demo plan SHA-256: `14a2b5c0995be5ff4c61335d92811627f6a9d131c05dc356346b6c153e504881`.

## Checkout identity regression

Initial Windows CI detected a changed source PDF hash. A real clean Git
checkout with `core.autocrlf=true` reproduced the exact Windows-observed
SHA-256; it also changed both pinned JSON files. The repository now treats
PDFs as binary and both demo JSON files as byte-sensitive. A repeat
checkout of all three tracked PDFs and two pinned JSON files under
`true`, `false`, and `input` preserved all 15 file/mode pairs.

Run `python examples/pdf_checkout_pin.py` at the root of a trusted clean
repository clone. It compares Git index blobs with temporary checkout
bytes; it does not change the repository's Git configuration.
