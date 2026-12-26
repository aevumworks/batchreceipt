# Same sheet values, different workbook navigation

A workbook can preserve every table yet hide an important sheet or open
on a different sheet. The existing [positional reading replay](XLSX-SHEET-SELECTION-REPLAY.md)
shows how sheet order can silently select the wrong data.

The native regression creates three sheets (Report, Archive, Notes),
each with two fictional records totaling 30. In pandas 2.2.3, every
named DataFrame is identical across five openpyxl 3.1.5 deliveries:

| Delivery | Declaration differences |
| --- | --- |
| Ordinary save | none |
| Hidden Archive | visibility |
| Very hidden Archive | visibility |
| Archive is active | active_sheet |
| Archive moved first; Report remains active | order |

Hidden and veryHidden are also distinguishable from each other.
The following standard-library comparison reports literal sheet names,
order, visibility and active-tab name, without converting cell data:

```sh
python -m examples.xlsx_navigation_receipt approved.xlsx delivered.xlsx
```

Exit 0 matches the scoped declarations, 1 differs, 2 refuses unsupported
or ambiguous input. The reference must be independently approved.
Only bounded trusted OOXML input (8 MiB file, 64 MiB expanded metadata
budget, 1,000 ZIP entries and sheet declarations) with exactly one
stored workbook view is supported. Omitted sheet state defaults to
visible, omitted activeTab to zero. A hidden active tab is refused.
No worksheet content, references, workbook validity, Excel UI behavior,
permissions or confidentiality are certified. Reports contain sheet names.

Reproduce the actual clean-room fixture:

```sh
python -m unittest examples.test_xlsx_navigation_receipt -v
```

The native test requires the pinned optional pandas and openpyxl
dependencies; the metadata-only test does not.
