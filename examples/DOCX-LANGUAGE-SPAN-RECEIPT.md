# Word paragraphs can retain their text and lose proofing language

The [WordprocessingML `w:lang` element](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing.languages)
can declare the spelling and grammar languages for a run. It distinguishes
Latin, East Asian and complex-script language attributes. When absent,
style inheritance or the application's own determination can apply. Thus
literal text equality alone is not an explicit language declaration check.

With Python 3.10+ and extracted development source (no packages required),
compare an independently approved DOCX and a delivered DOCX:

```sh
python -S -B -m examples.docx_language_span_receipt approved.docx delivered.docx --paragraph 0 --require-approved-sha256 APPROVED_SHA256
```

Choose one or more zero-based paragraph ordinals among the direct main
body paragraphs (repeat `--paragraph`). Only direct literal text runs
are accepted. The comparison normalizes case for supported ordinary
tag spellings and coalesces adjacent identical explicit language spans
so harmless run splitting does not fail. It compares literal Unicode
text and explicit `val`, `eastAsia`, `bidi` spans at code-point offsets,
without printing the text itself. Exit 0 matches, 1 identifies changed
fields/paragraph ordinals, 2 means unsupported or unavailable evidence.
The reference must contain at least one selected explicit language span.

This is a declaration receipt, **not** a spellchecking, style inheritance,
content-language, screen-reader or accessibility certification. It does
not resolve effective languages from styles, paragraph defaults, document
properties, hyperlinks, fields, nested content controls, revisions or
other nonliteral runs. Deliberate language changes require a separately
approved reference. Inputs remain unchanged.

## Native proofing-language controls

Actual python-docx 1.2.0 generated two paragraphs with fictional language
metadata: one Latin-language pair and one East Asian/complex-script/Latin
combination. Five transfer variants for each paragraph keep the literal
text unchanged, as checked by separately loading the DOCX through the
library. The independent standard-library receipt checks the declarations:

| Variant | Literal text matches | Explicit spans match |
| --- | ---: | ---: |
| Preserve direct runs | 2/2 | 2/2 |
| Split runs with same declarations | 2/2 | 2/2 |
| Set paragraph text to its existing text | 2/2 | 0/2 |
| Change one language attribute | 2/2 | 0/2 |
| Remove one language declaration | 2/2 | 0/2 |

The plain-text assignment drops explicit run properties in these files;
any inherited or automatic language after the operation is outside this
receipt. We do not claim a new upstream defect. The independent check
makes the report-specific requirement explicit.

```sh
python -m pip install python-docx==1.2.0
python -B -m examples.docx_language_span_replay
python -B -m unittest examples.test_docx_language_span_receipt
```

[Recorded native outcomes](docx-language-spans-observed.json) preserve
comparison verdicts, not source prose. The native test also checks
CLI exit codes, approved digest rejection, and unchanged source bytes.
