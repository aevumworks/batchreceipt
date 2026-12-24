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
whitespace and escaped, multiline or code-span cells are unsupported.
Blank source rows are skipped. There is no inference of how Excel
displays numeric formats, no Markdown renderer or formula evaluation,
and no proof of row identity without the independent key. Other
columns are not compared. Exit 0 means all selected literals match and
no row keys were lost or added; 1 means review; 2 means unsupported or
invalid input. Neither file is changed.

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
