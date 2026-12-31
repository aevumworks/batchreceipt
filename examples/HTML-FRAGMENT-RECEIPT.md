# Verify internal links in archived HTML and converted documents

A successful HTML export may visibly retain its sections and link
labels while breaking the links between them. With actual Pandoc
3.1.11.1, applying an ID prefix rewrites generated Markdown links,
but a raw HTML fragment link in the same document can remain
unprefixed. Independently verify the delivered connections.

## Try the recorded native examples, without installing Pandoc

```sh
python -S -B -m examples.html_fragment_replay --captured examples/html-fragment-observed.json --require-capture-sha256 256e4cfa28627065b42055011d61a2fc5e05f604e3ff6566a40bad7417452c96
```

The pinned artifact includes twelve real native Pandoc HTML outputs,
approved ordered link plans and actual CLI results. Four match,
six differ and two are deliberately unavailable (invalid percent
escape or approval mismatch). Tests demonstrate raw-link prefix
loss, duplicate IDs, a link to the wrong existing target, changed
target text, case mismatch and an omitted link. UTF-8 encoded
Chinese, spaces in IDs, and corrected raw links pass.

## Verify a trusted local static HTML file

Provide an independent manifest of the ordered same-document link
labels, decoded literal target IDs, and normalized expected target
text (source contract, not regenerated from delivered HTML):

```json
[{"label":"raw HTML","target":"copy-target","target_text":"Section"}]
```

```sh
python -S -B -m examples.html_fragment_receipt approved.json delivered.html --require-approved-sha256 APPROVED_FILE_SHA256
```

Every expected fragment must resolve to exactly one matching ID,
and that ID's descendant text must match the approved text. The
link label and target are checked separately, so an incorrect
existing target is not a passing link. The ordered roster prevents
omitting a link from silently passing. Whitespace in descendant
text is collapsed; fragment targets are literal after strict
UTF-8 percent decoding, with no case or Unicode normalization.

The checker uses the Python standard library and no network.
Exit 0 = all match, 1 = difference, 2 = unsupported/unavailable.
Scope: trusted static balanced HTML5-style markup, standard void
elements, <a href="#id"> and element id only. External links,
legacy named anchors, dynamic scripts, <base>, text fragments,
CSS/visibility, browser HTML error recovery, and actual navigation
are not being verified. This is a narrow static connection receipt,
not a complete HTML5 parser or an archive crawler. Files are read-only.

## Repeat native generation (optional)

With the tested Pandoc version installed:

```sh
python -B -m examples.html_fragment_replay
python -S -B -m unittest examples.test_html_fragment_receipt
```

Actual captured HTML is retained in the pinned fixture. CI replays it
without Pandoc, not claiming a new native Pandoc run. All input
documents are original synthetic examples, no external site was used.
