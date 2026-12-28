# Identical DOCX paragraph XML can point elsewhere

A document assembly workflow can move a paragraph between packages and keep its visible link label and even exact XML bytes, but its relationship ID is local to the source package.

Native python-docx 1.2.0 created two fictional documents with “Read policy” linking to distinct example.invalid targets. Deep-copying the approved paragraph XML into the other document while leaving its local relationship table unchanged produced a file whose **entire word/document.xml was byte-identical to the approved source**. Both visible labels were identical. The actual python-docx hyperlink reader resolved the copied link to the unrelated target. A separately rebound control resolved to the intended target; a text-only copy discarded the link. This is a deliberately incomplete XML-copy workflow, not a defect claim against python-docx.

The independent standard-library receipt compares selected direct paragraph `w:hyperlink` declarations in the conventional main document, using paragraph/hyperlink ordinals, text labels, external relationship targets, and internal anchor declarations. Relationship IDs themselves may differ if the actual binding is preserved. Missing or ambiguous relationships fail closed. Reports give counts and source digests, not link URLs or labels. It never fetches a URL or alters a document.

```sh
python -S -m examples.docx_hyperlink_receipt approved.docx delivered.docx --require-approved-sha256 <independent-approved-sha256>
```

Exit 0 means selected binding identity matches, 1 means mismatch, 2 means unavailable/invalid. This is not general DOCX fidelity, hyperlink safety, destination availability, bookmark resolution, or field-code/ drawing/ header/footer link validation. Paragraph position is a deliberately literal contract for like-for-like transfers. It does not establish a complete rendered label or exact intra-paragraph placement. A valid independently curated approved document is required. Use trusted settled local inputs only, bounded to 32 MiB compressed, 128 MiB expanded, selected 8 MiB XML and 20,000 links; no sandbox for hostile files.

## Reproduce

```sh
python -m pip install python-docx==1.2.0
PYTHONPATH=examples python -m unittest examples/test_docx_hyperlink_receipt.py -v
```

The native test checks identical document XML, actual reader-resolved incorrect target, valid rebound control and missing link, plus four optimized CLI receipts. A structural test covers internal anchor changes and refuses an unresolved relationship. No private document or network target is accessed.
