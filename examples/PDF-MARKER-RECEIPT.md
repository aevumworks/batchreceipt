# Same rendered redaction, different retained disclosure channels

Adobe distinguishes [applying redactions](https://helpx.adobe.com/acrobat/desktop/protect-documents/redact-pdfs/redact.html) from [sanitizing hidden content](https://helpx.adobe.com/acrobat/desktop/protect-documents/redact-pdfs/sanitize.html). [PyMuPDF's redaction documentation](https://pymupdf.readthedocs.io/en/latest/classes/page/redaction.html) describes physical text removal with appropriate garbage collection. This original synthetic experiment checks a more specific receiving-side question: can a visibly correct black box conceal a still-present, known marker?

PyMuPDF 1.26.6 creates five fictional PDFs. pypdf 6.21.4 and PyMuPDF independently extract page text; Poppler also extracts text and renders. Every fixture contains unchanged public page text. Three outputs have byte-identical raster output **within each of two independent renderers** (PyMuPDF and Poppler, 72 dpi). Their disclosure channels differ:

| File | Marker detected in page text | Document metadata / attachment | Historical literal and hex bytes | Named marker probe |
| --- | --- | --- | --- | --- |
| Original | yes | yes | n/a | detected |
| Black overlay | yes | yes | n/a | detected |
| Applied page redaction | no | yes | current marker bytes present | detected |
| Applied + remove metadata/attachment; incremental save | no | no | original PDF retained as exact prefix | detected |
| Applied + remove metadata/attachment; full rewrite | no | no | no marker in tested raw channels | not detected |

The incremental control deliberately preserves the original synthetic bytes as a historical revision. Three identical renders therefore cannot establish that selected text, metadata, attachments or earlier file bytes were removed. No actual private data or third-party PDF is used.

## Current hidden document strings can evade raw ASCII and page-text probes

Four additional original PDFs have exactly the same page raster within each native renderer. The clean control has no marker. Three others contain a normal decoded UTF-16 PDF string in a hidden annotation, hidden form field value, or bookmark title, respectively. All four have zero hits in both page-text readers, raw ASCII and contiguous-ASCII-hex probes, metadata, and attachment bytes. Both actual PyMuPDF and pypdf recover the respective decoded strings in their separate annotation, form, and bookmark channels; each of the three is flagged, and the clean control has no marker detected in the selected channels. These are positive controls for ordinary PDF data structures, not comprehensive hidden-data sanitation.

## Local receiving-side use

Create a separate local JSON array of known ASCII marker tokens, each 4–128 characters (letters, digits, dot, underscore or hyphen); keep the file private. Use trusted local PDFs only, not hostile/untrusted PDF parsing:

```sh
python -m pip install pymupdf==1.26.6 pypdf==6.21.4
python -B -m examples.pdf_marker_receipt received.pdf private-markers.json
python -m unittest examples.test_pdf_marker_receipt -v
```

The final test also requires Poppler `pdftoppm` and `pdftotext`; hosted Linux CI explicitly requires it. The CLI does not need Poppler. Exit 1 means at least one exact marker was detected in named channels; 0 means no exact marker was detected in these channels; 2 means evidence unavailable. It emits marker counts by channel, PDF SHA-256 and page count, not values or snippets. Both PDF readers inspect the same bytes. It never modifies inputs. Exact case-sensitive substring or contiguous literal/hex byte matches are scoped probes; attachments are scanned only for literal bytes. Two readers also inspect selected current annotation strings, field strings and bookmark titles separately. These do not exhaust all PDF object properties.

**Not a security certificate:** no OCR, image inspection, exhaustive object/history traversal, decryption, archive decoding of attachments, character-encoding normalization, fragmented hex matching or comprehensive metadata coverage. A compressed historical object or text mapped through a custom font may evade these probes. A negative result is not proof that sensitive content is absent. Use the actual redaction and sanitation procedure, independent approval, and a suitable full security review before distribution. File-size, page and attachment bounds are not an adversarial PDF sandbox. The test does not compare all possible renderers or assert that the full rewrite is universally safe.
