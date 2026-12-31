# Inspect nested anchors in EPUB delivery

Having the right number of links and notes is not sufficient for valid
document navigation. HTML forbids an anchor inside another anchor. A
converter can emit well-formed XML that still contains invalid nesting.

This narrow offline check inspects every literal `.xhtml` member of a
trusted local EPUB (not merely the first chapter).

```sh
python -S -B -m examples.epub_anchor_nesting book.epub
```

Exit 0 means no nested XHTML anchors were found within the stated scope;
1 means at least one was found; 2 means the evidence is unavailable.
The receipt lists each inspected member and counts anchors nested within
any XHTML anchor, including through inline containers. It does not
extract, modify, or render files, fetch links, resolve the EPUB package
manifest/spine, validate target identities or replace EPUBCheck. The
supported profile is UTF-8 XHTML, no external or internal DTD
declarations, and bounded ZIP/member sizes. HTML file extensions outside
that profile are refused rather than silently excluded.

## Native experiment

Inspired by [Pandoc issue #12317](https://github.com/jgm/pandoc/issues/12317).
System Pandoc 3.1.11.1 and the official checksum-verified Pandoc 3.15
each wrote 24 actual fictional EPUBs covering inline and reference
footnotes, fragment and external links, and one to three notes.
The 12 notes residing inside source links yielded 24 nested anchors per
version; all 12 source placements after their links yielded none.
The latter is a source-layout control, not an automatic repair.

```sh
python -S -B -m examples.epub_anchor_replay --pandoc pandoc
python -S -B -m unittest examples.test_epub_anchor_nesting
```

[3.1.11.1 observations](epub-anchors-3111.json) ·
[3.15 observations](epub-anchors-315.json).
