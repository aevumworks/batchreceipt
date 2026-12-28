# Same slides, different slideshow sequence

A delivery can preserve every raw slide XML part and still present
slides in the wrong order. In a real python-pptx 1.0.2 experiment, a
three-slide fictional deck is reordered by moving the first element
of the presentation's slide-ID list to the end, then saved by the
library. It opens as Second, Third, First with native python-pptx, while
all three individual slide XML byte strings remain identical. A
separate fixture hides the second slide by setting the slide root's
show attribute and saving through the same library. No renderer or
actual presentation is necessary for this test of declarations.

```sh
python -S -B examples/pptx_slide_sequence_receipt.py approved.pptx received.pptx --require-approved-sha256 HEX
```

Pass a separately approved SHA-256 of the original deck. This narrow
read-only receipt resolves the ordered slide IDs through the
presentation relationships, then checks each referenced slide's
declared slideshow visibility and raw XML byte digest. It reports
ordinal differences and slide counts without exposing slide text.
Changes in raw XML serialization are intentionally reported even when
a renderer might produce identical pixels. It supports bounded
transitional OOXML packages with ordinary internal slide targets.
Missing, ambiguous or unsupported slide relationships and duplicate
identities fail closed. No macros or external links are executed.

Exit 0 means the declared sequence, visibility and referenced slide XML
bytes match; exit 1 means a difference; exit 2 means evidence was
unavailable or invalid. This is designed for revisions that preserve
slide identities, not comparing independently recreated decks. It
does not prove visual identity, notes, animation timing, text
accessibility or dependent image/font/media assets.

Native replay (three tests, actual library + six synthetic order permutations and malformed controls):

```sh
python -m pip install python-pptx==1.0.2
python -B -m unittest discover -s examples -p test_pptx_slide_sequence_receipt.py -v
```
