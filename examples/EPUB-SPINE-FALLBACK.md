# Preflight the chapter that an EPUB reader should fall back to

[EPUB 3.3 manifest fallback](https://www.w3.org/TR/epub-33/#sec-manifest-fallbacks)
can identify an alternative when a reading system does not support
a primary resource type. [Pandoc #12269](https://github.com/jgm/pandoc/issues/12269)
reports that a fallback chapter can vanish even when conversion
exits successfully.

This narrow, read-only preflight resolves each literal spine
occurrence through the OPF manifest for a declared **XHTML-only**
reader profile. It reports the original idref, fallback chain,
selected member or null, and linear flag. Repeated occurrences
retain their positions; non-linear occurrences are still listed.
The caller decides which occurrences its own reading mode includes.

```sh
python -S -B -m examples.epub_spine_fallback book.epub
```

Exit 0 means every listed occurrence resolves to an XHTML
member under this profile, not that a converter actually delivered
its text. Exit 1 means a declared primary/fallback chain has
no supported terminal member; exit 2 means evidence is unavailable.
The tool accepts a bounded local ZIP with one OPF rootfile, literal
relative member paths, UTF-8 XML and XHTML. Other URI profiles,
multiple packages, invalid references or cycles are refused rather
than guessed. It does not extract, modify, render or fetch anything,
and does not replace EPUBCheck or certify arbitrary reading systems.

## Actual conversion experiment

System Pandoc 3.1.11.1 and checksum-verified official Pandoc 3.15
each converted ten invented EPUBs to plain text. Each EPUB has
three spine positions and distinct plain-text chapter markers:
FIRST71, EXTRA72, LAST73. The middle or first entry is either
direct XHTML, one-hop BMP fallback, two-hop binary/BMP fallback,
plain-text fallback, or a resource without fallback.

Both versions produced the same results:
- 2/2 direct-XHTML controls delivered every marker in order.
- 6/6 declared fallback cases omitted EXTRA72 even though they
  exited 0 and the independent preflight resolves to EXTRA72's
  XHTML member.
- 2/2 unsupported-terminal cases exited 0 but preflight reports
  unavailable XHTML selection (exit 1). We do not assert what
  other reader profiles should render for those resources.

This is an independent text-delivery study on small invented
files, not a full reader implementation or an upstream patch.
Changing the primary spine reference to the approved XHTML
is a control, not an automatic proposed rewrite.

```sh
python -S -B -m examples.epub_spine_fallback_native --pandoc pandoc
python -S -B -m unittest examples.test_epub_spine_fallback
```

[3.1.11.1 actual observations](epub-fallback-3111.json) ·
[3.15 actual observations](epub-fallback-315.json).
