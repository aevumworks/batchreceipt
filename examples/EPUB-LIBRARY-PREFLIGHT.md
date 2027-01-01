# Screen a small batch of EPUBs before ingestion

Two real conversion studies demonstrate different outcomes:
[nested XHTML anchors](EPUB-ANCHOR-NESTING.md) and
[omitted fallback chapters](EPUB-SPINE-FALLBACK.md).
A book can pass one check and still need review for the other.

Run the two checks together against the **same file snapshot**
for each explicitly supplied local book:

```sh
python -S -B -m examples.epub_library_preflight book1.epub book2.epub
```

No dependency installation, indexing server, e-book reader or
network call. The JSON reports original input order, SHA-256 of
the inspected bytes, separate check reports and actionable
findings per book. It supports 1–32 explicitly named books,
each at most 64 MiB, with the underlying XML profile and limits
described in the two linked guides. It does not scan directories,
unpack books or modify files.

| Overall per-book status | Interpretation |
| --- | --- |
| pass | Both selected checks completed without findings |
| review | Nested anchors, unresolved XHTML spine, or an actual declared fallback is needed |
| unavailable | At least one check or the input was unavailable |

A required fallback is a review flag, not necessarily an invalid
EPUB: a correct renderer may support the primary resource, or
properly use the alternative. If any book is unavailable the
command exits 2; otherwise it exits 1 for any review flag and 0
only if both checks passed on every supplied book. One unavailable
book never hides later results. A pass is limited to these two
checks, not EPUB conformance, full text preservation, rendering,
or a guarantee about actual app import behavior.

## Independently tested mixed library

Two actual Pandoc versions, 3.1.11.1 and 3.15, each generated a
clean EPUB and an EPUB with a nested link/footnote. Four additional
invented EPUBs contain direct XHTML, one-hop fallback, two-hop
fallback, and an unsupported terminal resource. A seventh path
points to a deliberately absent file. Both native runs produce
the same classification: 2 pass, 4 review, 1 unavailable. The
valid books after the missing path still get their results.

The complete captures omit transient file paths and replace
non-deterministic generated ZIP digests with a presence flag;
the actual CLI provides the digest. Focused tests independently
check the digest of exact bytes, unchanged input files, invalid
local files and all exit codes.

```sh
python -S -B -m examples.epub_library_preflight_native --pandoc pandoc
python -S -B -m unittest examples.test_epub_library_preflight
```

[3.1.11.1 native observation](epub-library-3111.json) ·
[3.15 native observation](epub-library-315.json).
