# Dublin Core metadata acceptance

Legacy PDFs can contain Dublin Core attributes while newer XMP uses RDF
containers. A successful setter does not prove the old attribute is removed.
This read-only receipt lists the XML-decoded attribute and canonical
Alt/Seq/Bag declarations separately for title, creator, subject and date,
including description order, language and about labels. Multiple
representations for a property are flagged; no automatic preference,
normalization or document rewrite is applied. It is not a general RDF or
PDF validator. DTDs/entities and unsupported layouts are refused.

For an explicitly selected PDF, extract its raw metadata stream with pypdf
without requiring the convenience XMP getters:

```python
from pypdf import PdfReader
from examples.pdf_xmp_dc_receipt import inspect_packet
reader=PdfReader("selected.pdf")
raw=reader.trailer["/Root"]["/Metadata"].get_data()
print(inspect_packet(raw))
```

For an existing UTF-8 XMP packet and independently approved JSON roster:
```sh
python -S -B -m examples.pdf_xmp_dc_receipt packet.xml expected.json --require-approved-sha256 APPROVED_SHA256
```
Exit 0 exact declared projection match; 1 different; 2 unavailable. This does
not claim the original XML lexical bytes match.

[pypdf issue #4768](https://github.com/py-pdf/pypdf/issues/4768) motivates
the experiment; the reporter plans the upstream fix, so this is independent
acceptance tooling. Each of versions 6.21.4 and 7.4.2 executes 36 synthetic
PDF cases: four properties × attribute/canonical/both layouts × read/update/
clear. Eight legacy reads raise AttributeError; 16 legacy setters return
without error but leave a stale representation. Twelve canonical controls
meet the approved projection. The receipt detects properties that have not
been replaced or cleared after reading the actual saved PDF. No private
document or external service is used.
