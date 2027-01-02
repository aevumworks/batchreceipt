# ODT list start receipt

A document can open normally but restart a chapter's enumerated checklist.
[Pandoc #12226](https://github.com/jgm/pandoc/issues/12226) reports such
a regression. A list-container start declaration is not a recognized
ODF 1.3 placement; first-item and numeric list-level style declarations
are recognized. See [OASIS ODF 1.3 schema, part 3](https://docs.oasis-open.org/office/OpenDocument/v1.3/os/part3-schema/OpenDocument-v1.3-os-part3-schema.html),
sections 5.3.1, 5.3.4 and 19.874.

## Run with your own independently approved list plan

Create a JSON list of the expected starts and item counts in document order,
for example `[{"start":7,"items":2}]`. Pin its SHA-256 separately.

```sh
python -S -B examples/odt_list_start_receipt.py approved.json delivered.odt --approved-sha256 APPROVED_DIGEST
```

The checker reads actual ODT ZIP XML, resolves the selected explicit
level-one decimal style, and applies the first item's start override.
Exit 0 matches; 1 means declaration placement, count or start differs;
2 means unavailable or unsupported evidence. It never rewrites a file.
It does not print document text. Scope: top-level independent decimal
lists, ODF 1.3, no continuation, nested lists, explicit item labels,
mid-list restart or style overrides. It is not an arbitrary ODF/schema,
visual layout, or document content validator.

## Native reproduction

Six invented Markdown cases (including nondefault starts, repeated
independent lists and mixed starts) were actually exported with each
Pandoc version. Every file was checked with the CLI and the official
OASIS 1.3 Relax NG schema for content.xml. A separate generated control
relocated only the unsupported start attribute to the first item.

| Native delivery | CLI accepted | content.xml schema valid |
|---|---:|---:|
| Pandoc 3.1.11.1 | 6/6 | 6/6 |
| Pandoc 3.15 | 1/6 | 1/6 |
| Placement controls from 3.15 | 6/6 | 6/6 |

18 actual file comparisons, including six controls; all CLI reads preserve
file bytes. This is XML/schema evidence, **not a LibreOffice rendering test**.
See [recorded results](odt-list-start-observed.json).

For reproduction with installed Pandoc binaries, Python lxml and the
[official ODF schema file](https://docs.oasis-open.org/office/OpenDocument/v1.3/os/schemas/OpenDocument-v1.3-schema.rng):

```sh
python examples/odt_list_start_native.py /path/to/pandoc-3.1 /path/to/pandoc-3.15 /path/to/OpenDocument-v1.3-schema.rng
```

The native script checks the exact schema SHA-256 before validating;
it creates only temporary invented documents.
