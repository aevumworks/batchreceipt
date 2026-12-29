# Literal text alone does not preserve selected run emphasis

An operations report may emphasize an urgent word in a mixed-format cell.
A normal text-only acceptance test sees the same string even if an unrelated
workbook edit removes its emphasis. This read-only source example checks
explicit true bold/italic flags on runs of selected literal text cells:

```sh
python -B -m examples.xlsx_rich_emphasis_receipt approved.xlsx delivered.xlsx \
  --sheet Report --cell A1 --cell A2 \
  --require-approved-sha256 APPROVED_SHA256
```

Use the independently approved source hash. Exit 0 means the selected
literal text and explicit emphasis spans match; 1 means a difference; 2
means evidence unavailable. Shared-string and inline-string representations
are both supported. Equivalent adjacent spans are combined; offsets are
Unicode code-point offsets, not bytes or grapheme clusters. The output
contains addresses and changed field names, not cell contents.

It checks **declared true run flags**, not effective formatting inherited
from styles, font family, color, conditional format, display on Excel,
or rich cell semantics generally. Other styles are intentionally outside
the contract. Explicit false and absent flags both mean no explicit true
flag. Unsupported escape spellings, phonetic annotations and formula cells
are refused. Use small trusted workbooks and explicitly selected cells.

## Native reproduction

CPython 3.12.16, XlsxWriter 3.3.5, openpyxl 3.1.5. XlsxWriter generated a
fictional cell containing plain text, a bold urgent word and an italic
review word, plus a plain-text control. Two openpyxl loads saved the same
unrelated edit, using default `rich_text=False` or `rich_text=True`.

| Delivered workbook | Both selected text values | Explicit emphasis receipt |
| --- | --- | --- |
| Unchanged control | exact | match |
| Default openpyxl load/save | exact | mismatch (A1 only) |
| `rich_text=True` load/save | exact | match |

The default path cannot be distinguished by text values alone. The
positive path moved the original shared string to inline rich text and
still passes the scoped declaration comparison. This does not claim that
all other workbook features survive roundtrip or that the format was
rendered by desktop Excel. No source workbook is modified by the reviewer.

```sh
python -m unittest discover -s examples -p test_xlsx_rich_emphasis_receipt.py -v
```
