# Preserve review comments during Word delivery

Review notes can become detached even when a document's visible body
text stays unchanged. In a synthetic python-docx 1.2.0 trial, assigning
a paragraph's existing text back to it retains the comment part and
literal body text but removes its range markers and reference. A simple
comment count or paragraph-text comparison cannot distinguish this result.

The five native controls compare the exact chosen comment ID, literal
author/initials and comment paragraphs, direct main-body paragraph ordinal,
Unicode character offsets, reference location and anchored text.

| Delivery | Body text equal | Receipt |
| --- | --- | --- |
| Exact | Yes | Match |
| Comment moved to a different phrase | Yes | Differs |
| Comment note changed | Yes | Differs |
| Paragraph text reassigned, comment left unbound | Yes | Differs |
| Same-length anchored text changed | No | Differs |

The [frozen result](docx-comment-observed.json) emits only IDs, changed
field names, counts and verdicts, never comment text or author. The pin
must come from the independent approved source.

```sh
python -S -B -m examples.docx_comment_receipt approved.docx delivered.docx --require-approved-sha256 APPROVED_DIGEST
```

Read-only stdlib CLI, exit 0 match, 1 difference, 2 unavailable.
This deliberately narrow receipt accepts classic standard comments
with literal direct main-body paragraph anchors and compares IDs exactly.
It refuses cross-paragraph, nested or extended comment cases rather
than guessing. It does not compare dates, styles, threaded comments,
formatting, other document text, or actual Word viewer behavior.
Equivalent comment renumbering is not treated as identity-preserving.
It does not modify files or establish sanitization.

Native replay (python-docx 1.2.0):
```sh
python -B -m examples.docx_comment_replay
python -B -m unittest discover -s examples -p test_docx_comment_receipt.py -v
```
