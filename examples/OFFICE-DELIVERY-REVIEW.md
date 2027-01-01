# Review a mixed Word and PowerPoint delivery

One batch plan independently specifies filenames and the expectations for
each deliverable. Multiple checks can inspect the same Word file: a
correct picture description does not prove the reference list is correct.

The supplied example contains two genuine synthetic Office packages from
Pandoc 3.15 and two controlled copies (four outputs total). The image is a locally generated chart, and the references
are invented. The fifth expected delivery is deliberately absent.

Run from the repository root. Python 3.10+ is sufficient; no Pandoc,
Office, dependency installation, credentials or network is needed:

```sh
python -S -B -m examples.office_delivery_review --stage examples/office-delivery-demo/delivered --plan examples/office-delivery-demo/plan.json --plan-sha256 a1f17cc36291d8fc3b1b2d354488aae71f040b5f695d8e6d10bded66d3f1d836
```

| File | Expected report |
|---|---|
| paper-native.docx | different (picture passes; bibliography fails) |
| paper-control.docx | match |
| slides-native.pptx | different (description differs) |
| slides-control.pptx | match |
| slides-missing.pptx | missing |

The assembled command exits 1 because this example is intentionally
mixed. A fully recognized and matched batch exits 0; an unavailable
artifact or invalid plan exits 2. Reports carry per-file SHA-256 and
individual outcomes; the report does not include actual document text
or descriptions. Files are never written, and no producer is executed.

To use your own delivery, create a JSON plan with schema
`batchreceipt.office-delivery.v1` and a `jobs` array. Each job has an
independent identifier, one filename in the delivery directory, and a
`checks` object with `pictures` (ordered description strings) and/or
`bibliography` (ordered objects with `label` and `body`, DOCX only).
Use the source or approved manifest, not the generated deliverable, to
derive expectations; calculate and retain the plan SHA-256 before running.
The checker requires ordinary settled files in one explicitly chosen
directory. It is not a full Office document or accessibility validator,
does not render, and the picture check is limited to direct main-document
pictures or a single physical PPTX slide.

The synthetic source files are included. The control packages contain
only the intended bibliography separator or description edits in the
relevant XML member; ZIP bytes are pinned as delivered, not claimed
reproducible across Pandoc runs. See [reference-list research](PANDOC-BIBLIOGRAPHY-RECEIPT.md)
and [picture description research](PANDOC-PICTURE-ALT-RECEIPT.md).

## One-file offline application

Build an isolated, standalone Python zip application from the pinned
source archive:

```sh
python -I -S scripts/build_office_kit.py --out office-kit.pyz
python -I -S office-kit.pyz --demo
```

The build is 207,735 bytes, SHA-256
`b6f927c163dba7427295a49edaa58d64eaec628539640cb886ef7d308bac6709`.
It contains the runtime, license and exact synthetic fixtures, not a
Python interpreter. Run on a machine with Python 3.10+; no installation
or network is needed. The intentionally mixed demo exits 1. For real
files, pass the same `--stage`, `--plan` and `--plan-sha256` options
shown above to the zip application. Source and isolated portable
invocations return the same receipt. The builder uses fixed ZIP metadata
and canonical LF source bytes; it refuses to replace an existing app.
This is a reproducible source build, not a package-registry release.
