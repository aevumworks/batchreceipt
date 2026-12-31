# Check literal spreadsheet text after Markdown extraction

A document parser can preserve row counts while changing identifiers,
and the loss can occur in more than one stage. [Qwen-Agent issue #1135](https://github.com/QwenLM/Qwen-Agent/issues/1135)
reports that Excel text IDs can lose their leading zeros. This example
checks the delivered plain Markdown table against the original stored text,
rather than assuming a parser option proves preservation.

```sh
python -m pip install openpyxl==3.1.5
python examples/xlsx_text_receipt.py source.xlsx extracted-table.md --sheet Sheet --key Row --text-column ID --text-column Region
```

Supply one worksheet and one plain Markdown pipe table with its header and
separator, no heading or other prose. Use an independent stable literal
text row key and name every text column whose preservation matters.
Column and row order may differ. The checker compares only the selected
literal text values and rejects duplicate keys. The receipt reports row
positions and changed column names, not identifiers or cell contents.
Keep the report private if positions or column names are sensitive.

This is deliberately narrow: actual nonempty text cells only for the key
and selected source columns; numeric cells, formulas, leading/trailing
whitespace and escaped (unless explicitly opting into literal pipes below),
multiline or code-span cells are unsupported.
Blank source rows are skipped. There is no inference of how Excel
displays numeric formats, no Markdown renderer or formula evaluation,
and no proof of row identity without the independent key. Other
columns are not compared. Exit 0 means all selected literals match and
no row keys were lost or added; 1 means review; 2 means unsupported or
invalid input. Neither file is changed.

## Optional: literal pipes in plain cells

[GFM tables](https://github.github.com/gfm/#example-200) use an escaped
pipe `\|` to represent a literal delimiter in a cell. If the stored XLSX
text contains a literal pipe, opt into this narrow source-text contract:

```sh
python examples/xlsx_text_receipt.py source.xlsx extracted-table.md --sheet Sheet --key Row --text-column Type --text-column Required --escaped-pipes
```

With the flag, `read\|write\|list` in a Markdown cell is compared to
`read|write|list` in the workbook. The same rule applies to headers and
stable row keys. Unescaped extra delimiters, other backslash escapes,
code spans, and inconsistent widths are still rejected. The default
mode remains unchanged. This compares literal source text after resolving
only escaped pipes; it is not a full GFM parser or a rendering check.

A local synthetic replay motivated by [Gemini CLI #31047](https://github.com/google-gemini/gemini-cli/issues/31047)
used actual tabulate 0.9.0 (`tablefmt="github"`, numeric parsing disabled)
and markdown-it-py 3.0.0 with its table extension enabled. With an ordinary
three-column header and three data rows, unescaped pipe text caused two
rows to lose their intended trailing value in the independent parser;
row count was still three. The receipt refused the inconsistent width
(exit 2). Escaping literal pipes before formatting restored all source
cells in that fixture and the opt-in receipt passed (exit 0). An escaped
pipe in one header was also verified; without escaping, the independent
parser did not recognize the header as a table. No actual Gemini CLI
renderer or upstream fix is claimed. Tabulate and markdown-it are only
research controls, not additional dependencies of this checker.

## Independently observed two-stage loss

A synthetic workbook with 3 populated rows, one blank interior row, an
empty column, actual text IDs `0001.20`, `0002.30`, `0003.40` and
literal region values `NA`, `N/A`, `JP` was read with pandas 2.2.3,
openpyxl 3.1.5 and tabulate 0.9.0. We ran the isolated current
`parse_excel` and `df_to_md` functions from Qwen-Agent's public source
(blob `2fdfbaf303d02193f7b051bf93741a837dcaf27d`), not its full agent or
a model call. Every export has the same 3 populated rows.

| Local control | Rows with changed selected text |
| --- | ---: |
| Original two functions | 3 |
| Only read with `dtype=object` | 3 |
| Also retain literal NA tokens (`keep_default_na=False, na_values=[""]`) | 3 |
| Also prevent tabulate numeric parsing in columns containing actual strings before filling blanks | 0 |

The last two controls differ at the formatting stage. Genuine numeric
amounts in this fixture retain their values, but the receipt does not
validate numeric formatting and the candidate is not a general parser fix.
No upstream changes were submitted. The comparison is a chosen synthetic
control, not a measured frequency of errors in real files.

Run the standalone tests with no Qwen-Agent or model dependency:

```sh
python -m unittest discover -s examples -p test_xlsx_text_receipt.py -v
```

## Fast path for ordinary rows in escaped-pipe mode

The opt-in mode now uses the normal delimiter splitter when a row has no
backslash; rows with escapes still use the original character-by-character
parser. This preserves error categories and literal whitespace handling.
In a local Python 3.12.16 experiment against the prior source (commit
`91a3e3c6295d665083d8b0f31e6fa0890cd0c638`, blob
`40b4bed48d0032b127c56b84926cc0cba6944f73`), all 111,974 bounded
parser outcomes were identical, including malformed input in both modes.
For 100,000 synthetic rows, median split-only elapsed times over five
alternating runs were 0.808 → 0.282 s without escapes, 0.876 → 0.345 s
with 5% escaped rows, and 1.120 → 1.030 s with every row escaped.
All parsed-cell digests matched. A complete 80,000-row Markdown text
load (including row identity and selected-column checks) went from
1.048 to 0.891 s over three runs, with exactly identical record maps.
These are local timings, not workbook I/O or production speed guarantees.

To repeat, obtain the pinned previous **source file** above as
`baseline.py`, then run:

```sh
python examples/xlsx_text_split_benchmark.py baseline.py
python -m unittest discover -s examples -p test_xlsx_text_receipt.py -v
```

A second run during other local tests is preserved in
[the benchmark output](xlsx-text-split-observed.json). It measured
2.5× and 2.7× split-only speedups, but the dense case was about 4% slower
and the full table improved only about 4%. The exact digests and
outcomes remained the same; concurrent load and allocation costs
affect timings.
