# Check four selected Word document declarations in one command

A document with identical literal text can still change the actual hyperlink
target, lose the target of an internal bookmark, flatten an editable
content control, or replace a tracked revision's payload. Use the combined
read-only gate for a like-for-like delivery that must retain these selected
declarations. It reuses four independently tested receipts:

- [Hyperlink declarations](DOCX-HYPERLINK-RECEIPT.md), selected ordered main-document locations and relationship bindings.
- [Bookmark navigation](DOCX-BOOKMARK-RECEIPT.md), named ranges and resolved internal links.
- [Content controls](DOCX-CONTENT-CONTROL-RECEIPT.md), supported inline text controls.
- [Revision history](DOCX-REVISION-RECEIPT.md), selected ordered revision markers in conventional story parts.

```sh
python -S -B -m examples.docx_selected_delivery approved.docx delivered.docx --require-approved-sha256 APPROVED_SHA256
```

The command returns only one status per gate: match, difference, or
unavailable. Exit 0 means all selected gates match, 1 means a difference,
2 means evidence unavailable (takes precedence over differences).
The input files remain unchanged; no URL is visited, no document content
or author, link labels or target is printed. This is not general document
fidelity, layout, rendered equivalence, edit approval, revision sanitization,
or verification of all OOXML features. Intentional changes to declaration
location may require a different independently approved reference.

Actual python-docx 1.1.2 and 1.2.0 each created six fictional DOCX deliveries:
one matching file, four isolated differing semantics with identical literal
main-document text nodes, and one ambiguous duplicated control plus a
different revision. Each native version accepted the first, rejected the
four single-gate differences, and returned unavailable for the duplicate
even though the revision difference was detected. The four distinct
causes are surfaced without conflating literal text identity.

```sh
python -B -m unittest examples.test_docx_selected_delivery
```

The optional native writer test requires python-docx; the actual combined
receiver runs without it.
