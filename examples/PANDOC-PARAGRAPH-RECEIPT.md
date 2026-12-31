# Paragraph identity after a plain-text conversion

Flattened text can be correct while an empty marker changes the paragraph
boundaries, altering document diffs and chunking. This receipt compares a
separately approved ordered list of paragraph strings with the top-level plain
`Para` blocks of a Pandoc JSON document. It distinguishes flattened text
agreement from exact paragraph agreement, and reports boundary offsets in
the joined Unicode code-point sequence. ASCII spaces, tabs, line breaks,
and native `Space`/`SoftBreak` are canonicalized; other Unicode is preserved.
Unsupported inline types or nonparagraph blocks are refused rather than
silently flattened. It is not a TeX parser or a full styled-document validator.

```sh
python -S -B -m examples.pandoc_paragraph_receipt plan.json converted.json \
  --plan-sha256 SHA256
```

Plan: array of explicit canonical nonempty paragraph strings, independently
approved. Actual: Pandoc JSON. Exit 0 = paragraph match, 1 = difference,
2 = unavailable/unsupported evidence. Bounded trusted local JSON only.
The receipt itself never runs Pandoc.

## Native results

Motivated by [Pandoc #12321](https://github.com/jgm/pandoc/issues/12321).
Three actual Pandoc builds (system 3.1.11.1, bundled 3.9, official checksum-
matched 3.15) each read 48 invented short LaTeX inputs: three empty macro
definitions × two sentences × eight placements. All 48 flattened texts
match in each build. In every build 24 paragraphs differ: the empty
marker on an independent line, repeated, indented, or following a comment.
All real-newline/blank-line controls and prefix/suffix cases match. The
input is generated locally; conversion is invoked with `--sandbox` and does
not read external documents. No source-document or real book content used.

`python -S -B -m examples.pandoc_paragraph_native /path/to/pandoc`

The checked-in reports preserve version and exact evidence digests. CI replays
3.9 and 3.15; the older system capture is a separately observed local build.
This is a diagnosis of paragraph-boundary loss, not a fix to Pandoc.
