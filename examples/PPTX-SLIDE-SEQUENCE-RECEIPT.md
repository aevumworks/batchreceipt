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


## Preserve speaker notes as a separate delivery condition

Add `--require-notes` to the same command when speaker notes are part
of the approved delivery. A native python-pptx writer can change or
remove notes while preserving every slide XML part, order and
visibility. The original slide-only receipt then matches. The stricter
option checks the raw XML bytes of the notes part actually referenced by
each slide and requires its reciprocal slide relationship to point
back to that same slide. Known absence is distinct from a notes part
with empty text. It never displays note text.

The controlled replay also swaps two notes relationships without
changing either slide XML or notes XML; native python-pptx reads the
other slide's notes. A missing reciprocal binding is refused. If both
directions are swapped consistently, the structure is admitted but
the changed per-slide notes digest is rejected. The receipt does not
validate presentation rendering, notes master styles, referenced notes
images or media. Use this only for stable slide identities and raw
revision-byte comparison, not semantic equivalent notes.

```sh
python -B -m unittest discover -s examples -p 'test_pptx*receipt.py' -v
```


## Preserve relationship-backed navigation

A native python-pptx 1.0.2 save can redirect a shape to another slide,
or change a text-run's external hyperlink destination, **without
changing any raw slide XML**. Both the slide-order and speaker-notes
checks therefore pass. The changed destinations are in the slide
relationship parts. The native reader confirms the new destination in
both cases.

```sh
python -S -B examples/pptx_slide_sequence_receipt.py approved.pptx received.pptx --require-approved-sha256 HEX --require-notes --require-links
```

The optional link check examines relationship-backed drawing click and
mouse-over hyperlink references. Internal slide targets are resolved
to stable presentation slide IDs, while external targets are compared
as exact strings represented by hashes; no URL is opened or disclosed.
Unknown relationship types, missing references or internal targets
outside the listed presentation are refused. Literal actions such as
next-slide remain covered by the raw slide XML check, not simulated.
The command does not verify external reachability, animation, image
assets, link behavior on a specific presentation viewer or semantic
equivalence. For the fictional replay all external links use the
nonresolving `example.invalid` domain.

Seven native/structural tests now cover order, visibility, notes,
reciprocal notes binding, slide/external hyperlinks and malformed
relationships.


## Try before using customer documents

```sh
python -S -B -m examples.try_pptx_review
```

Sixteen actual CLI decisions against independently declared synthetic
package fixtures. The minimal XML packages are deliberately **not**
full renderable office files. They exercise the parser and verify
that note/link-only changes pass the slide-only gate but fail their
selected independent gates, order and visibility changes are caught,
equivalent internal target spelling is accepted, and broken
relationship evidence or wrong approval hashes are refused. The trial
creates and cleans only temporary files, verifies its inputs remain
unchanged and has no dependency on python-pptx or office software.
The actual Office-format writer controls above remain separately
required in hosted CI.

## Notes-master registration (separate declaration check)

```sh
python -S -B -m examples.pptx_notes_master_review deck.pptx
```

A distinct reader reported a Keynote import failure on a python-pptx
1.0.2 deck in [upstream PR #1128](https://github.com/scanny/python-pptx/pull/1128).
In our independently generated three-slide deck with notes, python-pptx
1.0.2 creates the notes-master part and relationship but not the
presentation-level `notesMasterIdLst` registration. Adding only that
registration changes just `ppt/presentation.xml`; the existing
slide/notes/link receipt passes, and python-pptx reads all three notes
in both versions. This check separates the declarations without
modifying either package.

Exit 0: absent with no referenced notes/master relationship, or an
explicit single internal master registered and referenced by each
notes page. Exit 1: missing registration despite notes or a master
relationship. Exit 2: unsupported/malformed relationships or evidence.
The output reports the package and registered master hashes, not note
text. It does not render, repair, validate every OOXML dependency or
establish Keynote compatibility. Keynote was not run here.

## Delivery across formats: hidden-slide export policy

The same approved PPTX can produce different valid PDF outputs. In a
real local LibreOfficeDev 26.8.0.0.alpha0 conversion, a python-pptx
1.0.2 deck with three slides (One, Two, Three) and the middle slide
hidden produced two pages by default (One, Three). With
`ExportHiddenSlides=true`, the same unchanged PPTX produced three pages
(One, Two, Three). Both conversions succeeded. Choose an explicit
policy before accepting an export:

```sh
python -B -m examples.pptx_pdf_delivery_receipt approved.pptx delivered.pdf plan.json --require-plan-sha256 PLAN_SHA256
```

Example plan (replace the source SHA with the approved PPTX digest and
use an independently approved unique exact text line per slide,
including hidden slides):

```json
{"source_sha256":"APPROVED_PPTX_SHA256","policy":"visible","anchors":[{"slide_id":"256","anchor":"One"},{"slide_id":"257","anchor":"Two"},{"slide_id":"258","anchor":"Three"}]}
```

The source's ordered slide IDs and visibility are resolved using the
existing slide parser. The policy is explicitly `visible` or `all`.
PyMuPDF 1.26.6 compares actual PDF physical page order and exact
whole-line anchors; extra, repeated, absent or misplaced approved
anchors fail. The CLI reports only ordinal differences, policy, counts
and digests, not label text. Exit 0 matched, 1 differed, 2 evidence
unavailable. The actual LibreOffice output matched only its designated
policy (two matches and two mismatches). Hosted tests separately
exercise native python-pptx and PyMuPDF-generated PDFs with selected
pages, extra/omitted pages and reversed order. The native exporter is
not required by those tests.

This is a bounded text-anchor receipt for revision delivery, not OCR,
image comparison, verification of every slide element or proof of
PowerPoint behavior. Source anchors are separately approved and not
inferred from the delivered document. It does not open presentation
links, run macros, create or edit the source or PDF.
